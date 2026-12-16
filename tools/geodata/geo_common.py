"""Shared geography helpers: projection, GeoJSON plumbing, deterministic ids.

Coordinate spaces
-----------------
WGS84 (lat, lon) doubles are the canonical truth and are carried in every output record.
"Local metric" (x=east metres, y=north metres) is an equirectangular projection anchored at
INDIA_LAT0/LON0. Across India's extent the linear error is well under 0.5% -- invisible on a
relief map and irrelevant for a 1 km street tile.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator

INDIA_LAT0 = 22.0
INDIA_LON0 = 79.0
M_PER_DEG_LAT = 110574.0


def m_per_deg_lon(lat_deg: float) -> float:
    return 111320.0 * math.cos(math.radians(lat_deg))


@dataclass(frozen=True)
class LocalProjection:
    lat0: float = INDIA_LAT0
    lon0: float = INDIA_LON0

    def to_local(self, lat: float, lon: float) -> tuple[float, float]:
        """WGS84 -> (east_m, north_m)."""
        return ((lon - self.lon0) * m_per_deg_lon(self.lat0),
                (lat - self.lat0) * M_PER_DEG_LAT)

    def to_latlon(self, x: float, y: float) -> tuple[float, float]:
        """(east_m, north_m) -> WGS84."""
        return (self.lat0 + y / M_PER_DEG_LAT,
                self.lon0 + x / m_per_deg_lon(self.lat0))

    def as_dict(self) -> dict[str, float]:
        return {"lat0": self.lat0, "lon0": self.lon0,
                "mPerDegLat": M_PER_DEG_LAT, "mPerDegLon": m_per_deg_lon(self.lat0)}


# --------------------------------------------------------------------------- ids

def slug(text: str) -> str:
    """'Andhra Pradesh' -> 'andhra_pradesh'. Stable across runs and machines."""
    norm = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    norm = re.sub(r"[^a-zA-Z0-9]+", "_", norm).strip("_").lower()
    return norm or "unknown"


def seed_of(node_id: str) -> int:
    """Deterministic 31-bit seed. This is what makes a settlement reproducible from its id."""
    return zlib.crc32(node_id.encode("utf-8")) & 0x7FFFFFFF


# --------------------------------------------------------------------------- geojson

def load_geojson(path: str | Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if data.get("type") == "FeatureCollection":
        return data
    if data.get("type") == "Feature":
        return {"type": "FeatureCollection", "features": [data]}
    raise ValueError(f"{path}: not a FeatureCollection (type={data.get('type')!r})")


def iter_polygons(geometry: dict[str, Any]) -> Iterator[list[list[tuple[float, float]]]]:
    """Yield polygons as [exterior_ring, hole1, hole2, ...] with (lon, lat) tuples."""
    gtype = geometry.get("type")
    if gtype == "Polygon":
        yield [[(float(c[0]), float(c[1])) for c in ring] for ring in geometry["coordinates"]]
    elif gtype == "MultiPolygon":
        for poly in geometry["coordinates"]:
            yield [[(float(c[0]), float(c[1])) for c in ring] for ring in poly]
    elif gtype in ("GeometryCollection",):
        for g in geometry.get("geometries", []):
            yield from iter_polygons(g)
    else:
        raise ValueError(f"unsupported geometry type {gtype!r}")


def pick(props: dict[str, Any], keys: Iterable[str], default: Any = None) -> Any:
    """First present, non-empty property among candidate keys (sources name things differently)."""
    for key in keys:
        val = props.get(key)
        if val is not None and str(val).strip() != "":
            return val
    return default


def ring_area_m2(ring_xy: list[tuple[float, float]]) -> float:
    """Shoelace area in square metres (absolute)."""
    total = 0.0
    n = len(ring_xy)
    for i in range(n):
        x1, y1 = ring_xy[i]
        x2, y2 = ring_xy[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return abs(total) * 0.5


def polygon_area_m2(rings_xy: list[list[tuple[float, float]]]) -> float:
    """Exterior minus holes."""
    if not rings_xy:
        return 0.0
    area = ring_area_m2(rings_xy[0])
    for hole in rings_xy[1:]:
        area -= ring_area_m2(hole)
    return max(area, 0.0)


def centroid_latlon(rings_lonlat: list[list[tuple[float, float]]]) -> tuple[float, float]:
    """Area-weighted centroid in lon/lat space. Good enough at state/district scale."""
    best_area, best = -1.0, None
    for ring in rings_lonlat:
        n = len(ring)
        if n < 3:
            continue
        a = cx = cy = 0.0
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            cross = x1 * y2 - x2 * y1
            a += cross
            cx += (x1 + x2) * cross
            cy += (y1 + y2) * cross
        a *= 0.5
        if abs(a) < 1e-12:
            continue
        if abs(a) > best_area:
            best_area, best = abs(a), (cx / (6 * a), cy / (6 * a))
    if best is None:
        pts = [p for ring in rings_lonlat for p in ring]
        if not pts:
            return (0.0, 0.0)
        return (sum(p[1] for p in pts) / len(pts), sum(p[0] for p in pts) / len(pts))
    return (best[1], best[0])


def bbox_lonlat(rings_lonlat: list[list[tuple[float, float]]]) -> dict[str, float]:
    xs = [p[0] for ring in rings_lonlat for p in ring]
    ys = [p[1] for ring in rings_lonlat for p in ring]
    if not xs:
        return {"minLat": 0.0, "minLon": 0.0, "maxLat": 0.0, "maxLon": 0.0}
    return {"minLat": min(ys), "minLon": min(xs), "maxLat": max(ys), "maxLon": max(xs)}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def write_json(path: str | Path, payload: Any, indent: int | None = 1) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=indent)
    tmp.replace(path)
    return path
