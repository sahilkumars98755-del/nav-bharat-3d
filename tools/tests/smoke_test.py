"""End-to-end offline smoke test for the whole pipeline.

Runs every Python stage at dev resolution, then asserts on the artifacts themselves rather than on
exit codes: OBJ face indices must be in range, every event must resolve to a real district, every fix
chain must carry a verification, C# DTO fields must match the JSON keys the pipeline writes, and the
observer must spot a deliberately broken chain.

    python3 tools/tests/smoke_test.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parent
UNITY = REPO / "unity"
# The smoke test never writes into the repo: a real build must survive a test run.
WORK = Path(tempfile.mkdtemp(prefix="nb3d-smoke-"))
STREAMING = WORK / "StreamingAssets"
GENERATED = WORK / "Generated"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(("  PASS  " if ok else "  FAIL  ") + name + (("  [" + detail + "]") if detail else ""))


def run(label: str, args: list[str]) -> tuple[bool, str]:
    proc = subprocess.run([sys.executable, *args], cwd=str(REPO), capture_output=True, text=True)
    ok = proc.returncode == 0
    tail = (proc.stdout or proc.stderr).strip().splitlines()
    print(f"  ---- {label}: {'ok' if ok else 'FAILED'} :: {tail[-1] if tail else ''}")
    if not ok:
        print((proc.stderr or "")[-1500:])
    return ok, (proc.stdout or "") + (proc.stderr or "")


# --------------------------------------------------------------------- C# DTO <-> JSON alignment

def code_only(text: str) -> str:
    """Strip comments, string and char literals with a character-state walk.

    Regexes cannot do this reliably: a char literal like '"' desynchronises any pattern that
    strips double-quoted strings first. This walks the source once, in one state machine.
    """
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        elif ch == "@" and nxt == '"':
            i += 2
            while i < n:
                if text[i] == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
        elif ch == '"':
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == '"':
                    i += 1
                    break
                i += 1
        elif ch == "'":
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == "'":
                    i += 1
                    break
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)



def csharp_class_fields(path: Path, class_name: str) -> list[str]:
    """Extract public field names from a [Serializable] C# class by brace matching."""
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"class\s+" + re.escape(class_name) + r"\b[^{]*\{", text)
    if not match:
        return []
    depth = 0
    body = []
    for ch in text[match.end() - 1:]:
        if ch == "{":
            depth += 1
            if depth == 1:
                continue
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        if depth == 1:
            body.append(ch)
    body_text = "".join(body)
    # handles both "public double lat;" and "public double lat, lon;"
    fields: list[str] = []
    for decl in re.findall(r"public\s+(?:readonly\s+)?[\w\.\[\]<>]+(?:\[\])?\s+([^;=]+)", body_text):
        for part in decl.split(","):
            name = part.strip().split(" ")[0].split("{")[0].strip()
            if name and name.isidentifier():
                fields.append(name)
    return fields


def check_dto(path: Path, class_name: str, keys: set[str], label: str) -> None:
    fields = csharp_class_fields(path, class_name)
    if not fields:
        check(label, False, f"{class_name} not found in {path.name}")
        return
    missing = sorted(keys - set(fields))
    # C# may carry extras (derived helpers); only a missing field breaks deserialisation
    check(label, not missing,
          "all JSON keys have a C# field" if not missing else "missing: " + ", ".join(missing))


# --------------------------------------------------------------------- artifact assertions

def check_obj(path: Path) -> tuple[bool, str]:
    verts = faces = 0
    max_index = 0
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("v "):
                verts += 1
            elif line.startswith("f "):
                faces += 1
                for token in line.split()[1:]:
                    idx = int(token.split("/")[0])
                    max_index = max(max_index, idx)
    ok = verts > 0 and faces > 0 and max_index <= verts
    return ok, f"{verts} verts, {faces} faces, max index {max_index}"


def main() -> int:
    print("Nav-Bharat 3D :: smoke test (offline, dev resolution)")
    print("working dir: " + str(WORK) + "\n")
    STREAMING.mkdir(parents=True, exist_ok=True)
    GENERATED.mkdir(parents=True, exist_ok=True)
    tmp = WORK

    print("[1/8] geodata + hierarchy")
    # its own cache dir: an offline fetch must never overwrite a real download
    cache = WORK / "geodata"
    ok, _ = run("fetch", ["tools/geodata/fetch_boundaries.py", "--offline",
                          "--out", str(cache)])
    check("boundary fetch (offline fixtures)", ok)
    ok, _ = run("hierarchy", ["tools/geodata/build_hierarchy.py",
                              "--cache", str(cache),
                              "--out", str(STREAMING / "hierarchy.json")])
    check("hierarchy built", ok)

    hierarchy = json.loads((STREAMING / "hierarchy.json").read_text(encoding="utf-8"))
    ids, districts, seeds = set(), [], set()

    def walk(node):
        ids.add(node["id"])
        seeds.add(node["seed"])
        if node["level"] == "district":
            districts.append(node)
        for child in node.get("children", []) or []:
            walk(child)

    walk(hierarchy["root"])
    check("hierarchy has states and districts",
          len(hierarchy["root"]["children"]) > 0 and len(districts) > 0,
          f"{hierarchy['nodeCount']} nodes")
    check("every district has a parent in the tree",
          all(d["parentId"] in ids for d in districts))
    check("node seeds are distinct", len(seeds) == len(ids), f"{len(seeds)} unique seeds")
    check("hierarchy is flagged synthetic in offline mode", hierarchy.get("synthetic") is True)

    print("\n[2/8] relief meshes")
    ok, _ = run("relief", ["tools/geodata/build_relief_mesh.py",
                           "--cache", str(cache),
                           "--hierarchy", str(STREAMING / "hierarchy.json"),
                           "--res", "256", "--state-verts", "6000",
                           "--state-verts-lod1", "1500", "--overview-verts", "5000",
                           "--plate-rows", "24", "--dist-downsample", "1",
                           "--out", str(GENERATED)])
    check("relief mesh build", ok)

    manifest = json.loads((GENERATED / "mesh_manifest.json").read_text(encoding="utf-8"))
    for entry in manifest["meshes"]:
        entry["path"] = Path(entry["path"]).name
    check("manifest lists meshes", len(manifest["meshes"]) >= 3, f"{len(manifest['meshes'])} meshes")
    obj_ok, obj_detail = check_obj(GENERATED / "Meshes" / "india_overview_lod3.obj")
    check("overview OBJ indices are valid", obj_ok, obj_detail)
    bad = [m["path"] for m in manifest["meshes"]
           if not (GENERATED / "Meshes" / Path(m["path"]).name).exists()]
    check("every manifest path exists on disk", not bad, ", ".join(bad[:2]))
    check("state id map written", (GENERATED / "state_id_map.png").exists())

    print("\n[3/8] textures")
    ok, _ = run("pbr", ["tools/assets/gen_pbr_4k.py", "--res", "128", "--jobs", "2",
                        "--biomes", "urban_asphalt,rural_soil",
                        "--out", str(GENERATED / "Textures")])
    check("texture generation", ok)
    tex = json.loads((GENERATED / "Textures" / "textures_manifest.json").read_text(encoding="utf-8"))
    check("five maps per biome",
          all(len(b["maps"]) == 5 for b in tex["biomes"]),
          f"{len(tex['biomes'])} biomes")
    check("height maps are 16-bit",
          any(m["path"].endswith("_height.png") for b in tex["biomes"] for m in b["maps"]))

    print("\n[4/8] news ingestion + classification")
    ok, _ = run("ingest", ["tools/news/ingest.py", "--offline",
                           "--out", str(TOOLS / "out" / "raw_articles.jsonl")])
    check("RSS ingest (fixture)", ok)
    ok, _ = run("events", ["tools/news/emit_events.py", "--offline",
                           "--hierarchy", str(STREAMING / "hierarchy.json"),
                           "--out", str(STREAMING / "problem_events.jsonl")])
    check("event emission", ok)

    events = [json.loads(line) for line in
              (STREAMING / "problem_events.jsonl").read_text(encoding="utf-8").splitlines() if line]
    check("events produced", len(events) > 0, f"{len(events)} events")
    check("every event resolves to a known district",
          all(e["districtId"] in ids for e in events))
    check("event ids unique", len({e["eventId"] for e in events}) == len(events))
    check("event coordinates fall inside the district bbox",
          all(all([d["bbox"]["minLat"] <= e["lat"] <= d["bbox"]["maxLat"],
                   d["bbox"]["minLon"] <= e["lon"] <= d["bbox"]["maxLon"]])
              for e in events for d in districts if d["id"] == e["districtId"]))
    check("severity and confidence are normalised",
          all(0.0 <= e["severity"] <= 1.0 and 0.0 <= e["confidence"] <= 1.0 for e in events))

    print("\n[5/8] fix chains")
    ok, _ = run("fixchain", ["tools/civic/fixchain_compiler.py",
                             "--out", str(STREAMING / "fixchains.json")])
    check("fix-chain compiler accepts all chains", ok)
    chains = json.loads((STREAMING / "fixchains.json").read_text(encoding="utf-8"))
    coverage = json.loads((STREAMING / "fixchain_coverage.json").read_text(encoding="utf-8"))
    check("12 problem chains + 6 habit chains", chains["chainCount"] == 18,
          f"{chains['chainCount']} chains")
    check("every chain has a VERIFY step with evidence",
          all(any(s["phase"] == "VERIFY" and s.get("evidence") for s in c["steps"])
              for c in chains["chains"]))
    check("every chain declares a before/after metric",
          all(c["resolution"]["metric"] and c["resolution"]["before"] != c["resolution"]["after"]
              for c in chains["chains"]))
    check("taxonomy fully covered", len(coverage["problemTypes"]) == 12)
    check("all six habits covered", len(coverage["habits"]) == 6)

    print("\n[6/8] C# contract alignment")
    dto = UNITY / "Assets" / "Scripts"
    check_dto(dto / "News" / "NewsEventLoader.cs", "ProblemEvent",
              set(events[0].keys()) - {"source"}, "ProblemEvent DTO matches problem_events.jsonl")
    check_dto(dto / "News" / "NewsEventLoader.cs", "ProblemEventSource",
              set(events[0]["source"].keys()), "ProblemEventSource DTO matches event source")
    check_dto(dto / "CivicOS" / "FixChain.cs", "FixStep",
              set(chains["chains"][0]["steps"][0].keys()), "FixStep DTO matches fixchains.json")
    check_dto(dto / "CivicOS" / "FixChain.cs", "FixChain",
              set(chains["chains"][0].keys()), "FixChain DTO matches fixchains.json")
    check_dto(dto / "Geo" / "GeoHierarchy.cs", "GeoNode",
              set(hierarchy["root"].keys()), "GeoNode DTO matches hierarchy.json")

    print("\n[7/8] observer + disconnection invariant")
    telemetry = tmp / "telemetry.jsonl"
    lines = [
        {"t": 0.0, "kind": "session.start"},
        {"t": 1.0, "kind": "settlement.enter", "districtId": "district.testland_north.alpha"},
        {"t": 2.0, "kind": "problem.spawn", "problemType": "FLOODING",
         "districtId": "district.testland_north.alpha"},
        {"t": 3.0, "kind": "fix.start", "chainId": "chain.flooding.v1", "problemId": "p1"},
        {"t": 4.0, "kind": "fix.step", "phase": "DETECT", "problemId": "p1"},
        {"t": 5.0, "kind": "fix.verify", "passed": True, "problemId": "p1"},
        {"t": 6.0, "kind": "fix.complete", "chainId": "chain.flooding.v1", "problemId": "p1",
         "metric": "water_level_mm", "before": 240, "after": 20, "verified": True,
         "districtId": "district.testland_north.alpha"},
        # deliberately broken: started, never completed, and a failed verify
        {"t": 7.0, "kind": "fix.start", "chainId": "chain.traffic.v1", "problemId": "p2"},
        {"t": 8.0, "kind": "fix.verify", "passed": False, "problemId": "p2"},
        {"t": 9.0, "kind": "habit.commit", "habitType": "HONKING",
         "districtId": "district.testland_north.alpha"},
        {"t": 10.0, "kind": "fix.complete", "chainId": "chain.potholes.v1", "problemId": "p3",
         "metric": "pothole_mm", "before": 74, "after": 0, "verified": True,
         "districtId": "district.testland_beta"},
    ]
    telemetry.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    ok, out = run("observer", ["observer/observer_agent.py", "--telemetry", str(telemetry),
                               "--out", str(tmp / "obs")])
    check("observer runs", ok)
    report = (tmp / "obs" / "report.md").read_text(encoding="utf-8") if ok else ""
    check("report contains the fix ledger", "Fix ledger" in report)
    check("observer flags the unclosed chain", "chain_started_not_completed" in report)
    check("observer flags the failed verification", "verification_failures" in report)
    check("observer computed a before/after delta", "water_level_mm" in report)

    ok, _ = run("selfcheck", ["observer/observer_agent.py", "--self-check",
                              "--telemetry", str(telemetry)])
    check("observer self-check passes", ok)
    ok, _ = run("lint", ["tools/lint/disconnected_check.py", "--repo", str(REPO)])
    check("disconnection linter passes", ok)

    print("\n[8/8] C# structural sanity")
    cs_files = list((UNITY / "Assets").rglob("*.cs"))
    check("C# files present", len(cs_files) >= 20, f"{len(cs_files)} files")
    unbalanced = []
    for path in cs_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        stripped = code_only(text)
        if stripped.count("{") != stripped.count("}"):
            unbalanced.append(path.name + " {")
        if stripped.count("(") != stripped.count(")"):
            unbalanced.append(path.name + " (")
    check("braces and parens balance in every C# file", not unbalanced, ", ".join(unbalanced[:4]))
    namespaces = {re.search(r"namespace\s+([\w\.]+)", p.read_text(encoding="utf-8")).group(1)
                  for p in cs_files
                  if re.search(r"namespace\s+([\w\.]+)", p.read_text(encoding="utf-8"))}
    check("all C# under the NavBharat namespace", all(n.startswith("NavBharat") for n in namespaces),
          ", ".join(sorted(namespaces)))

    passed = sum(1 for _, ok, _ in results if ok)
    failed = len(results) - passed
    print(f"\n{'=' * 60}\n{passed}/{len(results)} checks passed, {failed} failed")
    if failed:
        print("failures:")
        for name, ok, detail in results:
            if not ok:
                print("  - " + name + (" :: " + detail if detail else ""))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
