"""Validate and compile the fix-chain DSL into the runtime state machine.

This is the guard rail for requirement 3. A chain cannot ship unless it has an ordered
DETECT..LEDGER sequence, at least one VERIFY step carrying a measurable evidence key, and a
resolution whose metric is one of those evidence keys. That makes "and then the AI fixed it" a
checkable claim: there is a before number, an after number, and the step that measured them.

    python3 tools/civic/fixchain_compiler.py --out ../unity/Assets/StreamingAssets/fixchains.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "news"))
from classify import TAXONOMY  # noqa: E402

PHASES = ["DETECT", "CLASSIFY", "DECIDE", "NUDGE", "DEPLOY", "ACT", "VERIFY", "LEDGER"]
ACTORS = {"SENSOR", "DRONE", "BOLLARD", "PAVER", "NUDGE", "QUEUE", "VERIFIER"}
HABITS = ["LITTERING", "WRONG_SIDE_RIDING", "HONKING", "SPITTING", "WATER_WASTE",
          "WASTE_NOT_SEGREGATED"]
REQUIRED_PHASES = ["DETECT", "VERIFY", "LEDGER"]


class ChainError(Exception):
    pass


def validate_chain(chain: dict) -> list[str]:
    errs: list[str] = []
    cid = chain.get("id", "<no id>")
    for key in ("id", "title", "trigger", "steps", "resolution"):
        if key not in chain:
            errs.append(f"{cid}: missing '{key}'")
    if errs:
        return errs

    if not cid.startswith("chain.") or cid.count(".") != 2:
        errs.append(f"{cid}: id must look like chain.<name>.<version>")

    steps = chain["steps"]
    if len(steps) < 4:
        errs.append(f"{cid}: needs at least 4 steps, has {len(steps)}")

    seen: set[str] = set()
    last_rank = -1
    for step in steps:
        sid = step.get("id", "")
        if not sid:
            errs.append(f"{cid}: a step has no id")
            continue
        if sid in seen:
            errs.append(f"{cid}: duplicate step id {sid}")
        seen.add(sid)

        phase = step.get("phase")
        if phase not in PHASES:
            errs.append(f"{cid}.{sid}: bad phase {phase!r}")
        else:
            rank = PHASES.index(phase)
            if rank < last_rank:
                errs.append(f"{cid}.{sid}: phase {phase} runs after a later phase "
                            f"({PHASES[last_rank]}) -- the chain must be monotonic")
            last_rank = max(last_rank, rank)

        if step.get("actor") not in ACTORS:
            errs.append(f"{cid}.{sid}: bad actor {step.get('actor')!r}")
        dur = step.get("durationSec")
        if not isinstance(dur, (int, float)) or not (0.2 <= float(dur) <= 30):
            errs.append(f"{cid}.{sid}: durationSec {dur!r} out of range 0.2..30")
        if not step.get("anim"):
            errs.append(f"{cid}.{sid}: missing anim cue (nothing to render)")
        if not step.get("emits"):
            errs.append(f"{cid}.{sid}: missing telemetry emits key")

    phases = {s.get("phase") for s in steps}
    for req in REQUIRED_PHASES:
        if req not in phases:
            errs.append(f"{cid}: missing required phase {req}")

    verifies = [s for s in steps if s.get("phase") == "VERIFY"]
    if not verifies:
        errs.append(f"{cid}: no VERIFY step -- an unverified fix is not a fix")
    for v in verifies:
        if not v.get("evidence"):
            errs.append(f"{cid}.{v.get('id')}: VERIFY step has no measurable evidence key")

    res = chain["resolution"]
    for key in ("requires", "metric", "before", "after"):
        if key not in res:
            errs.append(f"{cid}: resolution missing '{key}'")
    if errs:
        return errs

    if not isinstance(res["requires"], list) or not res["requires"]:
        errs.append(f"{cid}: resolution.requires must be a non-empty list")
    else:
        missing = [r for r in res["requires"] if r not in seen]
        if missing:
            errs.append(f"{cid}: resolution requires unknown steps {missing}")

    evidence_keys = {s.get("evidence") for s in steps if s.get("evidence")}
    if res["metric"] not in evidence_keys:
        errs.append(f"{cid}: resolution.metric {res['metric']!r} is never measured by any step "
                    f"(evidence keys: {sorted(evidence_keys)})")
    if float(res["before"]) == float(res["after"]):
        errs.append(f"{cid}: before == after, nothing changed")

    trig = chain["trigger"]
    if trig.get("kind") == "problem" and trig.get("problemType") not in TAXONOMY:
        errs.append(f"{cid}: trigger.problemType {trig.get('problemType')!r} not in taxonomy")
    if trig.get("kind") == "habit" and trig.get("habitType") not in HABITS:
        errs.append(f"{cid}: trigger.habitType {trig.get('habitType')!r} unknown")
    if trig.get("kind") not in ("problem", "habit"):
        errs.append(f"{cid}: trigger.kind must be problem|habit")
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", nargs="*", default=[str(HERE / "fixchains" / "problems.json"),
                                                str(HERE / "fixchains" / "habits.json")])
    ap.add_argument("--out", default=str(HERE.parent.parent / "unity" / "Assets" /
                                         "StreamingAssets" / "fixchains.json"))
    args = ap.parse_args(argv)

    chains: list[dict] = []
    for src in args.src:
        payload = json.loads(Path(src).read_text(encoding="utf-8"))
        if payload.get("schemaVersion") != 1:
            print(f"[fixchain] {src}: unsupported schemaVersion", file=sys.stderr)
            return 2
        chains.extend(payload.get("chains", []))

    errors: list[str] = []
    ids: set[str] = set()
    triggers: set[str] = set()
    for chain in chains:
        errors.extend(validate_chain(chain))
        cid = chain.get("id", "")
        if cid in ids:
            errors.append(f"duplicate chain id {cid}")
        ids.add(cid)
        trig = chain.get("trigger", {})
        key = trig.get("problemType") or trig.get("habitType") or ""
        if key in triggers:
            errors.append(f"two chains claim trigger {key}")
        triggers.add(key)

    missing_problems = [p for p in TAXONOMY if p not in triggers]
    missing_habits = [h for h in HABITS if h not in triggers]
    for p in missing_problems:
        errors.append(f"no chain covers problem type {p}")
    for h in missing_habits:
        errors.append(f"no chain covers habit {h}")

    if errors:
        print(f"[fixchain] FAILED with {len(errors)} error(s):", file=sys.stderr)
        for e in errors:
            print("  - " + e, file=sys.stderr)
        return 1

    chains.sort(key=lambda c: (c["trigger"]["kind"], c["id"]))
    total_sec = sum(c["estimatedSec"] for c in chains)
    payload = {
        "schemaVersion": 1,
        "chainCount": len(chains),
        "stepCount": sum(len(c["steps"]) for c in chains),
        "totalEstimatedSec": round(total_sec, 2),
        "chains": chains,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1), encoding="utf-8")

    coverage = {
        "problemTypes": {p: next(c["id"] for c in chains
                                 if c["trigger"].get("problemType") == p) for p in TAXONOMY},
        "habits": {h: next(c["id"] for c in chains if c["trigger"].get("habitType") == h)
                   for h in HABITS},
        "chains": len(chains),
        "steps": payload["stepCount"],
        "avgStepsPerChain": round(payload["stepCount"] / len(chains), 2),
        "verified": all(any(s["phase"] == "VERIFY" for s in c["steps"]) for c in chains),
    }
    (out.parent / "fixchain_coverage.json").write_text(json.dumps(coverage, indent=1),
                                                       encoding="utf-8")
    print(f"[fixchain] OK: {len(chains)} chains, {payload['stepCount']} steps, "
          f"{total_sec:.1f}s of animation total -> {out}")
    for c in chains:
        print(f"  {c['id']:34s} {c['trigger'].get('problemType') or c['trigger'].get('habitType'):22s}"
              f" {len(c['steps'])} steps {c['estimatedSec']:5.1f}s  "
              f"{c['resolution']['metric']} {c['resolution']['before']} -> {c['resolution']['after']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
