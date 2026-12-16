# Architecture

## 1. Shape of the system

```
        [ Python pipeline, runs on the dev machine ]
  DataMeet GeoJSON ─┐
  GDELT / RSS ──────┤→ normalize → classify → problem_events.jsonl
                    ├→ project → rasterize → raised-relief meshes (.obj) + manifest
                    ├→ spectral noise → 4K PBR stacks (albedo/normal/rough/ao/height)
                    └→ fix-chain DSL → validated fixchains.json
                                        │
                          Assets/StreamingAssets + Assets/Generated
                                        │
        [ Unity 6 URP runtime, on the phone ]
  ReliefMap → DrilldownController → SettlementGenerator → CivicSimulation
                                        │
                    CitizenAgent / HabitSystem → ProblemInstance
                                        │
                                FixChainRunner ─→ FixLedger ─→ telemetry.jsonl (append-only)
                                        │                          │
                                   DrilldownHUD                    │ read-only
                                                                   ▼
                                                    [ observer/ separate process ]
```

The pipeline is the only writer of content. The runtime never calls the network for content, so a
build is reproducible and works offline. News is ingested at build time, not at runtime — this is
deliberate: it makes "historical" and "live" the same code path (a date range), and it removes
runtime rate limits and privacy exposure from the app.

## 2. Coordinate system

Three spaces, one conversion module (`tools/geodata/geo_common.py`, mirrored in
`unity/Assets/Scripts/Core/GeoCoordinate.cs`):

* **WGS84** `(lat, lon)` doubles — the canonical truth, carried in every JSON record.
* **India-local metric** `(x=east_m, y=north_m)` — an azimuthal-equidistant-ish projection anchored
  at 22.0°N / 79.0°E. Metres-per-degree-longitude is scaled by `cos(lat)`. Good to <0.3% across
  India's extent, which is far below what a relief map can show.
* **Unity local** `Vector3(x, height_m, z)` — same metres, `z = -north_m`.

Anchoring per state (not per country) is what keeps float32 precision usable at district scale; a
single India-wide origin gives ~0.5 m jitter in the far south, which shows up as shimmer on a 1 km
street tile.

## 3. Hierarchy and drill-down

`hierarchy.json` is a nested tree: `India → State → District → SubDistrict`. The sub-district layer
is optional and empty in the default build: `datameet/maps` master carries no sub-district GeoJSON, so
districts terminate at `children: []` and the settlement level provides village granularity. Every
consumer tolerates a missing level rather than assuming one exists. Each node carries
`id` (slug), `name`, `level`, `parentId`, `centroid{lat,lon}`, `bbox`, `areaKm2`, `seed`
(deterministic 32-bit hash of `id`).

Seed is the whole trick: **nothing about a settlement is stored**. The street layout, building
heights, citizen names, habit probabilities and problem spawn times for "Ward 7, Kochi" are all
derived from `hash("district.kochi")`. The district is 200 bytes of JSON and it regenerates
identically forever, on any device, at any time. Storage scales with the number of places (7,900
sub-districts ≈ 1.6 MB), not with the detail.

Drill levels:

| Level | Camera | Content | Picking |
|---|---|---|---|
| India | ortho-ish top-down | one overview relief mesh (LOD3) | per-state MeshCollider |
| State | tilted 45° | state relief LOD1 + district plates | per-district MeshCollider |
| District | 60° | district plate + sub-district outlines | outline hit-test in 2D |
| Settlement | ground, 1 km tile | procedural streets, buildings, citizens | colliders |

## 4. Raised relief

`build_relief_mesh.py` rasterises projected rings into an int32 state-ID raster, computes an inside
distance transform (two-pass chamfer, pure NumPy), and drives height as
`h = min(maxHeight, k * distance_from_border) + dem(x,y)`. That produces the plate-of-clay look with
a bevel that never self-intersects, and it needs no polygon triangulation library. The same raster
becomes `state_id_map.png` (16-bit) for cheap picking and for the minimap.

Per-state meshes, not one national mesh: culling, per-state LOD budget, and a 4K id-map is then only
needed for the overview.

## 5. Textures

`gen_pbr_4k.py` synthesises tileable noise by spectral shaping: white noise → FFT → multiply by
`1/f^beta` → IFFT. Result is periodic by construction, so there are no seams to fix and no
photogrammetry licence to worry about. Per biome the stack is composed from that base plus
periodic Worley cells (aggregate/gravel), a ramp-mapped albedo, Sobel-derived normals, cavity AO and
a roughness remap. 4096², 5 maps, 12 biomes.

"Photorealistic" here means *plausible PBR at distance*, not scanned reality. On a 6-inch screen at
relief-map viewing distance it reads as real. Up close on a street it reads as clean stylised.

## 6. Civic OS

A fix chain is a declarative state machine in JSON: `DETECT → CLASSIFY → DECIDE → NUDGE → DEPLOY →
ACT → VERIFY → LEDGER`. The compiler (`tools/civic/fixchain_compiler.py`) rejects any chain that
lacks a `VERIFY` step with a measurable evidence key, so "and then it was fixed" cannot be asserted
without a before/after number. `FixChainRunner` executes the same JSON at runtime; each phase maps to
an `IFixActor` that owns its own animation.

This is the honest core of requirement 3: the *claims* the sim makes are all machine-checked
transitions on a ledger, and the HUD's "before → after" panel is a read of that ledger, not a
narrative.

## 7. Observer

See `docs/OBSERVER.md`. One sentence: a separate OS process that opens the telemetry file `O_RDONLY`,
summarises, and writes only to its own `out/` directory. It has no socket, no write handle into the
sim, and `tools/lint/disconnected_check.py` fails the build if any C# ever references it.

## 8. Determinism

Every random draw goes through `DeterministicRandom` (xorshift128, seeded from the hierarchy seed
plus a named stream: `"habit"`, `"spawn"`, `"street"`). Two devices with the same build see the same
Kochi. This is also what makes the observer's replay verifiable.

## 9. Fiction boundary — read this

"Nav-Bharat 3D" is a **work of fiction and a systems sandbox**. Within the game world, political
parties, elections and politicians do not exist; a fictional set of civic rules ("the Charter") is
enforced by an automated Civic OS. `unity/Assets/StreamingAssets/law_registry.json` is **invented game
content**, written to be playable mechanics — it is not a proposal for, a draft of, or a commentary
on the actual Constitution of India, and it carries no legal weight. Nothing in this repository
asserts anything about real Indian law, real officials, or real institutions. Real news headlines are
used as *inputs to a classifier* to seed simulation events; the simulation's "fix" animations are
fictional and must not be read as claims about how any real problem was or could be solved.
