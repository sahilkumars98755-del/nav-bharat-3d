"""Fold state / district / sub-district boundaries into one four-level hierarchy tree.

    python3 tools/geodata/build_hierarchy.py --cache tools/.cache/geodata \
        --out ../unity/Assets/StreamingAssets/hierarchy.json

Source: 2019-vintage boundaries (post-Telangana, post-J&K reorganisation) carrying 28 states,
8 union territories, 820 districts and 5,966 sub-districts/tehsils.

Memory note: the raw district file is 75 MB of GeoJSON. Geometries are reduced to
area/centroid/bbox as each feature is read and then dropped, so peak memory stays near the size of
one parsed file rather than the whole tree.

Every node gets a deterministic `seed` from its id; that seed is all a settlement needs to
regenerate itself identically on any device.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from admin_names import canon, display, is_dropped  # noqa: E402
from geo_common import (LocalProjection, iter_polygons, load_geojson, pick,  # noqa: E402
                        seed_of, slug, write_json)

PROJ = LocalProjection()
LEVELS = ("state", "district", "subdistrict")


class Accumulator:
    """Running area / centroid / bbox for a multi-part administrative unit, in local metres."""

    __slots__ = ("area_m2", "cx", "cy", "min_lat", "min_lon", "max_lat", "max_lon", "parts")

    def __init__(self):
        self.area_m2 = 0.0
        self.cx = 0.0
        self.cy = 0.0
        self.min_lat = self.min_lon = math.inf
        self.max_lat = self.max_lon = -math.inf
        self.parts = 0

    def add_polygon(self, rings_lonlat: list[list[tuple[float, float]]]) -> None:
        self.parts += 1
        for idx, ring in enumerate(rings_lonlat):
            if len(ring) < 3:
                continue
            ring_xy = [PROJ.to_local(lat, lon) for (lon, lat) in ring]
            n = len(ring_xy)
            a = cx = cy = 0.0
            for i in range(n):
                x1, y1 = ring_xy[i]
                x2, y2 = ring_xy[(i + 1) % n]
                cross = x1 * y2 - x2 * y1
                a += cross
                cx += (x1 + x2) * cross
                cy += (y1 + y2) * cross
            a *= 0.5
            if abs(a) < 1e-9:
                continue
            area = abs(a)
            sign = 1.0 if idx == 0 else -1.0          # exterior adds, holes subtract
            self.area_m2 += sign * area
            if sign > 0:
                self.cx += area * (cx / (6 * a))
                self.cy += area * (cy / (6 * a))
            for (lon, lat) in ring:
                if lat < self.min_lat: self.min_lat = lat
                if lat > self.max_lat: self.max_lat = lat
                if lon < self.min_lon: self.min_lon = lon
                if lon > self.max_lon: self.max_lon = lon

    def result(self) -> dict:
        if self.area_m2 > 0:
            lat, lon = PROJ.to_latlon(self.cx / self.area_m2, self.cy / self.area_m2)
        elif self.min_lat < math.inf:
            lat, lon = (self.min_lat + self.max_lat) / 2, (self.min_lon + self.max_lon) / 2
        else:
            lat = lon = 0.0
        return {
            "lat": round(lat, 6), "lon": round(lon, 6),
            "areaKm2": round(max(self.area_m2, 0.0) / 1e6, 3),
            "bbox": {
                "minLat": round(self.min_lat, 6) if self.min_lat < math.inf else 0.0,
                "minLon": round(self.min_lon, 6) if self.min_lon < math.inf else 0.0,
                "maxLat": round(self.max_lat, 6) if self.max_lat > -math.inf else 0.0,
                "maxLon": round(self.max_lon, 6) if self.max_lon > -math.inf else 0.0,
            },
            "parts": self.parts,
        }


def collect(path: Path, level: str, cfg: dict) -> tuple[dict, dict]:
    """Return ({canonical_key: accumulator+meta}, stats). One file at a time, geometry dropped."""
    units: dict[str, dict] = {}
    stats = {"features": 0, "used": 0, "skipped": 0, "dropped": 0}
    if not path.exists():
        print(f"[hierarchy] {level}: no file at {path} (level will be empty)", file=sys.stderr)
        return units, stats

    data = load_geojson(path)
    for feat in data.get("features", []):
        stats["features"] += 1
        props = feat.get("properties") or {}
        geom = feat.get("geometry")
        if not geom:
            stats["skipped"] += 1
            continue

        name_raw = pick(props, cfg.get("nameKeys", []))
        if name_raw is None:
            stats["skipped"] += 1
            continue
        parent_raw = pick(props, cfg.get("parentNameKeys", []), default="")
        grand_raw = pick(props, cfg.get("grandParentNameKeys", []), default="")

        if is_dropped(grand_raw or parent_raw, name_raw if level == "district" else ""):
            stats["dropped"] += 1
            continue

        if level == "state":
            key = canon(name_raw)
        elif level == "district":
            if not parent_raw:
                stats["skipped"] += 1
                continue
            key = canon(parent_raw) + "|" + canon(name_raw)
        else:
            if not parent_raw or not grand_raw:
                stats["skipped"] += 1
                continue
            key = canon(grand_raw) + "|" + canon(parent_raw) + "|" + canon(name_raw)

        entry = units.get(key)
        if entry is None:
            entry = {"name": display(name_raw), "raw": str(name_raw), "acc": Accumulator(),
                     "code": str(pick(props, cfg.get("codeKeys", []), default=""))}
            units[key] = entry
        try:
            for poly in iter_polygons(geom):
                entry["acc"].add_polygon(poly)
            stats["used"] += 1
        except ValueError:
            stats["skipped"] += 1
    return units, stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default=str(HERE.parent / ".cache" / "geodata"))
    ap.add_argument("--out", default=str(HERE.parent.parent / "unity" / "Assets" /
                                        "StreamingAssets" / "hierarchy.json"))
    args = ap.parse_args(argv)

    cache = Path(args.cache)
    cfg_all = json.loads((HERE.parent / "config" / "geodata_sources.json").read_text("utf-8"))
    meta_path = cache / "manifest.json"
    manifest = json.loads(meta_path.read_text("utf-8")) if meta_path.exists() else {"levels": {}}

    def node(unit: dict, level: str, node_id: str, parent_id: str) -> dict:
        attrs = unit["acc"].result()
        return {
            "id": node_id, "name": unit["name"], "level": level, "parentId": parent_id,
            "lat": attrs["lat"], "lon": attrs["lon"], "bbox": attrs["bbox"],
            "areaKm2": attrs["areaKm2"], "seed": seed_of(node_id),
            "code": unit["code"], "partCount": attrs["parts"], "childCount": 0, "children": [],
        }

    root = {"id": "in", "name": "India", "level": "country", "parentId": "",
            "lat": 22.0, "lon": 79.0,
            "bbox": {"minLat": 6.5, "minLon": 68.0, "maxLat": 37.2, "maxLon": 97.5},
            "areaKm2": 3287263.0, "seed": seed_of("in"), "code": "IN", "partCount": 0,
            "childCount": 0, "children": []}

    # ---- states / UTs
    states, st_stats = collect(cache / "state.geojson", "state", cfg_all["state"])
    if not states:
        print("[hierarchy] no state geometry; run fetch_boundaries.py first", file=sys.stderr)
        return 2
    by_state: dict[str, dict] = {}
    for key, unit in sorted(states.items()):
        node_obj = node(unit, "state", "state." + slug(unit["name"]), "in")
        by_state[key] = node_obj
        root["children"].append(node_obj)
    print(f"[hierarchy] states: {len(by_state)} ({st_stats})")

    # ---- districts
    districts, d_stats = collect(cache / "district.geojson", "district", cfg_all["district"])
    by_district: dict[str, dict] = {}
    orphans = {"district": 0, "subdistrict": 0}
    for key, unit in sorted(districts.items()):
        state_key, _, _d = key.partition("|")
        parent = by_state.get(state_key)
        if parent is None:
            orphans["district"] += 1
            continue
        node_obj = node(unit, "district", f"district.{slug(parent['name'])}.{slug(unit['name'])}",
                        parent["id"])
        by_district[key] = node_obj
        parent["children"].append(node_obj)
    print(f"[hierarchy] districts: {sum(1 for _ in by_district)} ({d_stats}), "
          f"orphans {orphans['district']}")

    # ---- sub-districts
    #
    # The district layer and the sub-district layer are different vintages: districts carry the
    # post-2022 Andhra Pradesh set while sub-districts still name the pre-2022 districts (ANANTAPUR,
    # Y S R) and pre-2016 Telangana districts (MAHBUBNAGAR). Attaching those to the nearest surviving
    # district would invent an administrative relationship, so matching is tiered and conservative:
    #
    #   exact         canonical keys agree
    #   token-subset  one name's tokens are a subset of the other's ("KENDUJHAR" vs "KEONJHAR KENDUJHAR")
    #   fuzzy         a single unambiguous near-identical spelling (>= 0.90), never a rename
    #   unresolved    left out of the tree and reported by state
    by_state_districts: dict[str, list[tuple[str, dict]]] = {}
    for key, node_obj in by_district.items():
        state_key, _, d_canon = key.partition("|")
        by_state_districts.setdefault(state_key, []).append((d_canon, node_obj))

    match_tiers = {"exact": 0, "token-subset": 0, "fuzzy": 0, "unresolved": 0}
    unresolved_by_state: dict[str, int] = {}

    def resolve_parent(state_key: str, d_canon: str):
        node_obj = by_district.get(state_key + "|" + d_canon)
        if node_obj is not None:
            return node_obj, "exact"
        candidates = by_state_districts.get(state_key, [])
        tokens = set(d_canon.split())
        subset_hits = [(c, n) for c, n in candidates
                       if tokens and (tokens <= set(c.split()) or set(c.split()) <= tokens)]
        if len(subset_hits) == 1:
            return subset_hits[0][1], "token-subset"
        names = [c for c, _ in candidates]
        close = difflib.get_close_matches(d_canon, names, n=2, cutoff=0.90)
        if len(close) == 1:
            return by_district[state_key + "|" + close[0]], "fuzzy"
        if len(close) == 2:
            if difflib.SequenceMatcher(None, close[0], close[1]).ratio() < 0.96:
                return by_district[state_key + "|" + close[0]], "fuzzy"
        return None, "unresolved"

    subs, s_stats = collect(cache / "subdistrict.geojson", "subdistrict", cfg_all["subdistrict"])
    for key, unit in sorted(subs.items()):
        state_key, _, rest = key.partition("|")
        d_canon = rest.rpartition("|")[0]
        parent, tier = resolve_parent(state_key, d_canon)
        match_tiers[tier] += 1
        if parent is None:
            orphans["subdistrict"] += 1
            state_node = by_state.get(state_key)
            label = state_node["name"] if state_node else state_key
            unresolved_by_state[label] = unresolved_by_state.get(label, 0) + 1
            continue
        state_node = by_state.get(state_key)
        prefix = slug(state_node["name"]) if state_node else slug(state_key)
        node_obj = node(unit, "subdistrict",
                        f"subdistrict.{prefix}.{slug(parent['name'])}.{slug(unit['name'])}",
                        parent["id"])
        parent["children"].append(node_obj)
    print(f"[hierarchy] sub-districts: {len(subs)} ({s_stats}) "
          f"matched={match_tiers} orphans={orphans['subdistrict']}")

    def finalise(n: dict) -> tuple[int, int]:
        total, depth = 1, 1
        n["children"].sort(key=lambda c: c["name"])
        n["childCount"] = len(n["children"])
        for child in n["children"]:
            c_total, c_depth = finalise(child)
            total += c_total
            depth = max(depth, c_depth + 1)
        return total, depth

    total, depth = finalise(root)
    payload = {
        "schemaVersion": 2,
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "synthetic": bool(manifest.get("offline")),
        "sources": [m.get("source") for m in manifest.get("levels", {}).values()],
        "vintage": "2019 administrative boundaries (post-Telangana, post-J&K reorganisation)",
        "nodeCount": total,
        "maxDepth": depth,
        "levels": {lvl: sum(1 for _ in []) for lvl in LEVELS},
        "counts": {
            "states": len(root["children"]),
            "districts": sum(s["childCount"] for s in root["children"]),
            "subdistricts": sum(d["childCount"] for s in root["children"] for d in s["children"]),
        },
        "orphans": orphans,
        "subdistrictMatchTiers": match_tiers,
        "unresolvedSubdistrictsByState": dict(sorted(unresolved_by_state.items(),
                                                     key=lambda kv: -kv[1])),
        "root": root,
    }
    out = write_json(args.out, payload, indent=1)
    size_mb = out.stat().st_size / 1e6
    print(f"[hierarchy] {total} nodes, depth {depth}, "
          f"{payload['counts']['states']} states / {payload['counts']['districts']} districts / "
          f"{payload['counts']['subdistricts']} sub-districts -> {out} ({size_mb:.1f} MB)")
    if manifest.get("offline"):
        print("[hierarchy] NOTE synthetic fixture geometry (offline mode)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
