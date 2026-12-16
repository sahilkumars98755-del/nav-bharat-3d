"""Classify ingested articles and emit the runtime event stream.

    python3 tools/news/emit_events.py --offline \
        --hierarchy ../unity/Assets/StreamingAssets/hierarchy.json \
        --out ../unity/Assets/StreamingAssets/problem_events.jsonl

Rules that keep the simulation sane:
  * an article with no resolvable district is dropped unless it names a state, in which case it is
    placed at a deterministically chosen district of that state
  * lat/lon is jittered inside the district bbox from the eventId seed (same event -> same point)
  * at most --per-district events of one problem type per district, highest severity kept
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from classify import Gazetteer, TAXONOMY, classify  # noqa: E402


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def build_index(root: dict):
    """nodeId -> node, plus state -> [district ids]."""
    index: dict[str, dict] = {}
    by_state: dict[str, list[str]] = defaultdict(list)

    def walk(node, parent_state=""):
        index[node["id"]] = node
        if node["level"] == "state":
            for child in node.get("children", []):
                by_state[node["id"]].append(child["id"])
        for child in node.get("children", []) or []:
            walk(child, node["id"] if node["level"] == "state" else parent_state)

    walk(root)
    return index, by_state


def jitter(bbox: dict, seed: int) -> tuple[float, float]:
    rng = zlib.crc32(str(seed).encode())
    def frac(n):  # cheap deterministic 0..1
        x = (rng * 1103515245 + n * 12345 + 7919) & 0x7FFFFFFF
        return x / 0x7FFFFFFF
    min_lat = bbox.get("minLat", 22.0); max_lat = bbox.get("maxLat", 22.0)
    min_lon = bbox.get("minLon", 79.0); max_lon = bbox.get("maxLon", 79.0)
    lat = min_lat + (max_lat - min_lat) * (0.12 + 0.76 * frac(1))
    lon = min_lon + (max_lon - min_lon) * (0.12 + 0.76 * frac(2))
    return round(lat, 5), round(lon, 5)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hierarchy", default=str(HERE.parent.parent / "unity" / "Assets" /
                                              "StreamingAssets" / "hierarchy.json"))
    ap.add_argument("--live", default=str(HERE.parent / "out" / "raw_articles.jsonl"))
    ap.add_argument("--historical", default=str(HERE.parent / "out" / "historical_articles.jsonl"))
    ap.add_argument("--out", default=str(HERE.parent.parent / "unity" / "Assets" /
                                        "StreamingAssets" / "problem_events.jsonl"))
    ap.add_argument("--per-district", type=int, default=3)
    ap.add_argument("--max-events", type=int, default=20000)
    ap.add_argument("--offline", action="store_true",
                    help="accepted for CLI symmetry; missing inputs are simply treated as empty")
    args = ap.parse_args(argv)

    hierarchy = json.loads(Path(args.hierarchy).read_text(encoding="utf-8"))
    index, by_state = build_index(hierarchy["root"])
    gz = Gazetteer.from_hierarchy(args.hierarchy)

    articles = load_jsonl(Path(args.live)) + load_jsonl(Path(args.historical))
    print(f"[events] {len(articles)} articles in")

    records: list[dict] = []
    dropped_unresolved = 0
    for art in articles:
        hint = art.get("problemHint")
        rec = classify(art, gz)
        if rec is None and hint:
            # GDELT rows arrive pre-typed by their query; trust the query over the lexicon
            state_id, district_id = gz.resolve(art.get("title", ""))
            rec = {"problemType": hint, "label": TAXONOMY.get(hint, {}).get("label", hint),
                   "stateId": state_id, "districtId": district_id, "severity": 0.45,
                   "confidence": 0.4, "evidence": ["gdelt-query"], "sourceId": art.get("source"),
                   "sourceName": art.get("sourceName"), "sourceUrl": art.get("link", ""),
                   "title": art.get("title", ""), "observedAt": art.get("published", ""),
                   "articleId": art.get("id", ""), "historical": bool(art.get("historical"))}
        if rec is None:
            continue

        sid, did = rec["stateId"], rec["districtId"]
        if not did and sid and by_state.get(sid):
            # deterministic district choice: seeded by the article, not random per build
            h = zlib.crc32(rec["articleId"].encode())
            did = by_state[sid][h % len(by_state[sid])]
            rec["districtId"] = did
        if not did:
            dropped_unresolved += 1
            continue

        node = index.get(did) or index.get(sid)
        if node is None:
            dropped_unresolved += 1
            continue

        eid = "evt_" + hashlib.sha1(f"{rec['articleId']}|{rec['problemType']}".encode()).hexdigest()[:10]
        lat, lon = jitter(node.get("bbox", {}), zlib.crc32(eid.encode()))
        records.append({
            "eventId": eid,
            "problemType": rec["problemType"],
            "stateId": sid or node.get("parentId", ""),
            "districtId": did,
            "lat": lat, "lon": lon,
            "severity": round(float(rec["severity"]), 3),
            "confidence": round(float(rec["confidence"]), 3),
            "observedAt": rec.get("observedAt", ""),
            "source": {"name": rec.get("sourceName", ""), "url": rec.get("sourceUrl", ""),
                       "title": rec.get("title", "")},
            "historical": bool(rec.get("historical")),
            "evidence": rec.get("evidence", []),
            "seed": zlib.crc32(eid.encode()) & 0x7FFFFFFF,
        })

    # dedupe, then cap per (district, type)
    seen: set[str] = set()
    unique = []
    for r in sorted(records, key=lambda r: (-r["severity"], r["eventId"])):
        if r["eventId"] in seen:
            continue
        seen.add(r["eventId"])
        unique.append(r)

    kept, counts = [], Counter()
    for r in unique:
        key = (r["districtId"], r["problemType"])
        if counts[key] >= args.per_district:
            continue
        counts[key] += 1
        kept.append(r)
        if len(kept) >= args.max_events:
            break

    kept.sort(key=lambda r: (r["stateId"], r["districtId"], r["eventId"]))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for r in kept:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    by_type = Counter(r["problemType"] for r in kept)
    by_state = Counter(r["stateId"] for r in kept)
    report = {
        "articles": len(articles), "events": len(kept),
        "droppedUnresolved": dropped_unresolved,
        "byProblemType": dict(by_type.most_common()),
        "byState": dict(by_state.most_common(20)),
        "historical": sum(1 for r in kept if r["historical"]),
    }
    (out.parent / "problem_events.report.json").write_text(json.dumps(report, indent=1),
                                                           encoding="utf-8")
    print(f"[events] {len(kept)} events ({report['historical']} historical), "
          f"{dropped_unresolved} unresolved dropped -> {out}")
    print("[events] " + ", ".join(f"{k}:{v}" for k, v in by_type.most_common()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
