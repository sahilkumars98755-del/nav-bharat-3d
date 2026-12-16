"""Deterministic civic-event seed corpus.

Purpose: the simulation should have dozens of varied problems the moment it opens, without waiting
for a network or a lucky news day. This generates them from the hierarchy itself.

HONESTY: these events are SYNTHETIC. They are not reported incidents and must never be presented as
such. Every record carries `synthetic: true` and a source name that says so, and the runtime HUD
prefixes them. They exist so the world is populated, not to claim anything happened.

Distribution is deterministic: same hierarchy + same seed => same corpus, on any machine.

    python3 tools/news/seed_corpus.py --per-state 12 --out ../unity/Assets/StreamingAssets/problem_events_seed.jsonl
"""
from __future__ import annotations

import argparse
import json
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
import sys
sys.path.insert(0, str(HERE))
from classify import TAXONOMY  # noqa: E402

# metric baseline and plausible spread per problem type, used so a seeded event starts at a
# believable value rather than a random number
PROFILE = {
    "FLOODING":          ("water_level_mm", 90, 320),
    "AIR_POLLUTION":     ("pm25_ugm3", 90, 260),
    "POTHOLES":          ("pothole_mm", 25, 95),
    "TRAFFIC":           ("queue_m", 110, 340),
    "WATER_CRISIS":      ("pressure_bar", 0.4, 1.1),
    "WASTE_MANAGEMENT":  ("bin_fill_pct", 70, 98),
    "WATER_POLLUTION":   ("do_mgl", 1.4, 4.2),
    "POWER_OUTAGE":      ("meters_down", 3, 40),
    "PUBLIC_HEALTH":     ("cases_index", 1.2, 3.6),
    "HEAT_STRESS":       ("wbgt_c", 31.0, 38.0),
    "JUDICIAL_BACKLOG":  ("days_to_disposal", 500, 1400),
    "STRAY_ANIMALS":     ("sightings", 3, 18),
}
TYPES = sorted(TAXONOMY)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hierarchy", default=str(TOOLS.parent / "unity" / "Assets" /
                                              "StreamingAssets" / "hierarchy.json"))
    ap.add_argument("--out", default=str(TOOLS.parent / "unity" / "Assets" /
                                        "StreamingAssets" / "problem_events_seed.jsonl"))
    ap.add_argument("--per-state", type=int, default=12, help="events per state/UT")
    ap.add_argument("--seed", type=int, default=20261216)
    args = ap.parse_args(argv)

    hier = json.loads(Path(args.hierarchy).read_text(encoding="utf-8"))
    states = hier["root"]["children"]
    rows = []

    for si, state in enumerate(states):
        districts = state["children"]
        if not districts:
            continue
        for k in range(args.per_state):
            # deterministic picks: rotate through districts and problem types so every state gets a
            # spread rather than one repeated problem
            d = districts[(si * 7 + k * 3) % len(districts)]
            ptype = TYPES[(si + k * 5) % len(TYPES)]
            rng = zlib.crc32(f"{d['id']}|{ptype}|{k}|{args.seed}".encode())
            metric, lo, hi = PROFILE[ptype]
            frac = (rng % 1000) / 1000.0
            value = round(lo + (hi - lo) * frac, 2)
            severity = round(min(1.0, 0.25 + 0.7 * frac), 3)

            bb = d.get("bbox") or {}
            lat = bb.get("minLat", d["lat"])
            lon = bb.get("minLon", d["lon"])
            jlat = lat + (bb.get("maxLat", lat) - lat) * (((rng >> 8) % 1000) / 1000.0)
            jlon = lon + (bb.get("maxLon", lon) - lon) * (((rng >> 16) % 1000) / 1000.0)

            rows.append({
                "eventId": f"seed_{zlib.crc32(f'{d['id']}|{ptype}|{k}'.encode()):08x}",
                "problemType": ptype,
                "stateId": state["id"],
                "districtId": d["id"],
                "lat": round(jlat, 5), "lon": round(jlon, 5),
                "severity": severity,
                "confidence": 1.0,
                "observedAt": "",
                "source": {"name": "Seed corpus (synthetic demo data)", "url": "", "title":
                           f"Simulated {TAXONOMY[ptype]['label'].lower()} in {d['name']}"},
                "historical": False,
                "synthetic": True,
                "evidence": ["seed-corpus"],
                "metric": metric, "metricValue": value,
                "seed": rng & 0x7FFFFFFF,
            })

    rows.sort(key=lambda r: (r["stateId"], r["districtId"], r["eventId"]))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    by_type = {}
    for r in rows:
        by_type[r["problemType"]] = by_type.get(r["problemType"], 0) + 1
    print(f"[seed] {len(rows)} synthetic events across {len(states)} states -> {out}")
    print(f"[seed] {len(by_type)} problem types, "
          f"{len({r['districtId'] for r in rows})} distinct districts")
    print("[seed] SYNTHETIC: these are demo events, not reported incidents")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
