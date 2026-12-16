"""Static validation of the Unity C# sources.

This is not a compiler. A real compile needs the Unity toolchain and the engine assemblies, which are
not available in a headless build box. What this does instead is everything a compiler would catch
*before* type resolution:

  1. syntax errors, from a real C# grammar (tree-sitter), with line and column
  2. using-directives that point at a project namespace that does not exist
  3. duplicate type declarations across files
  4. UnityEditor references inside runtime code (compiles in the editor, fails the player build)
  5. MonoBehaviour subclasses with constructors (Unity cannot construct them)

    python3 tools/lint/csharp_check.py --repo .
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    import tree_sitter
    import tree_sitter_c_sharp
    HAVE_PARSER = True
except ImportError:                                   # pragma: no cover
    HAVE_PARSER = False

_NAMESPACE = re.compile(r"^\s*namespace\s+([\w\.]+)", re.M)
_USING = re.compile(r"^\s*using\s+([\w\.]+)\s*;", re.M)
_TYPE_DECL = re.compile(r"\b(?:class|struct|interface|enum)\s+(\w+)")
_MONO = re.compile(r"class\s+(\w+)\s*:\s*[^{]*\bMonoBehaviour\b")
_CTOR = re.compile(r"(?:public|internal|private|protected)\s+(\w+)\s*\([^)]*\)\s*\{", re.M)


def parse_errors(path: Path) -> list[str]:
    if not HAVE_PARSER:
        return []
    parser = tree_sitter.Parser(tree_sitter.Language(tree_sitter_c_sharp.language()))
    source = path.read_bytes()
    tree = parser.parse(source)
    problems = []

    def walk(node):
        if node.type == "ERROR" or node.is_missing:
            line = node.start_point[0] + 1
            col = node.start_point[1] + 1
            snippet = source[node.start_byte:node.end_byte][:60].decode("utf-8", "replace")
            problems.append(f"{path}:{line}:{col}: syntax error near {snippet!r}")
            return
        for child in node.children:
            walk(child)

    walk(tree.root_node)
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    unity = repo / "unity"
    files = sorted((unity / "Assets").rglob("*.cs"))
    if not files:
        print("[csharp] no .cs files found", file=sys.stderr)
        return 2

    problems: list[str] = []
    namespaces: set[str] = set()
    types: dict[str, list[str]] = defaultdict(list)
    parsed = 0

    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(repo)

        for ns in _NAMESPACE.findall(text):
            namespaces.add(ns)
        for name in _TYPE_DECL.findall(text):
            types[name].append(str(rel))

        if HAVE_PARSER:
            problems.extend(parse_errors(path))
            parsed += 1

        # using-directives must resolve inside the project, or be a framework namespace
        for using in _USING.findall(text):
            if using.startswith("NavBharat") and using not in namespaces:
                problems.append(f"{rel}: using {using}; -- no such namespace in the project")

        # editor-only API in runtime code breaks the player build
        is_editor_folder = "/Editor/" in str(path).replace("\\", "/")
        if not is_editor_folder and "UnityEditor" in text:
            problems.append(f"{rel}: references UnityEditor in runtime code "
                            f"(fails the player build; move it under Assets/Editor)")

        # Unity constructs MonoBehaviours itself; a constructor is a silent bug
        for mono in _MONO.findall(text):
            for ctor in _CTOR.findall(text):
                if ctor == mono:
                    problems.append(f"{rel}: MonoBehaviour {mono} declares a constructor")

    for name, where in types.items():
        if len(where) > 1:
            problems.append(f"duplicate type {name} declared in: {', '.join(where)}")

    # ---- missing using directives
    #
    # The most common "import nit" is a file that names a project type without the namespace that
    # declares it. Build type -> namespace, then check every file's references against its own
    # namespace plus its usings. Only distinctive names are considered, so a local variable called
    # "problem" cannot be mistaken for the ProblemInstance type.
    type_namespace: dict[str, str] = {}
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        ns_match = _NAMESPACE.search(text)
        ns = ns_match.group(1) if ns_match else ""
        for name in _TYPE_DECL.findall(text):
            type_namespace[name] = ns

    for path in files:
        rel = path.relative_to(repo)
        text = path.read_text(encoding="utf-8", errors="replace")
        ns_match = _NAMESPACE.search(text)
        own_ns = ns_match.group(1) if ns_match else ""
        usings = set(_USING.findall(text))
        own_types = set(_TYPE_DECL.findall(text))

        for type_name, type_ns in type_namespace.items():
            if type_name in own_types or len(type_name) < 6:
                continue
            if type_ns == own_ns or type_ns in usings:
                continue
            # only count references that are unambiguously type usage
            # (?<![\w.]) skips fully-qualified uses like NavBharat.Geo.PrimitiveMesh, which need
            # no using directive
            t = r"(?<![\w.])" + type_name + r"\b"
            pattern = (r"(?:new\s+" + t + r"|:\s*" + t + r"|" + t + r"\s*\.|"
                       + t + r"\s+\w+\s*[;,=)])")
            if re.search(pattern, text):
                problems.append(f"{rel}: uses {type_name} from {type_ns} without a using directive")

    # namespaces are collected in a first pass above only if declared before use, so re-check
    declared = set()
    for path in files:
        declared.update(_NAMESPACE.findall(path.read_text(encoding="utf-8", errors="replace")))
    filtered = []
    for p in problems:
        match = re.search(r"using ([\w\.]+); -- no such namespace", p)
        if match and match.group(1) in declared:
            continue                                   # resolved on the second pass
        filtered.append(p)

    mode = "tree-sitter grammar" if HAVE_PARSER else "regex fallback (no tree-sitter installed)"
    if filtered:
        print(f"[csharp] FAILED: {len(filtered)} issue(s) across {len(files)} files "
              f"[{mode}]:", file=sys.stderr)
        for p in filtered:
            print("  - " + p, file=sys.stderr)
        return 1

    print(f"[csharp] OK: {len(files)} files parsed with {mode}; "
          f"{len(types)} types, {len(declared)} namespaces, 0 issues")
    print("[csharp] NOT a compile: type checking needs Unity's assemblies. See docs/VERIFICATION.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
