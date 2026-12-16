"""Procedural PBR texture stacks for Nav-Bharat 3D.

Tileable by construction: noise is synthesised in the frequency domain (white noise -> 1/f^beta ->
inverse FFT), which is periodic on the tile, so there are no seams to paint out and no licence to
worry about. Per biome we compose height, albedo, normal, roughness and AO from that base.

    python3 tools/assets/gen_pbr_4k.py --res 4096 --jobs 4            # ~1.7 GB, 30-50 min
    python3 tools/assets/gen_pbr_4k.py --res 512 --biomes urban_asphalt,rural_soil
    python3 tools/assets/gen_pbr_4k.py --res 4096 --biomes all --out ../unity/Assets/Generated/Textures

Memory: one 4096^2 float32 plane is 67 MB and a biome peaks around 5 planes + FFT workspace.
--jobs >1 multiplies that; on a 16 GB machine keep jobs <= 3 at 4K.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

# biome -> surface recipe
BIOMES: dict[str, dict] = {
    "urban_asphalt":  dict(ramp=[(0.00, (0.06, 0.06, 0.07)), (0.55, (0.13, 0.13, 0.14)),
                                 (1.00, (0.22, 0.22, 0.23))], cells=48, cell_w=0.35,
                            rough=(0.62, 0.92), normal=3.2, tint=(1.0, 1.0, 1.02)),
    "urban_concrete": dict(ramp=[(0.00, (0.30, 0.29, 0.28)), (0.60, (0.52, 0.51, 0.49)),
                                 (1.00, (0.68, 0.67, 0.64))], cells=24, cell_w=0.15,
                            rough=(0.55, 0.88), normal=2.0, tint=(1.0, 0.99, 0.97)),
    "rural_soil":     dict(ramp=[(0.00, (0.16, 0.10, 0.06)), (0.55, (0.32, 0.21, 0.13)),
                                 (1.00, (0.46, 0.33, 0.22))], cells=64, cell_w=0.30,
                            rough=(0.78, 1.00), normal=2.6, tint=(1.0, 0.96, 0.90)),
    "paddy_field":    dict(ramp=[(0.00, (0.10, 0.22, 0.08)), (0.50, (0.24, 0.42, 0.14)),
                                 (1.00, (0.45, 0.60, 0.22))], cells=16, cell_w=0.10,
                            rough=(0.45, 0.80), normal=1.6, tint=(1.0, 1.0, 0.95)),
    "dry_scrub":      dict(ramp=[(0.00, (0.26, 0.22, 0.12)), (0.55, (0.45, 0.38, 0.21)),
                                 (1.00, (0.60, 0.52, 0.32))], cells=40, cell_w=0.25,
                            rough=(0.70, 0.98), normal=2.2, tint=(1.0, 0.97, 0.88)),
    "laterite":       dict(ramp=[(0.00, (0.28, 0.10, 0.05)), (0.55, (0.48, 0.19, 0.09)),
                                 (1.00, (0.64, 0.31, 0.16))], cells=36, cell_w=0.30,
                            rough=(0.66, 0.95), normal=2.8, tint=(1.0, 0.94, 0.90)),
    "alluvium":       dict(ramp=[(0.00, (0.34, 0.28, 0.19)), (0.55, (0.52, 0.45, 0.33)),
                                 (1.00, (0.68, 0.61, 0.47))], cells=80, cell_w=0.20,
                            rough=(0.72, 0.96), normal=1.8, tint=(1.0, 0.98, 0.94)),
    "rock_basalt":    dict(ramp=[(0.00, (0.05, 0.05, 0.06)), (0.55, (0.16, 0.16, 0.18)),
                                 (1.00, (0.30, 0.30, 0.33))], cells=28, cell_w=0.40,
                            rough=(0.58, 0.90), normal=4.0, tint=(0.99, 0.99, 1.02)),
    "sand_desert":    dict(ramp=[(0.00, (0.52, 0.42, 0.26)), (0.55, (0.72, 0.62, 0.42)),
                                 (1.00, (0.86, 0.79, 0.60))], cells=20, cell_w=0.08,
                            rough=(0.80, 1.00), normal=1.4, tint=(1.0, 0.98, 0.92)),
    "forest_floor":   dict(ramp=[(0.00, (0.07, 0.11, 0.05)), (0.50, (0.16, 0.24, 0.10)),
                                 (1.00, (0.30, 0.38, 0.16))], cells=56, cell_w=0.35,
                            rough=(0.70, 0.96), normal=3.0, tint=(1.0, 1.0, 0.96)),
    "water_surface":  dict(ramp=[(0.00, (0.03, 0.09, 0.11)), (0.55, (0.06, 0.17, 0.20)),
                                 (1.00, (0.14, 0.30, 0.32))], cells=8, cell_w=0.05,
                            rough=(0.04, 0.30), normal=1.2, tint=(0.98, 1.0, 1.0)),
    "roof_tile":      dict(ramp=[(0.00, (0.22, 0.09, 0.06)), (0.55, (0.42, 0.18, 0.11)),
                                 (1.00, (0.58, 0.32, 0.20))], cells=96, cell_w=0.45,
                            rough=(0.50, 0.86), normal=2.4, tint=(1.0, 0.96, 0.92)),
    "brick_wall":     dict(ramp=[(0.00, (0.26, 0.12, 0.08)), (0.55, (0.45, 0.21, 0.14)),
                                 (1.00, (0.62, 0.34, 0.24))], cells=120, cell_w=0.55,
                            rough=(0.62, 0.92), normal=3.4, tint=(1.0, 0.95, 0.90)),
    "plaster_wall":   dict(ramp=[(0.00, (0.42, 0.38, 0.31)), (0.55, (0.63, 0.58, 0.48)),
                                 (1.00, (0.78, 0.74, 0.64))], cells=18, cell_w=0.12,
                            rough=(0.60, 0.90), normal=1.5, tint=(1.0, 0.98, 0.93)),
    "thatch_roof":    dict(ramp=[(0.00, (0.24, 0.18, 0.08)), (0.55, (0.45, 0.35, 0.15)),
                                 (1.00, (0.64, 0.53, 0.26))], cells=44, cell_w=0.40,
                            rough=(0.78, 1.00), normal=3.8, tint=(1.0, 0.96, 0.86)),
    "metal_sheet":    dict(ramp=[(0.00, (0.18, 0.19, 0.20)), (0.55, (0.34, 0.36, 0.38)),
                                 (1.00, (0.52, 0.55, 0.58))], cells=12, cell_w=0.06,
                            rough=(0.32, 0.72), normal=2.2, tint=(0.99, 1.0, 1.03)),
    "wet_mud":        dict(ramp=[(0.00, (0.10, 0.08, 0.05)), (0.55, (0.22, 0.17, 0.11)),
                                 (1.00, (0.34, 0.28, 0.19))], cells=52, cell_w=0.30,
                            rough=(0.28, 0.62), normal=2.8, tint=(1.0, 0.97, 0.92)),
    "gravel_road":    dict(ramp=[(0.00, (0.24, 0.23, 0.20)), (0.55, (0.42, 0.40, 0.35)),
                                 (1.00, (0.58, 0.56, 0.50))], cells=150, cell_w=0.62,
                            rough=(0.74, 0.98), normal=3.6, tint=(1.0, 0.99, 0.96)),
    "stone_paving":   dict(ramp=[(0.00, (0.30, 0.29, 0.27)), (0.55, (0.50, 0.48, 0.44)),
                                 (1.00, (0.66, 0.64, 0.58))], cells=90, cell_w=0.50,
                            rough=(0.60, 0.90), normal=3.0, tint=(1.0, 0.98, 0.94)),
    "canal_water":    dict(ramp=[(0.00, (0.04, 0.10, 0.07)), (0.55, (0.07, 0.18, 0.13)),
                                 (1.00, (0.13, 0.29, 0.21))], cells=10, cell_w=0.06,
                            rough=(0.08, 0.34), normal=1.3, tint=(0.97, 1.0, 0.98)),
    "rail_ballast":   dict(ramp=[(0.00, (0.20, 0.19, 0.18)), (0.55, (0.36, 0.34, 0.31)),
                                 (1.00, (0.52, 0.50, 0.45))], cells=170, cell_w=0.68,
                            rough=(0.80, 1.00), normal=4.2, tint=(1.0, 0.99, 0.96)),
}
MAPS = ("albedo", "normal", "rough", "ao", "height")


# --------------------------------------------------------------------------- noise

def tileable_fbm(res: int, beta: float, seed: int, highcut: float | None = None) -> np.ndarray:
    """1/f^beta noise on a periodic tile, normalised to 0..1. float32."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((res, res), dtype=np.float32)
    spec = np.fft.rfft2(white)
    fy = np.fft.fftfreq(res, d=1.0).astype(np.float32)[:, None]
    fx = np.fft.rfftfreq(res, d=1.0).astype(np.float32)[None, :]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    gain = f ** (-beta)
    if highcut:
        gain *= np.exp(-(f / highcut) ** 2)
    spec *= gain
    out = np.fft.irfft2(spec, s=(res, res)).astype(np.float32)
    out -= out.min()
    span = float(out.max()) or 1.0
    return out / span


def periodic_worley(res: int, cells: int, seed: int) -> np.ndarray:
    """F2-F1 cell noise (aggregate/gravel look), computed coarse then upsampled."""
    coarse = max(32, min(res, cells * 8))
    rng = np.random.default_rng(seed + 7)
    pts = rng.random((cells, cells, 2), dtype=np.float32)
    ys = (np.arange(coarse, dtype=np.float32) / coarse * cells)
    xs = ys.copy()
    yy, xx = np.meshgrid(ys, xs, indexing="ij")
    cy, cx = np.floor(yy).astype(np.int32) % cells, np.floor(xx).astype(np.int32) % cells
    d1 = np.full((coarse, coarse), 1e9, np.float32)
    d2 = np.full((coarse, coarse), 1e9, np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ny = (cy + oy) % cells
            nx = (cx + ox) % cells
            px = pts[ny, nx, 0] + (cx + ox)
            py = pts[ny, nx, 1] + (cy + oy)
            d = np.sqrt((px - xx) ** 2 + (py - yy) ** 2)
            closer = d < d1
            d2 = np.where(closer, d1, np.minimum(d2, d))
            d1 = np.where(closer, d, d1)
    edge = np.clip(d2 - d1, 0.0, 1.0)
    img = Image.fromarray((edge * 255).astype(np.uint8), mode="L").resize((res, res), Image.BICUBIC)
    return np.asarray(img, dtype=np.float32) / 255.0


def blur(a: np.ndarray, radius: float) -> np.ndarray:
    img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), mode="L")
    img = img.filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(img, dtype=np.float32) / 255.0


def ramp(t: np.ndarray, stops: list[tuple[float, tuple[float, float, float]]]) -> np.ndarray:
    """Piecewise-linear colour ramp. Returns (h, w, 3) float32 in 0..1."""
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    flat = np.clip(t, 0, 1).ravel()
    out = np.empty((flat.size, 3), np.float32)
    for c in range(3):
        out[:, c] = np.interp(flat, pos, cols[:, c])
    return out.reshape(t.shape + (3,))


# --------------------------------------------------------------------------- maps

def compose(biome: dict, res: int, seed: int) -> dict[str, np.ndarray]:
    base = tileable_fbm(res, 2.0, seed)
    detail = tileable_fbm(res, 1.15, seed + 101)
    macro = tileable_fbm(res, 3.0, seed + 202)
    cells = periodic_worley(res, biome["cells"], seed)

    height = (0.55 * base + 0.25 * detail + biome["cell_w"] * cells + 0.20 * macro)
    del base, detail, cells                       # 4096^2 float32 is 67 MB each; free early
    height -= height.min()
    height /= (height.max() or 1.0)

    # albedo: ramp on height, broken up by macro variation and aggregate specks
    t = np.clip(0.72 * height + 0.28 * macro, 0, 1)
    albedo = ramp(t, biome["ramp"])
    del t
    tint = np.array(biome["tint"], np.float32)
    albedo *= tint
    albedo *= (0.92 + 0.16 * macro)[..., None]
    albedo = np.clip(albedo, 0, 1)

    # normal from wrapped Sobel gradient of height
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    s = biome["normal"] * res / 512.0
    nx_, ny_, nz_ = -dx * s, -dy * s, np.ones_like(height)
    ln = np.sqrt(nx_ * nx_ + ny_ * ny_ + nz_ * nz_)
    normal = np.stack([nx_ / ln, ny_ / ln, nz_ / ln], -1) * 0.5 + 0.5

    lo, hi = biome["rough"]
    rough = np.clip(lo + (hi - lo) * (0.65 * height + 0.35 * macro), 0, 1)
    if biome is BIOMES["water_surface"]:
        rough = np.clip(rough * (0.4 + 0.9 * blur(macro, res / 128)), 0, 1)

    # AO: cavity darkening where the surface sits below its blurred self
    low = blur(height, max(1.0, res / 256))
    ao = np.clip(1.0 - np.clip(low - height, 0, 1) * 2.4, 0.35, 1.0)

    return {"albedo": albedo, "normal": normal, "rough": rough, "ao": ao, "height": height}


def save_stack(out_dir: Path, name: str, maps: dict[str, np.ndarray], res: int) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for key in MAPS:
        arr = maps[key]
        if key == "albedo" or key == "normal":
            img = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), mode="RGB")
        elif key == "height":
            img = Image.fromarray((np.clip(arr, 0, 1) * 65535).astype(np.uint16))
        else:
            img = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), mode="L")
        path = out_dir / f"{name}_{key}.png"
        img.save(path, optimize=False, compress_level=1)  # speed over size: content is noisy anyway
        written.append({"path": path.name, "map": key, "bytes": path.stat().st_size,
                        "resolution": res})
    return written


def build_one(args_tuple) -> tuple[str, list[dict], float]:
    name, res, seed, out_dir, label = args_tuple
    t0 = time.time()
    maps = compose(BIOMES[name], res, seed)
    written = save_stack(Path(out_dir), label, maps, res)
    del maps
    return label, written, time.time() - t0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--res", type=int, default=4096)
    ap.add_argument("--biomes", default="all", help="'all' or comma list")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--seed", type=int, default=1337)
    ap.add_argument("--variants", type=int, default=1,
                    help="distinct texture sets per biome (different seed, same recipe)")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] /
                                        "unity" / "Assets" / "Generated" / "Textures"))
    args = ap.parse_args(argv)

    names = list(BIOMES) if args.biomes == "all" else [b.strip() for b in args.biomes.split(",")]
    unknown = [n for n in names if n not in BIOMES]
    if unknown:
        print(f"unknown biome(s): {unknown}\navailable: {list(BIOMES)}")
        return 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = []
    for i, n in enumerate(names):
        for v in range(max(1, args.variants)):
            label = n if args.variants == 1 else f"{n}_v{v:02d}"
            jobs.append((n, args.res, args.seed + i * 1013 + v * 7919, str(out_dir), label))

    est = args.res * args.res * 5 * 3 / 1e6
    print(f"[pbr] {len(names)} biomes @ {args.res}px x {len(MAPS)} maps, ~{est:.0f} MB raw, "
          f"jobs={args.jobs}")
    t0 = time.time()
    results = []
    if args.jobs > 1 and len(jobs) > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(args.jobs) as pool:
            for name, written, secs in pool.imap_unordered(build_one, jobs):
                print(f"[pbr] {name:16s} {secs:6.1f}s")
                results.append((name, written))
    else:
        for job in jobs:
            name, written, secs = build_one(job)
            print(f"[pbr] {name:16s} {secs:6.1f}s")
            results.append((name, written))

    manifest = {
        "schemaVersion": 1,
        "resolution": args.res,
        "seed": args.seed,
        "variantsPerBiome": max(1, args.variants),
        "biomeRecipes": sorted(BIOMES),
        "unityImportHints": {
            "albedo": "sRGB on, no mip bias", "normal": "sRGB off, normal map, unpackNormal",
            "rough": "sRGB off, linear (smoothness = 1 - rough)",
            "ao": "sRGB off, linear", "height": "16-bit, linear, used for parallax/displacement",
        },
        "biomes": [{"name": n, "maps": w} for n, w in sorted(results)],
    }
    (out_dir / "textures_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    total = sum(m["bytes"] for _, w in results for m in w)
    print(f"[pbr] done: {len(results)} biomes, {total/1e6:.1f} MB, {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
