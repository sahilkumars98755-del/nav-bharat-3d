"""Download a real elevation model for India from public Terrarium tiles.

Source: AWS Open Data terrain tiles (SRTM-derived, public, no key). Tiles are 256x256 PNGs in
"terrarium" encoding: elevation_metres = (R * 256 + G + B / 256) - 32768.

Output is a plain .npy heightfield plus a small JSON describing its geographic bounds, so the mesh
builder can sample it without any GIS dependency.

    python3 tools/geodata/fetch_dem.py --zoom 8 --out tools/.cache/geodata
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TILE_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
UA = "NavBharat3D-build/1.0 (+terrain)"
INDIA_BBOX = {"minLat": 6.5, "minLon": 68.0, "maxLat": 37.2, "maxLon": 97.5}


def lon_to_tile_x(lon: float, z: int) -> float:
    return (lon + 180.0) / 360.0 * (2 ** z)


def lat_to_tile_y(lat: float, z: int) -> float:
    lat_rad = math.radians(lat)
    return (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * (2 ** z)


def tile_x_to_lon(x: float, z: int) -> float:
    return x / (2 ** z) * 360.0 - 180.0


def tile_y_to_lat(y: float, z: int) -> float:
    n = math.pi - 2.0 * math.pi * y / (2 ** z)
    return math.degrees(math.atan(math.sinh(n)))


def fetch_tile(args) -> tuple[int, int, np.ndarray | None]:
    z, x, y, cache = args
    path = cache / f"terrarium_{z}_{x}_{y}.png"
    if not path.exists():
        url = TILE_URL.format(z=z, x=x, y=y)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as resp:
                path.write_bytes(resp.read())
            time.sleep(0.05)
        except Exception:                              # noqa: BLE001 - a missing tile is just nodata
            return x, y, None
    try:
        img = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
    except Exception:                                  # noqa: BLE001
        return x, y, None
    elevation = (img[..., 0] * 256.0 + img[..., 1] + img[..., 2] / 256.0) - 32768.0
    return x, y, elevation


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zoom", type=int, default=8, help="8 gives ~5 km per tile column over India")
    ap.add_argument("--out", default=str(HERE.parent / ".cache" / "geodata"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--bbox", default=json.dumps(INDIA_BBOX))
    args = ap.parse_args(argv)

    bbox = json.loads(args.bbox)
    out = Path(args.out)
    cache = out / "terrarium"
    cache.mkdir(parents=True, exist_ok=True)

    z = args.zoom
    x0 = int(lon_to_tile_x(bbox["minLon"], z))
    x1 = int(lon_to_tile_x(bbox["maxLon"], z))
    y0 = int(lat_to_tile_y(bbox["maxLat"], z))
    y1 = int(lat_to_tile_y(bbox["minLat"], z))
    cols, rows = x1 - x0 + 1, y1 - y0 + 1
    print(f"[dem] zoom {z}: tiles x{x0}..{x1} y{y0}..{y1} = {cols*rows} tiles "
          f"({cols*256}x{rows*256} px)")

    jobs = [(z, x, y, cache) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    mosaic = np.full((rows * 256, cols * 256), np.nan, dtype=np.float32)
    missing = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i, (x, y, elevation) in enumerate(pool.map(fetch_tile, jobs), 1):
            if elevation is None:
                missing += 1
                continue
            mosaic[(y - y0) * 256:(y - y0 + 1) * 256,
                   (x - x0) * 256:(x - x0 + 1) * 256] = elevation
            if i % 50 == 0:
                print(f"  ... {i}/{len(jobs)} tiles")

    if missing:
        print(f"[dem] {missing} tiles unavailable (nodata)", file=sys.stderr)
    if np.isnan(mosaic).all():
        print("[dem] no tiles decoded; aborting", file=sys.stderr)
        return 2

    filled = np.nan_to_num(mosaic, nan=0.0)
    npy = out / "dem_india.npy"
    np.save(npy, filled.astype(np.float32))

    meta = {
        "source": "AWS Open Data elevation-tiles-prod (terrarium, SRTM-derived)",
        "zoom": z,
        "tileRange": {"x0": x0, "x1": x1, "y0": y0, "y1": y1},
        "width": int(filled.shape[1]), "height": int(filled.shape[0]),
        "bounds": {
            "west": tile_x_to_lon(x0, z), "east": tile_x_to_lon(x1 + 1, z),
            "north": tile_y_to_lat(y0, z), "south": tile_y_to_lat(y1 + 1, z),
        },
        "minElevationM": float(filled.min()), "maxElevationM": float(filled.max()),
        "missingTiles": missing,
    }
    (out / "dem_india.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"[dem] {filled.shape[1]}x{filled.shape[0]} px, "
          f"elevation {meta['minElevationM']:.0f}..{meta['maxElevationM']:.0f} m -> {npy}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
