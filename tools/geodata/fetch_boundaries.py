"""Download public administrative boundaries, with caching and an offline fallback.

Sources are DataMeet's mirrors of Census 2011 boundaries (public domain-ish, CC-BY). Each candidate
URL is tried in order; the first that parses wins and is cached with a sha256 sidecar so a rebuild is
byte-identical.

    python3 tools/geodata/fetch_boundaries.py --levels state,district --out tools/.cache/geodata
    python3 tools/geodata/fetch_boundaries.py --offline        # synthetic fixtures, for tests
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(HERE))
from geo_common import load_geojson  # noqa: E402

UA = "NavBharat3D-build/1.0 (+pipeline; contact: local build)"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: Path, timeout: int = 120) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise urllib.error.HTTPError(url, resp.status, "bad status", resp.headers, None)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".part")
        with open(tmp, "wb") as fh:
            shutil.copyfileobj(resp, fh, length=1 << 20)
        tmp.replace(dest)


def fetch_level(level: str, cfg: dict, out_dir: Path, offline: bool, refresh: bool) -> dict:
    dest = out_dir / f"{level}.geojson"
    meta_path = out_dir / f"{level}.meta.json"

    if offline:
        fixture = TOOLS / "fixtures" / "synthetic_boundaries.geojson"
        if not fixture.exists():
            raise FileNotFoundError(f"offline fixture missing: {fixture}")
        shutil.copyfile(fixture, dest)
        meta = {"level": level, "source": "fixtures/synthetic_boundaries.geojson",
                "synthetic": True, "sha256": _sha256(dest), "bytes": dest.stat().st_size}
        meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
        print(f"[geodata] {level:11s} OFFLINE fixture (synthetic, not real geography)")
        return meta

    if dest.exists() and meta_path.exists() and not refresh:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        print(f"[geodata] {level:11s} cached  {meta['source']}  {dest.stat().st_size/1e6:.1f} MB")
        return meta

    errors: list[str] = []
    for url in cfg.get("candidates", []):
        try:
            print(f"[geodata] {level:11s} GET {url}")
            _download(url, dest)
            data = load_geojson(dest)  # parse gate: a 200 with an HTML error page must not pass
            n = len(data.get("features", []))
            if n == 0:
                raise ValueError("zero features")
            meta = {"level": level, "source": url, "synthetic": False, "features": n,
                    "sha256": _sha256(dest), "bytes": dest.stat().st_size}
            meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
            print(f"[geodata] {level:11s} OK {n} features, {dest.stat().st_size/1e6:.1f} MB")
            return meta
        except Exception as exc:  # noqa: BLE001 - try the next mirror
            errors.append(f"{url} -> {type(exc).__name__}: {exc}")
            dest.unlink(missing_ok=True)

    raise RuntimeError(
        "all sources failed for level %r:\n  %s\n"
        "Retry later, or run with --offline to exercise the pipeline on synthetic geometry."
        % (level, "\n  ".join(errors)))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--levels", default="state,district",
                    help="comma list of state,district,subdistrict")
    ap.add_argument("--out", default=str(TOOLS / ".cache" / "geodata"))
    ap.add_argument("--offline", action="store_true", help="use synthetic fixtures, no network")
    ap.add_argument("--refresh", action="store_true", help="ignore cache and re-download")
    args = ap.parse_args(argv)

    cfg_all = json.loads((TOOLS / "config" / "geodata_sources.json").read_text(encoding="utf-8"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = {"levels": {}, "offline": args.offline}
    for level in [x.strip() for x in args.levels.split(",") if x.strip()]:
        if level not in cfg_all:
            print(f"[geodata] unknown level {level!r}, skipping", file=sys.stderr)
            continue
        manifest["levels"][level] = fetch_level(level, cfg_all[level], out_dir, args.offline,
                                               args.refresh)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
