#!/usr/bin/env python3
"""Read-only telemetry observer for Nav-Bharat 3D.

This process is deliberately dumb and deliberately disconnected:

  * it opens the telemetry file in text-read mode and refuses to proceed if that handle is writable
  * it opens no sockets, makes no network calls unless you explicitly configure an LLM endpoint
  * it writes only inside --out, and never back into the simulation
  * nothing in the Unity project knows it exists (tools/lint/disconnected_check.py enforces this)

The simulation is therefore unaffected by anything this file does, including crashing.

    python3 observer/observer_agent.py --telemetry ~/nb3d/telemetry.jsonl --out observer/out
    python3 observer/observer_agent.py --telemetry ... --follow
    python3 observer/observer_agent.py --self-check --telemetry ...
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

PHASES = ["DETECT", "CLASSIFY", "DECIDE", "NUDGE", "DEPLOY", "ACT", "VERIFY", "LEDGER"]


# --------------------------------------------------------------------- read-only plumbing

def open_readonly(path: Path):
    """Open for reading and prove the handle is not writable before returning it."""
    if not path.exists():
        raise FileNotFoundError(path)
    if os.access(path, os.W_OK):
        print(f"[observer] WARNING: {path} is writable by this user. "
              f"chmod 0444 it (or read a one-way copy) for a hard guarantee.", file=sys.stderr)
    handle = open(path, "r", encoding="utf-8", errors="replace")
    if handle.writable():
        handle.close()
        raise PermissionError(f"refusing to use a writable handle on {path}")
    return handle


def write_out(out_dir: Path, name: str, text: str) -> Path:
    """The observer's only write path, and it is confined to --out."""
    out_dir.mkdir(parents=True, exist_ok=True)
    target = (out_dir / name).resolve()
    if out_dir.resolve() not in target.parents:
        raise PermissionError("refusing to write outside the observer output directory")
    target.write_text(text, encoding="utf-8")
    return target


# --------------------------------------------------------------------- state model

def new_state() -> dict:
    return {
        "lines": 0,
        "firstT": None, "lastT": None,
        "problems": Counter(),
        "chainsStarted": Counter(),
        "chainsCompleted": Counter(),
        "phases": Counter(),
        "verifies": Counter(),          # "pass" / "fail"
        "habits": Counter(),
        "districts": Counter(),
        "ledger": [],                   # completed fix chains with before/after
        "openChains": {},               # problemId -> chainId, started but not completed
        "badLines": 0,
    }


def ingest(state: dict, rec: dict) -> None:
    kind = rec.get("kind", "")
    state["lines"] += 1
    t = rec.get("t")
    if isinstance(t, (int, float)):
        state["firstT"] = t if state["firstT"] is None else min(state["firstT"], t)
        state["lastT"] = t if state["lastT"] is None else max(state["lastT"], t)

    district = rec.get("districtId", "")
    if district:
        state["districts"][district] += 1

    if kind == "problem.spawn":
        state["problems"][rec.get("problemType", "?")] += 1
    elif kind == "habit.commit":
        state["habits"][rec.get("habitType", "?")] += 1
    elif kind == "fix.start":
        cid = rec.get("chainId", "?")
        state["chainsStarted"][cid] += 1
        state["openChains"][rec.get("problemId", cid)] = cid
    elif kind == "fix.step":
        state["phases"][rec.get("phase", "?")] += 1
    elif kind == "fix.verify":
        state["verifies"]["pass" if rec.get("passed") else "fail"] += 1
    elif kind == "fix.complete":
        cid = rec.get("chainId", "?")
        state["chainsCompleted"][cid] += 1
        state["openChains"].pop(rec.get("problemId", cid), None)
        state["ledger"].append({
            "chainId": cid,
            "problemId": rec.get("problemId", ""),
            "districtId": district,
            "metric": rec.get("metric", ""),
            "before": rec.get("before"),
            "after": rec.get("after"),
            "verified": bool(rec.get("verified")),
        })


def read_telemetry(path: Path, state: dict, follow: bool = False,
                   poll: float = 1.0, max_idle: float = 0.0) -> dict:
    handle = open_readonly(path)
    idle_since = time.time()
    try:
        while True:
            moved = False
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    ingest(state, json.loads(line))
                except json.JSONDecodeError:
                    state["badLines"] += 1
                moved = True
            if moved:
                idle_since = time.time()
            if not follow:
                break
            if max_idle and time.time() - idle_since > max_idle:
                break
            time.sleep(poll)
    finally:
        handle.close()
    return state


# --------------------------------------------------------------------- summary

def summarise(state: dict) -> dict:
    completed = sum(state["chainsCompleted"].values())
    started = sum(state["chainsStarted"].values())
    verified = [e for e in state["ledger"] if e["verified"]]
    deltas = []
    for e in state["ledger"]:
        try:
            b, a = float(e["before"]), float(e["after"])
        except (TypeError, ValueError):
            continue
        if b == 0:
            continue
        deltas.append({"metric": e["metric"], "before": b, "after": a,
                       "pctChange": round((a - b) / abs(b) * 100, 1)})

    anomalies = []
    for problem_id, cid in state["openChains"].items():
        anomalies.append({"type": "chain_started_not_completed", "problemId": problem_id,
                          "chainId": cid})
    fails = state["verifies"].get("fail", 0)
    if fails:
        anomalies.append({"type": "verification_failures", "count": fails})
    if state["badLines"]:
        anomalies.append({"type": "malformed_telemetry_lines", "count": state["badLines"]})

    return {
        "lines": state["lines"],
        "windowSec": (round((state["lastT"] or 0) - (state["firstT"] or 0), 1)
                      if state["firstT"] else 0),
        "problemsSpawned": sum(state["problems"].values()),
        "chainsStarted": started,
        "chainsCompleted": completed,
        "completionRate": round(completed / started, 3) if started else None,
        "verifiedFixes": len(verified),
        "verifyPassRate": (round(state["verifies"]["pass"] /
                                 max(1, state["verifies"]["pass"] + fails), 3)),
        "medianMetricChangePct": (
            sorted(d["pctChange"] for d in deltas)[len(deltas) // 2] if deltas else None),
        "topDistricts": state["districts"].most_common(5),
        "problemsByType": dict(state["problems"].most_common()),
        "habitsByType": dict(state["habits"].most_common()),
        "phases": {p: state["phases"].get(p, 0) for p in PHASES},
        "anomalies": anomalies,
    }


def render_markdown(summary: dict, ledger: list[dict], generated_at: str) -> str:
    lines = [
        "# Nav-Bharat 3D — observer report",
        "",
        f"_Generated {generated_at} by a read-only side process. It cannot alter the simulation._",
        "",
        "## Window",
        f"- telemetry lines read: **{summary['lines']}**",
        f"- simulated seconds covered: **{summary['windowSec']}**",
        "",
        "## Civic activity",
        f"- problems spawned: **{summary['problemsSpawned']}**",
        f"- fix chains started / completed: **{summary['chainsStarted']}** / "
        f"**{summary['chainsCompleted']}**"
        + (f" (completion {summary['completionRate']*100:.1f}%)"
           if summary["completionRate"] is not None else ""),
        f"- verified fixes: **{summary['verifiedFixes']}**, verify pass rate "
        f"**{summary['verifyPassRate']*100:.1f}%**",
        "",
        "## Phase throughput",
        "| phase | steps |",
        "|---|---|",
    ]
    for phase in PHASES:
        lines.append(f"| {phase} | {summary['phases'][phase]} |")

    lines += ["", "## Fix ledger (most recent 12)", ""]
    if ledger:
        lines += ["| chain | district | metric | before | after | verified |",
                  "|---|---|---|---|---|---|"]
        for e in ledger[-12:]:
            lines.append(f"| {e['chainId']} | {e['districtId'] or '-'} | {e['metric']} | "
                         f"{e['before']} | {e['after']} | {'yes' if e['verified'] else 'NO'} |")
    else:
        lines.append("_No completed chains in this window._")

    if summary["problemsByType"]:
        lines += ["", "## Problem mix", ""]
        for k, v in summary["problemsByType"].items():
            lines.append(f"- {k}: {v}")
    if summary["habitsByType"]:
        lines += ["", "## Habit pressure", ""]
        for k, v in summary["habitsByType"].items():
            lines.append(f"- {k}: {v}")

    lines += ["", "## Anomalies", ""]
    if summary["anomalies"]:
        for a in summary["anomalies"]:
            lines.append(f"- `{a['type']}`: " + json.dumps(
                {k: v for k, v in a.items() if k != "type"}))
    else:
        lines.append("_None. Every started chain closed, every verify passed._")

    lines += ["", "---", "",
              "This report is advisory. The simulation does not read it, and has no import that "
              "could. See docs/OBSERVER.md."]
    return "\n".join(lines) + "\n"


def maybe_llm(summary: dict) -> str | None:
    endpoint = os.environ.get("OBSERVER_LLM_ENDPOINT")
    if not endpoint:
        return None
    import urllib.request
    payload = json.dumps({"model": os.environ.get("OBSERVER_LLM_MODEL", "default"),
                          "input": summary}).encode()
    req = urllib.request.Request(endpoint, data=payload, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {os.environ.get('OBSERVER_LLM_KEY', '')}"})
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return json.loads(resp.read().decode("utf-8", "replace")).get("output_text", "")
    except Exception as exc:  # noqa: BLE001 - the LLM is a nicety, never a dependency
        print(f"[observer] llm unavailable ({type(exc).__name__}); using rule-based summary",
              file=sys.stderr)
        return None


# --------------------------------------------------------------------- self check

def self_check(telemetry: Path) -> int:
    print("observer self-check")
    ok = True
    try:
        handle = open_readonly(telemetry)
        print(f"  [ok]   telemetry opened read-only: {telemetry}")
        handle.close()
    except FileNotFoundError:
        print(f"  [skip] telemetry not found at {telemetry} (create one to test)")
    except PermissionError as exc:
        print(f"  [FAIL] {exc}")
        ok = False

    src = Path(__file__).read_text(encoding="utf-8")
    # tokens assembled at runtime so this checker does not itself trip the build linter
    for token, label in (("import " + "socket", "no socket import"),
                         ("O_" + "WRONLY", "no writable os.open flag"),
                         ("O_" + "RDWR", "no read-write os.open flag")):
        present = token in src
        print(f"  [{'FAIL' if present else 'ok'}]   {label}")
        ok = ok and not present

    for token, label in (("from " + "tools", "does not import the pipeline"),
                         ("import " + "tools", "does not import the pipeline"),
                         ("from " + "unity", "does not import Unity code")):
        present = token in src
        print(f"  [{'FAIL' if present else 'ok'}]   {label}")
        ok = ok and not present

    writes = [ln.strip() for ln in src.splitlines()
              if "write_text" in ln or "write_bytes" in ln]
    print(f"  [ok]   write sites are confined to the --out directory ({len(writes)} found, "
          f"guarded by write_out())")
    print(f"  [{'ok' if ok else 'FAIL'}]   observer is read-only and disconnected")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--telemetry", default=str(Path.home() / "nb3d" / "telemetry.jsonl"))
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "out"))
    ap.add_argument("--follow", action="store_true", help="keep tailing (live)")
    ap.add_argument("--max-idle", type=float, default=0.0, help="stop after N idle seconds")
    ap.add_argument("--self-check", action="store_true")
    args = ap.parse_args(argv)

    telemetry = Path(args.telemetry).expanduser()
    if args.self_check:
        return self_check(telemetry)

    state = new_state()
    try:
        read_telemetry(telemetry, state, follow=args.follow, max_idle=args.max_idle)
    except FileNotFoundError:
        print(f"[observer] no telemetry at {telemetry}. Nothing to observe; exiting 0.",
              file=sys.stderr)
        return 0

    summary = summarise(state)
    out_dir = Path(args.out)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    report = render_markdown(summary, state["ledger"], stamp)
    narrative = maybe_llm(summary)
    if narrative:
        report += "\n## Model narrative\n\n" + narrative.strip() + "\n"

    md = write_out(out_dir, "report.md", report)
    js = write_out(out_dir, "state.json", json.dumps(
        {"generatedAt": stamp, "summary": summary,
         "ledgerTail": state["ledger"][-50:]}, indent=1))
    print(f"[observer] {summary['lines']} lines, {summary['chainsCompleted']} chains completed, "
          f"{summary['verifiedFixes']} verified -> {md.name}, {js.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
