"""Nav-Bharat 3D build pipeline.

    python3 tools/pipeline.py --profile dev            # ~2 min, small assets, offline-safe
    python3 tools/pipeline.py --profile full           # 4K assets + historical news, ~40-60 min
    python3 tools/pipeline.py --profile dev --offline  # no network at all (fixtures)

Every stage is a separate process with its own exit code; the pipeline stops at the first failure
rather than shipping a half-built StreamingAssets folder.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
UNITY = REPO / "unity"
STREAMING = UNITY / "Assets" / "StreamingAssets"
GENERATED = UNITY / "Assets" / "Generated"
OUT = TOOLS / "out"

PROFILES = {
    "dev": dict(
        geodata_levels="state,district", relief_res=512, state_verts=24000, state_verts_lod1=6000,
        overview_verts=20000, plate_rows=48, tex_res=512, tex_jobs=2, news_limit=120,
        historical=False, live_news=False, dist_downsample=1,
    ),
    "full": dict(
        geodata_levels="state,district,subdistrict", relief_res=4096, state_verts=260000,
        state_verts_lod1=65000, overview_verts=120000, plate_rows=96, tex_res=4096, tex_jobs=3,
        news_limit=400, historical=True, live_news=True, dist_downsample=2,
    ),
}


def run(label: str, args: list[str]) -> None:
    print(f"\n=== {label} ===")
    t0 = time.time()
    proc = subprocess.run([sys.executable, *args], cwd=str(REPO))
    if proc.returncode != 0:
        raise SystemExit(f"stage '{label}' failed with exit code {proc.returncode}")
    print(f"--- {label} ok in {time.time()-t0:.1f}s")


def dir_bytes(path: Path) -> dict:
    if not path.exists():
        return {"bytes": 0, "files": 0}
    total = files = 0
    for p in path.rglob("*"):
        if p.is_file():
            total += p.stat().st_size
            files += 1
    return {"bytes": total, "files": files}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profile", choices=list(PROFILES), default="dev")
    ap.add_argument("--offline", action="store_true", help="no network at all: fixtures everywhere")
    ap.add_argument("--geodata-offline", action="store_true", help="synthetic boundaries only")
    ap.add_argument("--news-offline", action="store_true", help="fixture headlines only")
    ap.add_argument("--skip-meshes", action="store_true")
    ap.add_argument("--skip-textures", action="store_true")
    ap.add_argument("--skip-news", action="store_true")
    args = ap.parse_args(argv)

    cfg = dict(PROFILES[args.profile])
    geodata_offline = args.offline or args.geodata_offline
    news_offline = args.offline or args.news_offline
    if news_offline:
        cfg["historical"] = False
        cfg["live_news"] = False
    OUT.mkdir(parents=True, exist_ok=True)
    STREAMING.mkdir(parents=True, exist_ok=True)
    t_start = time.time()

    offline = ["--offline"] if geodata_offline else []
    run("geodata", ["tools/geodata/fetch_boundaries.py", "--levels", cfg["geodata_levels"],
                    "--out", str(TOOLS / ".cache" / "geodata"), *offline])
    run("hierarchy", ["tools/geodata/build_hierarchy.py",
                      "--cache", str(TOOLS / ".cache" / "geodata"),
                      "--out", str(STREAMING / "hierarchy.json")])

    if not args.skip_meshes:
        run("relief meshes", [
            "tools/geodata/build_relief_mesh.py",
            "--cache", str(TOOLS / ".cache" / "geodata"),
            "--hierarchy", str(STREAMING / "hierarchy.json"),
            "--out", str(GENERATED),
            "--res", str(cfg["relief_res"]),
            "--state-verts", str(cfg["state_verts"]),
            "--state-verts-lod1", str(cfg["state_verts_lod1"]),
            "--overview-verts", str(cfg["overview_verts"]),
            "--plate-rows", str(cfg["plate_rows"]),
            "--dist-downsample", str(cfg["dist_downsample"]),
        ])

    if not args.skip_textures:
        run("textures", ["tools/assets/gen_pbr_4k.py",
                         "--res", str(cfg["tex_res"]), "--jobs", str(cfg["tex_jobs"]),
                         "--biomes", "all", "--out", str(GENERATED / "Textures")])

    if not args.skip_news:
        if cfg["live_news"]:
            run("news ingest (live)", ["tools/news/ingest.py",
                                       "--limit-per-feed", str(cfg["news_limit"]),
                                       "--out", str(OUT / "raw_articles.jsonl")])
        else:
            run("news ingest (fixture)", ["tools/news/ingest.py", "--offline",
                                          "--out", str(OUT / "raw_articles.jsonl")])
        if cfg["historical"]:
            run("news historical (gdelt)", ["tools/news/historical_gdelt.py",
                                            "--out", str(OUT / "historical_articles.jsonl")])
        run("events", ["tools/news/emit_events.py",
                       "--hierarchy", str(STREAMING / "hierarchy.json"),
                       "--out", str(STREAMING / "problem_events.jsonl")])

    run("seed corpus", ["tools/news/seed_corpus.py",
                        "--hierarchy", str(STREAMING / "hierarchy.json"),
                        "--out", str(STREAMING / "problem_events_seed.jsonl")])
    run("fix chains", ["tools/civic/fixchain_compiler.py",
                       "--out", str(STREAMING / "fixchains.json")])

    if not (STREAMING / "law_registry.json").exists():
        raise SystemExit("law_registry.json missing from StreamingAssets")

    report = {
        "profile": args.profile,
        "geodataOffline": geodata_offline,
        "newsOffline": news_offline,
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "config": cfg,
        "sizes": {
            "generated": dir_bytes(GENERATED),
            "streamingAssets": dir_bytes(STREAMING),
        },
        "durationSec": round(time.time() - t_start, 1),
    }
    report["sizes"]["totalMB"] = round(
        (report["sizes"]["generated"]["bytes"] + report["sizes"]["streamingAssets"]["bytes"]) / 1e6, 1)
    (OUT / "asset_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")

    print(f"\n=== pipeline complete ({report['durationSec']}s) ===")
    print(f"  generated assets : {report['sizes']['generated']['bytes']/1e6:8.1f} MB "
          f"({report['sizes']['generated']['files']} files)")
    print(f"  streaming assets : {report['sizes']['streamingAssets']['bytes']/1e6:8.1f} MB "
          f"({report['sizes']['streamingAssets']['files']} files)")
    print(f"  report           : {OUT / 'asset_report.json'}")
    if args.profile == "dev":
        print("  NOTE: dev profile is for iteration, not shipping. Run --profile full for 4K.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
