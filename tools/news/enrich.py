"""Fetch the full body text of candidate articles.

RSS gives a headline and a one-line teaser, which is why a keyword classifier finds almost nothing in
it. This stage takes the articles that showed *any* civic vocabulary and fetches the page, so the
classifier sees the paragraphs where the problem is actually described.

Only articles that already showed a signal are fetched: 181 headlines -> ~40 requests, not 181.

    python3 tools/news/enrich.py --in tools/out/raw_articles.jsonl \
        --out tools/out/articles_enriched.jsonl --limit 60
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(HERE))
from classify import TAXONOMY  # noqa: E402

UA = ("Mozilla/5.0 (compatible; NavBharat3D-research/1.0; +build-time corpus fetch)")

_SCRIPT = re.compile(r"<(script|style|noscript|svg|figure|nav|header|footer|aside|form)\b.*?</\1>",
                     re.S | re.I)
# Article containers, keyed by host substring. A publisher's canonical page is a JS shell plus a
# large sidebar of other headlines; extracting the whole page makes every article look like it is
# about everything, which is exactly how a dog-theft story became a "water crisis".
_CONTAINERS = [
    ("thehindu.com", [r'<div[^>]+class="[^"]*articlebodycontent[^"]*"[^>]*>(.*?)</div>\s*</div>']),
    ("timesofindia", [r'<div[^>]+class="[^"]*artText[^"]*"[^>]*>(.*?)</div>\s*</div>',
                      r'<div[^>]+class="[^"]*Normal[^"]*"[^>]*>(.*?)</div>\s*</div>']),
]
_TAG = re.compile(r"<[^>]+>")
_PARA = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S | re.I)
_WS = re.compile(r"[ \t\u00a0]+")


_LINK_ONLY = re.compile(r"^\s*<a\b[^>]*>.*?</a>\s*$", re.S | re.I)

# Page chrome that survives tag-stripping. "Trending" lists are the worst offender: a dog-theft
# story carried a "Bengaluru Water Shortage" trending link and was classified as a water crisis.
_BOILERPLATE = re.compile(
    r"\b(trending|also read|read more|top searches|quick links|follow us|web stories|"
    r"photo gallery|share this article|related stories|recommended for you)\b", re.I)


def clean_body(text: str, title: str = "") -> str:
    """Isolate the article prose.

    Two steps, because publisher pages put chrome both before and inside the story:
      1. if the headline is repeated in the page header, start after it;
      2. then cut at the first boilerplate marker that appears well into the text (so a "Sign In"
         link in the masthead cannot truncate the whole article).
    """
    text = re.sub(r"\s+", " ", text).strip()
    if title:
        needle = re.sub(r"\s+", " ", title).strip().lower()[:45]
        pos = text.lower().find(needle, 0, 900)
        if pos >= 0:
            text = text[pos + len(needle):].lstrip(" |-.–—")
    for match in _BOILERPLATE.finditer(text):
        if match.start() >= 200:
            text = text[: match.start()]
            break
    text = text.strip()
    return text if len(text) >= 300 else ""


def _paragraphs(fragment: str) -> list[str]:
    out = []
    for raw in _PARA.findall(fragment):
        if _LINK_ONLY.match(raw):          # a headline in a "related stories" list, not prose
            continue
        txt = html.unescape(_WS.sub(" ", _TAG.sub(" ", raw))).strip()
        if len(txt) >= 60:
            out.append(txt)
    return out


def extract_text(page: str, url: str = "", title: str = "") -> str:
    """Isolate the article body. Container first, then a link-density-filtered paragraph fallback."""
    body = _SCRIPT.sub(" ", page)

    for host, patterns in _CONTAINERS:
        if host not in url:
            continue
        for pattern in patterns:
            match = re.search(pattern, body, re.S | re.I)
            if match:
                paras = _paragraphs(match.group(1))
                if paras:
                    cleaned = clean_body(" ".join(paras)[:6000], title)
                    if cleaned:
                        return cleaned

    paras = _paragraphs(body)
    if paras:
        # no container match: trust the first paragraphs, which is where the lead lives
        cleaned = clean_body(" ".join(paras[:12])[:6000], title)
        if cleaned:
            return cleaned
    text = html.unescape(_TAG.sub(" ", body))
    return clean_body(_WS.sub(" ", re.sub(r"\s+", " ", text)).strip()[:6000], title)


_STOP = {"the", "and", "for", "with", "from", "that", "this", "will", "have", "been", "after",
         "over", "into", "says", "said", "amid", "your", "their", "about", "more", "than", "what",
         "when", "where", "which", "while", "they", "them", "his", "her", "its", "not", "but"}


def relevant(title: str, body: str, minimum: float = 0.30) -> bool:
    """Is this body actually the article, or a page shell / ad block?

    Some publisher URLs serve a JavaScript shell whose only prose is promotional text. Rather than
    trust the length, require that a reasonable share of the headline's distinctive words appear in
    the body.
    """
    tokens = {t for t in re.findall(r"[a-z]{4,}", title.lower()) if t not in _STOP}
    if not tokens:
        return False
    body_low = body.lower()
    hit = sum(1 for t in tokens if t in body_low)
    return hit / len(tokens) >= minimum


def has_signal(article: dict) -> bool:
    text = f"{article.get('title','')} {article.get('summary','')}".lower()
    for spec in TAXONOMY.values():
        for term in spec["strong"] + spec["weak"]:
            if term in text:
                return True
    return False


def url_variants(url: str) -> list[str]:
    """Same article, several templates. Some publishers serve a JS shell on the canonical URL and
    real prose on the AMP one, so we try both and keep whichever yields more text."""
    variants = [url]
    if "/articleshow/" in url:
        variants.append(url.replace("/articleshow/", "/amp_articleshow/"))
    if url.endswith(".cms"):
        variants.append(url + "/amp")
    return variants


def fetch(url: str, timeout: int = 20) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                  "Accept-Language": "en-IN,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            raw = resp.read(600_000)
        return raw.decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 - a dead link is not a build failure
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--in", dest="src", default=str(TOOLS / "out" / "raw_articles.jsonl"))
    ap.add_argument("--out", default=str(TOOLS / "out" / "articles_enriched.jsonl"))
    ap.add_argument("--limit", type=int, default=80)
    ap.add_argument("--sleep", type=float, default=0.5)
    args = ap.parse_args(argv)

    rows = [json.loads(line) for line in Path(args.src).read_text(encoding="utf-8").splitlines()
            if line.strip()]
    candidates = [r for r in rows if has_signal(r)][: args.limit]
    print(f"[enrich] {len(rows)} articles, {len(candidates)} carry a civic signal, fetching")

    enriched = 0
    for i, article in enumerate(candidates, 1):
        best = ""
        for url in url_variants(article.get("link", "")):
            page = fetch(url)
            if not page:
                continue
            text = extract_text(page, url, article.get("title", ""))
            if len(text) > len(best):
                best = text
            if len(best) >= 1200:
                break
        if (len(best) >= 400 and len(best) > max(300, len(article.get("summary", "")))
                and relevant(article.get("title", ""), best)):
            article["body"] = best
            enriched += 1
        else:
            article.pop("body", None)
        if i % 10 == 0:
            print(f"  ... {i}/{len(candidates)} fetched, {enriched} with usable body")
        time.sleep(args.sleep)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"[enrich] {enriched}/{len(candidates)} bodies attached -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
