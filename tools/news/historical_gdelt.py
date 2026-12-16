"""Historical backfill via the GDELT 2.0 DOC API (public, no key, 2015-01-01 onward).

GDELT gives article metadata, not full text, so these records carry lower confidence than live RSS.
Every query is rate-limited and cached; a failed query is skipped, never fatal.

    python3 tools/news/historical_gdelt.py --from 2015-01-01 --to 2026-12-31
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
UA = "NavBharat3D-build/1.0 (+pipeline)"


def _cache_path(cache: Path, key: str) -> Path:
    return cache / f"gdelt_{hashlib.sha1(key.encode()).hexdigest()[:16]}.json"


def query(problem_type: str, term: str, start: str, end: str, cfg: dict, cache: Path,
          offline: bool) -> list[dict]:
    cache.mkdir(parents=True, exist_ok=True)
    key = f"{problem_type}|{start}|{end}"
    cp = _cache_path(cache, key)
    if cp.exists():
        payload = json.loads(cp.read_text(encoding="utf-8"))
    elif offline:
        return []
    else:
        params = {
            "query": f"{term} sourcecountry:IN",
            "mode": "artlist",
            "format": "json",
            "maxrecords": str(cfg.get("maxRecordsPerQuery", 250)),
            "startdatetime": start.replace("-", "") + "000000",
            "enddatetime": end.replace("-", "") + "235959",
            "sort": "hybridrel",
        }
        url = cfg["endpoint"] + "?" + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as resp:
                body = resp.read()
            payload = json.loads(body.decode("utf-8", "replace"))
            cp.write_text(json.dumps(payload), encoding="utf-8")
            time.sleep(6.0)                    # GDELT asks for gentle pacing
        except Exception as exc:  # noqa: BLE001
            print(f"  ! gdelt {problem_type}: {type(exc).__name__}: {exc}", file=sys.stderr)
            return []

    out = []
    for art in payload.get("articles", []) or []:
        title = (art.get("title") or "").strip()
        if not title:
            continue
        seen = str(art.get("seendate") or "")
        published = ""
        if len(seen) >= 8:
            published = f"{seen[0:4]}-{seen[4:6]}-{seen[6:8]}T00:00:00Z"
        out.append({
            "id": "gdelt_" + hashlib.sha1((title + (art.get("url") or "")).encode()).hexdigest()[:12],
            "source": "gdelt",
            "sourceName": art.get("domain") or "GDELT",
            "title": title,
            "summary": f"{art.get('domain','')} {art.get('language','')} {art.get('sourcecountry','')}",
            "link": art.get("url") or "",
            "published": published,
            "historical": True,
            "problemHint": problem_type,
        })
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from", dest="start", default="2015-01-01")
    ap.add_argument("--to", dest="end", default="2026-12-31")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out", default=str(TOOLS / "out" / "historical_articles.jsonl"))
    args = ap.parse_args(argv)

    cfg_all = json.loads((TOOLS / "config" / "feeds.json").read_text(encoding="utf-8"))
    cfg = cfg_all["historical"]
    cache = TOOLS / ".cache" / "gdelt"

    all_rows: list[dict] = []
    for ptype, term in cfg["queries"].items():
        rows = query(ptype, term, args.start, args.end, cfg, cache, args.offline)
        print(f"[gdelt] {ptype:18s} {len(rows):4d} articles")
        all_rows.extend(rows)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for row in all_rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"[gdelt] {len(all_rows)} historical articles -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
