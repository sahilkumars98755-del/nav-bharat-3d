# Data contracts

All files land in `unity/Assets/StreamingAssets/` (content) and `unity/Assets/Generated/`
(meshes, textures). Producers are Python; the single consumer is Unity. Field names are lowercase
because Unity's `JsonUtility` matches field names verbatim.

## hierarchy.json

```jsonc
{
  "schemaVersion": 1,
  "generatedAt": "2026-12-16T00:00:00Z",
  "sources": ["datameet/maps States/Admin2.geojson", "..."],
  "root": {
    "id": "in", "name": "India", "level": "country", "parentId": "",
    "lat": 22.0, "lon": 79.0,
    "bbox": { "minLat": 6.5, "minLon": 68.0, "maxLat": 37.1, "maxLon": 97.4 },
    "areaKm2": 3287263.0, "seed": 918273,
    "children": [ { "id": "state.kerala", "level": "state", "...": "...", "children": [] } ]
  }
}
```

`seed` = `crc32(id) & 0x7fffffff`. Empty `children` array (not null) so `JsonUtility` round-trips.

## problem_events.jsonl

One JSON object per line, append-only, sorted by `(stateId, districtId, eventId)`.

```jsonc
{
  "eventId": "evt_5b2c1f",          // stable: hash(sourceId + publishedDate)
  "problemType": "FLOODING",        // enum, see tools/news/classify.py TAXONOMY
  "stateId": "state.kerala",
  "districtId": "district.ernakulam",
  "lat": 9.98, "lon": 76.28,        // jittered inside district bbox, deterministic
  "severity": 0.72,                 // 0..1
  "confidence": 0.81,               // 0..1, classifier self-report
  "observedAt": "2026-07-14T09:00:00Z",
  "source": { "name": "NDTV", "url": "https://...", "title": "..." },
  "historical": false,
  "evidence": ["waterlogging", "ward 12"],
  "seed": 401223
}
```

## fixchains.json

```jsonc
{
  "schemaVersion": 1,
  "chains": [{
    "id": "chain.flooding.v1",
    "title": "Monsoon street flooding",
    "trigger": { "kind": "problem", "problemType": "FLOODING" },
    "estimatedSec": 18.5,
    "steps": [{
      "id": "s1", "phase": "DETECT", "actor": "SENSOR",
      "label": "Water-level sensor on the drain headwall trips at 240 mm",
      "durationSec": 2.0, "anim": "sensor.ping",
      "evidence": "water_level_mm", "emits": "detect"
    }],
    "resolution": {
      "requires": ["s1", "s7"],
      "metric": "water_level_mm", "before": 240, "after": 20
    }
  }]
}
```

`phase` ∈ DETECT, CLASSIFY, DECIDE, NUDGE, DEPLOY, ACT, VERIFY, LEDGER.
`actor` ∈ SENSOR, DRONE, BOLLARD, PAVER, NUDGE, QUEUE, VERIFIER.
Compiler invariants: ids unique, exactly one chain per trigger, at least one VERIFY step, resolution
metric present in some step's `evidence`, `requires` ⊆ step ids.

## telemetry.jsonl (append-only, runtime → observer)

```jsonc
{"t": 1734567890.12, "kind": "fix.step", "chainId": "chain.flooding.v1", "stepId": "s3",
 "problemId": "p_8812", "districtId": "district.ernakulam", "phase": "DEPLOY", "actor": "DRONE",
 "metric": "water_level_mm", "value": 240, "wallClock": "2026-12-16T09:04:51Z"}
```

The runtime only ever appends. The observer only ever reads. Neither has a handle on the other.

## mesh_manifest.json

```jsonc
{"schemaVersion": 1, "projection": {"lat0": 22.0, "lon0": 79.0},
 "meshes": [{"path": "Assets/Generated/Meshes/state_kerala_lod1.obj", "nodeId": "state.kerala",
             "level": "state", "lod": 1, "vertices": 48211, "triangles": 96000,
             "bounds": {"x": 0, "y": 0, "w": 512000, "h": 640000}}]}
```
