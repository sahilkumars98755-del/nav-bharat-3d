"""Raised-relief mesh generator: GeoJSON -> .obj + picking maps + manifest.

Approach (no triangulation library, no GDAL):
  1. project rings to local metres
  2. rasterise per-administrative-unit ids into an int32 raster
  3. inside-distance transform (chamfer, pure NumPy) -> bevel height
  4. sample a regular grid -> vertices, faces, normals, uvs -> Wavefront OBJ
District level uses a scanline plate mesh instead (flat, cheap, ideal for tap-picking).

    python3 tools/geodata/build_relief_mesh.py --cache tools/.cache/geodata \
        --hierarchy ../unity/Assets/StreamingAssets/hierarchy.json \
        --out ../unity/Assets/Generated --res 2048 --levels state,district
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from geo_common import (LocalProjection, iter_polygons, load_geojson, pick,  # noqa: E402
                        seed_of, slug, write_json)

PROJ = LocalProjection()


# --------------------------------------------------------------------- real elevation (DEM)

def _lon_to_tile_x(lon, z):
    return (lon + 180.0) / 360.0 * (2 ** z)


def _lat_to_tile_y(lat, z):
    return (1.0 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2.0 * (2 ** z)


def load_dem(cache_dir: Path):
    """Load the Terrarium-derived heightfield, if one has been fetched."""
    npy = cache_dir / "dem_india.npy"
    meta_path = cache_dir / "dem_india.json"
    if not npy.exists() or not meta_path.exists():
        return None, None
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    return np.load(npy), meta


def sample_dem(dem, meta, bbox, shape, clip_min=0.0):
    """Bilinear sample of the DEM onto the relief raster grid, in metres.

    The raster is north-up in local metric space, so each pixel is converted back to lat/lon and then
    into the DEM's Web-Mercator pixel space.
    """
    h, w = shape
    x0, y0, x1, y1 = bbox
    mpp = max(x1 - x0, y1 - y0, 1.0) / (max(w, h) - 1)
    xs = x0 + np.arange(w, dtype=np.float32) * mpp
    ys = y1 - np.arange(h, dtype=np.float32) * mpp

    lats = (ys / 110574.0) + PROJ.lat0
    lons = (xs / (111320.0 * np.cos(np.radians(PROJ.lat0)))) + PROJ.lon0

    z = meta["zoom"]
    tr = meta["tileRange"]
    tx = (_lon_to_tile_x(lons, z) * 256.0) - tr["x0"] * 256.0
    ty = (_lat_to_tile_y(lats, z) * 256.0) - tr["y0"] * 256.0

    dh, dw = dem.shape
    gx = np.clip(tx, 0, dw - 1.001)
    gy = np.clip(ty, 0, dh - 1.001)
    ix = gx.astype(np.int32)
    iy = gy.astype(np.int32)
    fx = (gx - ix)[None, :]
    fy = (gy - iy)[:, None]

    a = dem[iy][:, ix]
    b = dem[iy][:, ix + 1]
    c = dem[iy + 1][:, ix]
    d = dem[iy + 1][:, ix + 1]
    out = (a * (1 - fx) * (1 - fy) + b * fx * (1 - fy)
           + c * (1 - fx) * fy + d * fx * fy)
    return np.maximum(out, clip_min).astype(np.float32)


# --------------------------------------------------------------------- geometry prep

def projected_polygons(features, cfg, group_key: str) -> "dict[str, list]":
    """Group features by name, return {name: [ [ring_xy, hole_xy, ...], ... ]} in metres."""
    out: dict[str, list] = {}
    for feat in features:
        props = feat.get("properties") or {}
        name = pick(props, cfg.get("nameKeys", []))
        if name is None:
            continue
        key = str(name).strip()
        if group_key and group_key not in ("", None):
            parent = pick(props, cfg.get("parentNameKeys", []))
            if parent:
                key = f"{parent}||{name}"
        try:
            polys = list(iter_polygons(feat["geometry"]))
        except Exception:  # noqa: BLE001 - skip unparseable geometry rather than fail the build
            continue
        bucket = out.setdefault(key, [])
        for poly in polys:
            bucket.append([[PROJ.to_local(lat, lon) for (lon, lat) in ring] for ring in poly])
    return out


def bounds_of(polys: list) -> tuple[float, float, float, float]:
    xs = [p[0] for poly in polys for ring in poly for p in ring]
    ys = [p[1] for poly in polys for ring in poly for p in ring]
    return min(xs), min(ys), max(xs), max(ys)


def rasterise(polys: list, bbox, res: int) -> tuple[np.ndarray, float]:
    """Return (id_raster, metres_per_pixel). Every polygon in `polys` gets id 1."""
    x0, y0, x1, y1 = bbox
    span = max(x1 - x0, y1 - y0, 1.0)
    mpp = span / (res - 1)
    w = max(2, int((x1 - x0) / mpp) + 1)
    h = max(2, int((y1 - y0) / mpp) + 1)
    img = Image.new("I", (w, h), 0)
    draw = ImageDraw.Draw(img)

    def to_px(ring):
        return [((x - x0) / mpp, (y1 - y) / mpp) for (x, y) in ring]  # flip y: north is up

    for poly in polys:
        if not poly:
            continue
        draw.polygon(to_px(poly[0]), fill=1)
        for hole in poly[1:]:
            draw.polygon(to_px(hole), fill=0)
    return np.array(img, dtype=np.int32), mpp


# --------------------------------------------------------------------- distance field

def _shift_min(d: np.ndarray, dy: int, dx: int, weight: float) -> np.ndarray:
    h, w = d.shape
    p = np.pad(d, 1, mode="edge")
    return np.minimum(d, p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] + weight)


def chamfer_inside(mask: np.ndarray, cap_px: float, downsample: int = 2) -> np.ndarray:
    """Distance (in full-res pixels) from each inside cell to the nearest outside cell, capped.

    Approximate 8-neighbour chamfer run on a downsampled mask, then upsampled: a bevel does not need
    sub-pixel accuracy and this is ~16x cheaper on a 2048^2 raster.
    """
    ds = max(1, int(downsample))
    small = mask[::ds, ::ds]
    cap_s = max(1.0, cap_px / ds)
    d = np.where(small, float(cap_s + 1), 0.0).astype(np.float32)
    diag = math.sqrt(2.0)
    for _ in range(int(cap_s) + 2):
        prev = d
        d = _shift_min(d, 0, 1, 1.0)
        d = _shift_min(d, 0, -1, 1.0)
        d = _shift_min(d, 1, 0, 1.0)
        d = _shift_min(d, -1, 0, 1.0)
        d = _shift_min(d, 1, 1, diag)
        d = _shift_min(d, 1, -1, diag)
        d = _shift_min(d, -1, 1, diag)
        d = _shift_min(d, -1, -1, diag)
        np.minimum(d, cap_s, out=d)
        if not np.any(d < prev):
            break
    full = np.asarray(Image.fromarray(d, mode="F").resize(
        (mask.shape[1], mask.shape[0]), Image.BILINEAR))
    return full * ds


def relief_field(mask: np.ndarray, mpp: float, max_height: float, slope: float,
                 dem: np.ndarray | None = None) -> np.ndarray:
    cap_px = max_height / max(slope * mpp, 1e-9)
    dist_px = chamfer_inside(mask, cap_px)
    height = np.minimum(dist_px * mpp * slope, max_height).astype(np.float32)
    height *= mask.astype(np.float32)
    if dem is not None and dem.shape == height.shape:
        height = height + dem.astype(np.float32)
    return height


# --------------------------------------------------------------------- meshing

def grid_mesh(height: np.ndarray, mask: np.ndarray, bbox, mpp: float, max_verts: int):
    """Regular-grid mesh over the height field. Returns (verts, uvs, normals, faces)."""
    h, w = height.shape
    step = max(1, int(math.ceil(math.sqrt((h * w) / max(max_verts, 4)))))
    gy, gx = np.mgrid[0:h:step, 0:w:step]
    ny, nx = gy.shape

    px = np.minimum(gx, w - 1)
    py = np.minimum(gy, h - 1)
    x0, y0, x1, y1 = bbox

    verts = np.empty((ny, nx, 3), dtype=np.float32)
    verts[..., 0] = x0 + px * mpp
    verts[..., 1] = height[py, px]
    verts[..., 2] = y1 - py * mpp          # Unity: +z is north, and our raster is north-up

    # normals from the height gradient (central differences on the full-res field)
    dhdx = np.gradient(height, axis=1) / max(mpp, 1e-9)
    dhdz = np.gradient(height, axis=0) / max(mpp, 1e-9)
    nx_ = -dhdx[py, px]
    nz_ = dhdz[py, px]
    norm = np.sqrt(nx_ * nx_ + nz_ * nz_ + 1.0)
    normals = np.stack([nx_ / norm, 1.0 / norm, nz_ / norm], axis=-1).astype(np.float32)

    uvs = np.stack([px / (w - 1), py / (h - 1)], axis=-1).astype(np.float32)

    occ = mask[py, px]
    idx = np.arange(ny * nx).reshape(ny, nx)

    a = idx[:-1, :-1].ravel()
    b = idx[:-1, 1:].ravel()
    c = idx[1:, 1:].ravel()
    d = idx[1:, :-1].ravel()
    keep = (occ[:-1, :-1] | occ[:-1, 1:] | occ[1:, 1:] | occ[1:, :-1]).ravel()

    tris = np.concatenate([
        np.stack([a[keep], c[keep], b[keep]], axis=1),
        np.stack([a[keep], d[keep], c[keep]], axis=1),
    ])
    return verts.reshape(-1, 3), uvs.reshape(-1, 2), normals.reshape(-1, 3), tris, step


def write_obj(path: Path, name: str, verts, uvs, normals, tris, extra_groups=None) -> None:
    """Wavefront OBJ. Unity imports .obj natively, so this needs no importer package."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# Nav-Bharat 3D generated relief :: {name}", f"o {name}"]
    for v in verts:
        lines.append(f"v {v[0]:.2f} {v[1]:.3f} {v[2]:.2f}")
    for t in uvs:
        lines.append(f"vt {t[0]:.5f} {t[1]:.5f}")
    for n in normals:
        lines.append(f"vn {n[0]:.4f} {n[1]:.4f} {n[2]:.4f}")
    for tri in tris:
        i0, i1, i2 = (int(i) + 1 for i in tri)
        lines.append(f"f {i0}/{i0}/{i0} {i1}/{i1}/{i1} {i2}/{i2}/{i2}")
    if extra_groups:
        for gname, gverts, gtris in extra_groups:
            lines.append(f"o {gname}")
            base = len(verts)
            for v in gverts:
                lines.append(f"v {v[0]:.2f} {v[1]:.3f} {v[2]:.2f}")
            for tri in gtris:
                i0, i1, i2 = (int(i) + base + 1 for i in tri)
                lines.append(f"f {i0} {i1} {i2}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------- district plates

def scanline_plate(rings_xy: list, rows: int = 64):
    """Flat plate mesh by trapezoid scanline fill. Handles holes via even-odd pairing."""
    xs = [p[0] for ring in rings_xy for p in ring]
    ys = [p[1] for ring in rings_xy for p in ring]
    if not xs:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.int32)
    ymin, ymax = min(ys), max(ys)
    dy = (ymax - ymin) / rows or 1.0
    edges = []
    for ring in rings_xy:
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            if y1 != y2:
                edges.append((x1, y1, x2, y2))

    def spans_at(y):
        hits = []
        for x1, y1, x2, y2 in edges:
            if (y1 <= y < y2) or (y2 <= y < y1):
                t = (y - y1) / (y2 - y1)
                hits.append(x1 + t * (x2 - x1))
        hits.sort()
        return [(hits[i], hits[i + 1]) for i in range(0, len(hits) - 1, 2)]

    verts, tris = [], []
    prev = spans_at(ymin + dy * 0.5)
    for r in range(1, rows):
        y0 = ymin + dy * (r - 0.5)
        y1 = ymin + dy * (r + 0.5)
        cur = spans_at(y1) if r < rows - 1 else []
        for i, (a0, b0) in enumerate(prev):
            if i >= len(cur):
                break
            a1, b1 = cur[i]
            base = len(verts)
            verts += [(a0, 0.0, y0), (b0, 0.0, y0), (b1, 0.0, y1), (a1, 0.0, y1)]
            tris += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
        prev = cur
    if not verts:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.int32)
    return np.array(verts, np.float32), np.array(tris, np.int32)


# --------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default=str(HERE.parent / ".cache" / "geodata"))
    ap.add_argument("--hierarchy", default=str(HERE.parent.parent / "unity" / "Assets" /
                                              "StreamingAssets" / "hierarchy.json"))
    ap.add_argument("--out", default=str(HERE.parent.parent / "unity" / "Assets" / "Generated"))
    ap.add_argument("--res", type=int, default=2048, help="overview raster resolution (px)")
    ap.add_argument("--levels", default="state,district")
    ap.add_argument("--relief-slope", type=float, default=0.35,
                    help="metres of height per metre of inland distance")
    ap.add_argument("--relief-max", type=float, default=42000.0, help="bevel ceiling, metres")
    ap.add_argument("--overview-verts", type=int, default=60000)
    ap.add_argument("--state-verts", type=int, default=140000)
    ap.add_argument("--state-verts-lod1", type=int, default=35000)
    ap.add_argument("--plate-rows", type=int, default=64)
    ap.add_argument("--dist-downsample", type=int, default=2)
    ap.add_argument("--dem-scale", type=float, default=5.0,
                    help="vertical exaggeration applied to real elevation (raised-relief style)")
    ap.add_argument("--dem-max", type=float, default=90000.0,
                    help="ceiling for DEM-derived height in metres, before exaggeration")
    ap.add_argument("--no-dem", action="store_true", help="ignore any fetched DEM")
    args = ap.parse_args(argv)

    t0 = time.time()
    cache = Path(args.cache)
    out = Path(args.out)
    mesh_dir = out / "Meshes"
    cfg_all = json.loads((HERE.parent / "config" / "geodata_sources.json").read_text("utf-8"))
    hierarchy = json.loads(Path(args.hierarchy).read_text("utf-8"))

    dem, dem_meta = (None, None) if args.no_dem else load_dem(cache)
    if dem is not None:
        print(f"[relief] DEM {dem.shape[1]}x{dem.shape[0]} px, exaggeration x{args.dem_scale}")
    else:
        print("[relief] no DEM present; relief is bevel-only (run fetch_dem.py for real elevation)")

    state_features = load_geojson(cache / "state.geojson")["features"]
    states = projected_polygons(state_features, cfg_all["state"], "")
    if not states:
        print("[relief] no state geometry", file=sys.stderr)
        return 2

    meshes: list[dict] = []
    all_polys = [poly for polys in states.values() for poly in polys]
    gbox = bounds_of(all_polys)
    print(f"[relief] {len(states)} states, bbox {gbox[0]/1000:.0f}..{gbox[2]/1000:.0f} km E")

    # ---- overview: one mesh for the whole country + a 16-bit state id map for picking
    raster, mpp = rasterise(all_polys, gbox, args.res)
    mask = raster > 0
    height = relief_field(mask, mpp, args.relief_max, args.relief_slope, None)
    if dem is not None:
        elevation = sample_dem(dem, dem_meta, gbox, mask.shape)
        height = height + mask.astype(np.float32) * np.minimum(
            elevation, args.dem_max) * args.dem_scale
    v, uv, n, tris, step = grid_mesh(height, mask, gbox, mpp, args.overview_verts)
    p = mesh_dir / "india_overview_lod3.obj"
    write_obj(p, "india_overview_lod3", v, uv, n, tris)
    meshes.append({"path": str(p.relative_to(out.parent.parent)), "nodeId": "in", "level": "country",
                   "lod": 3, "vertices": int(len(v)), "triangles": int(len(tris)),
                   "gridStep": step, "metresPerPixel": round(mpp, 2)})
    print(f"[relief] overview: {len(v):,} verts {len(tris):,} tris (step {step}px, {mpp:.0f} m/px)")

    id_map = np.zeros(raster.shape, dtype=np.uint16)
    palette = {}
    for i, (name, polys) in enumerate(sorted(states.items()), start=1):
        sub, _ = rasterise(polys, gbox, args.res)
        id_map[sub > 0] = i
        palette[str(i)] = {"name": name.split("||")[-1],
                           "nodeId": "state." + slug(name.split("||")[-1])}
    Image.fromarray(id_map).save(out / "state_id_map.png")   # uint16 -> 16-bit grayscale PNG
    write_json(out / "state_palette.json", {"projection": PROJ.as_dict(), "palette": palette})
    print(f"[relief] id map {id_map.shape[1]}x{id_map.shape[0]} -> {out/'state_id_map.png'}")

    # ---- per state relief (LOD0 + LOD1)
    for name, polys in sorted(states.items()):
        sname = name.split("||")[-1]
        sid = "state." + slug(sname)
        sbox = bounds_of(polys)
        span = max(sbox[2] - sbox[0], sbox[3] - sbox[1])
        sres = int(np.clip(span / 600.0, 128, 2048))   # ~600 m/px, capped
        sraster, smpp = rasterise(polys, sbox, sres)
        smask = sraster > 0
        sheight = relief_field(smask, smpp, args.relief_max, args.relief_slope, None)
        if dem is not None:
            selev = sample_dem(dem, dem_meta, sbox, smask.shape)
            sheight = sheight + smask.astype(np.float32) * np.minimum(
                selev, args.dem_max) * args.dem_scale
        for lod, budget in ((0, args.state_verts), (1, args.state_verts_lod1)):
            v2, uv2, n2, t2, st2 = grid_mesh(sheight, smask, sbox, smpp, budget)
            path = mesh_dir / f"{sid.replace('.', '_')}_lod{lod}.obj"
            write_obj(path, f"{sid}_lod{lod}", v2, uv2, n2, t2)
            meshes.append({"path": str(path.relative_to(out.parent.parent)), "nodeId": sid,
                           "level": "state", "lod": lod, "vertices": int(len(v2)),
                           "triangles": int(len(t2)), "gridStep": st2,
                           "metresPerPixel": round(smpp, 2),
                           "bounds": {"x": round(sbox[0], 1), "y": round(sbox[1], 1),
                                      "w": round(sbox[2] - sbox[0], 1),
                                      "h": round(sbox[3] - sbox[1], 1)}})
        print(f"[relief] {sid:34s} {sres:4d}px {smpp:7.0f} m/px")

    # ---- district plates (flat, for tap-picking)
    plate_count = 0
    if "district" in args.levels:
        districts = projected_polygons(load_geojson(cache / "district.geojson")["features"],
                                       cfg_all["district"], "parent")
        by_state: dict[str, list] = {}
        for key, polys in districts.items():
            parent, _, dname = key.partition("||")
            by_state.setdefault("state." + slug(parent), []).append((dname, polys))

        for sid, items in sorted(by_state.items()):
            groups = []
            for dname, polys in items:
                rings = [ring for poly in polys for ring in poly]
                pv, pt = scanline_plate(rings, args.plate_rows)
                if len(pv):
                    groups.append((f"district_{slug(dname)}", pv, pt))
                    plate_count += 1
            if not groups:
                continue
            path = mesh_dir / f"{sid.replace('.', '_')}_districts.obj"
            write_obj(path, f"{sid}_districts", np.zeros((0, 3), np.float32),
                      np.zeros((0, 2), np.float32), np.zeros((0, 3), np.float32),
                      np.zeros((0, 3), np.int32), extra_groups=groups)
            meshes.append({"path": str(path.relative_to(out.parent.parent)), "nodeId": sid,
                           "level": "district-plates", "lod": 0,
                           "subObjects": len(groups),
                           "triangles": int(sum(len(g[2]) for g in groups))})
        print(f"[relief] {plate_count} district plates across {len(by_state)} states")

    write_json(out / "mesh_manifest.json", {
        "schemaVersion": 1,
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "projection": PROJ.as_dict(),
        "overview": {"nodeId": "in", "idMap": "Assets/Generated/state_id_map.png",
                     "palette": "Assets/Generated/state_palette.json"},
        "meshes": meshes,
    })
    total_v = sum(m.get("vertices", 0) for m in meshes)
    print(f"[relief] done: {len(meshes)} meshes, {total_v:,} verts, "
          f"{time.time()-t0:.1f}s -> {out/'mesh_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
