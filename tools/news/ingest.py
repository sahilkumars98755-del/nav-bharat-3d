"""Fetch and normalise RSS/Atom items from the configured feeds.

No feedparser dependency: ElementTree handles RSS 2.0 and Atom 1.0, which is all these feeds use,
and it keeps the pipeline installable anywhere. Feed rot is expected -- a dead feed is logged and
skipped, never fatal.

    python3 tools/news/ingest.py --offline
    python3 tools/news/ingest.py --out tools/out/raw_articles.jsonl --limit-per-feed 120
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
UA = "NavBharat3D-build/1.0 (+pipeline)"

ATOM = "{http://www.w3.org/2005/Atom}"


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = (text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#39;", "'")
                .replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">"))
    return re.sub(r"\s+", " ", text).strip()


def _iso(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        return parsedate_to_datetime(raw).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:  # noqa: BLE001
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue
    return ""


def parse_feed(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    items: list[dict] = []

    for item in root.iter("item"):                       # RSS 2.0
        items.append({
            "title": _strip_html(item.findtext("title", "")),
            "summary": _strip_html(item.findtext("description", "")),
            "link": (item.findtext("link", "") or "").strip(),
            "published": _iso(item.findtext("pubDate", "")),
            "guid": (item.findtext("guid", "") or item.findtext("link", "") or "").strip(),
        })

    for entry in root.iter(f"{ATOM}entry"):              # Atom 1.0
        link_el = entry.find(f"{ATOM}link")
        items.append({
            "title": _strip_html(entry.findtext(f"{ATOM}title", "")),
            "summary": _strip_html(entry.findtext(f"{ATOM}summary", "") or
                                   entry.findtext(f"{ATOM}content", "")),
            "link": (link_el.get("href", "") if link_el is not None else ""),
            "published": _iso(entry.findtext(f"{ATOM}updated", "") or
                              entry.findtext(f"{ATOM}published", "")),
            "guid": (entry.findtext(f"{ATOM}id", "") or "").strip(),
        })
    return [i for i in items if i["title"]]


def _fingerprint(title: str) -> str:
    toks = re.findall(r"[a-z0-9]+", title.lower())
    return hashlib.sha1(" ".join(toks[:14]).encode()).hexdigest()[:16]


def _fetch(url: str, timeout: int = 25) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                print(f"  ! {url} -> HTTP {resp.status}", file=sys.stderr)
                return None
            return resp.read()
    except Exception as exc:  # noqa: BLE001 - a dead feed must not stop the build
        print(f"  ! {url} -> {type(exc).__name__}: {exc}", file=sys.stderr)
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", help="parse the bundled fixture instead")
    ap.add_argument("--limit-per-feed", type=int, default=200)
    ap.add_argument("--out", default=str(TOOLS / "out" / "raw_articles.jsonl"))
    args = ap.parse_args(argv)

    cfg = json.loads((TOOLS / "config" / "feeds.json").read_text(encoding="utf-8"))
    seen: set[str] = set()
    articles: list[dict] = []

    if args.offline:
        fixture = TOOLS / "fixtures" / "sample_feed.xml"
        sources = [{"id": "fixture", "name": "Fixture Wire (synthetic test data)",
                    "urls": [str(fixture)], "local": True}]
    else:
        sources = cfg["sources"]

    for src in sources:
        for url in src["urls"]:
            print(f"[ingest] {src['id']}: {url}")
            if src.get("local") or url.startswith("/") or Path(url).exists():
                payload = Path(url).read_bytes()
            else:
                payload = _fetch(url)
                time.sleep(0.4)                          # be a decent citizen
            if not payload:
                continue
            try:
                items = parse_feed(payload)
            except ET.ParseError as exc:
                print(f"  ! parse error: {exc}", file=sys.stderr)
                continue
            for it in items[: args.limit_per_feed]:
                fp = _fingerprint(it["title"])
                if fp in seen:
                    continue
                seen.add(fp)
                articles.append({
                    "id": f"{src['id']}_{fp}",
                    "source": src["id"],
                    "sourceName": src["name"],
                    "title": it["title"],
                    "summary": it["summary"][:600],
                    "link": it["link"],
                    "published": it["published"],
                    "historical": False,
                })
            print(f"  -> {len(items)} items")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for a in articles:
            fh.write(json.dumps(a, ensure_ascii=False) + "\n")
    print(f"[ingest] {len(articles)} unique articles -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
