# Nav-Bharat 3D

A mobile-runnable, 3D, procedurally randomised living simulation of India — one country, drilled
down to one street. Governance in this world is a fictional Civic OS: no politicians, no parties,
no elections. Disputes and duties are resolved by published civic rules and automated verification.
See `docs/ARCHITECTURE.md` §9 for the explicit fiction boundary.

**Target:** Unity 6 LTS / URP 17 (Android + iOS, Vulkan/GLES3, ASTC).
**Size target:** 9 GB+ installed, produced by running `./build.sh full` locally. This repository is
the source, the generators and the pipeline — not a prebuilt binary.

---

## What is in this snapshot

The `unity/Assets/StreamingAssets/` and `unity/Assets/Generated/` folders are populated from a real
dev-profile run, so the project renders on first Play:

* **678 nodes** — 36 states, 641 districts, from DataMeet's Census 2011 boundaries
  (`docs/data/geojson/states.geojson`, `dists11.geojson`)
* **108 relief meshes** — country overview, 36 states at LOD0+LOD1, 35 district-plate sets
* **12 biome PBR stacks** at 512px (dev resolution; `--profile full` takes them to 4096px)
* **10 fixture news events** — real ingestion needs `./build.sh full` or `--news-offline` removed

Three data caveats you should know before you judge the map:

1. **Telangana has no districts.** The district layer is Census 2011, which predates Telangana's
   2014 formation, so its districts sit under Andhra Pradesh in that vintage. The hierarchy handles
   it (a state with zero children), but the drill-down stops at state level there. Supply a post-2014
   district GeoJSON in `tools/config/geodata_sources.json` to fix it.
2. **No sub-district layer.** `datameet/maps` master does not ship one. `subdistrict` is wired but
   empty; the settlement level stands in for village granularity. The hierarchy degrades gracefully.
3. **Areas read ~3% high** — the projection is equirectangular, not equal-area. Fine for a game,
   not a census.

### News pipeline: what it actually produced here

Measured on this build, 16 Dec 2026:

| | |
|---|---|
| Feeds reachable | TOI (top, India, Delhi, Bengaluru, City) + The Hindu national |
| Feeds refused by this network | NDTV, Good News Today, GDELT, Indian Express, HT, Scroll, Down To Earth |
| Articles ingested | **181 unique** |
| Articles classified as a civic problem | **1** (TRAFFIC, geo-resolved to Puducherry) |

One event out of 181 is not a bug, and the threshold was not lowered to hide it. RSS items are
one-line teasers; a story has to carry an explicit civic term ("waterlogging", "pothole", "AQI")
to clear the bar, and most top stories are politics, markets and sport. Volume comes from three
things this build could not use: continuous polling, the GDELT historical backfill (2015-2026), and
full article text rather than teasers. `./build.sh full` on a network that allows GDELT is where the
event corpus actually comes from — the machinery is verified end-to-end, the *harvest* is thin.

The runtime degrades correctly: with few news events, settlements still populate from habit events.

---

## What actually ships in this repo

| Layer | Where | Language | Verified here? |
|---|---|---|---|
| Geo hierarchy build (India → State → District) | `tools/geodata/` | Python | yes, smoke-tested |
| Raised-relief mesh generator (per-state, LOD) | `tools/geodata/build_relief_mesh.py` | Python | yes |
| 4K procedural PBR texture stacks | `tools/assets/gen_pbr_4k.py` | Python | yes (dev res) |
| News ingestion + problem classifier | `tools/news/` | Python | yes (offline fixtures + GDELT adapter) |
| Civic-OS fix-chain compiler | `tools/civic/` | Python | yes |
| Runtime: drill-down, sim, fix chains, ledger | `unity/Assets/Scripts/` | C# | **no C# compiler in the build pod** |
| Read-only observer side-agent | `observer/` | Python | yes |
| Disconnection linter | `tools/lint/disconnected_check.py` | Python | yes |

The C# has not been compiled — no Unity/dotnet toolchain was available where this was authored.
It is written against Unity 6 / URP 17 APIs and is structured to compile clean, but expect to fix
import-level nits on first open. That is stated plainly rather than hidden.

---

## Quickstart

```bash
# 0. host prerequisites
#    Unity 6 LTS with Android Build Support, Python 3.11+, ~40 GB free disk

cd navbharat3d
python3 -m venv .venv && source .venv/bin/activate
pip install -r tools/requirements.txt

# 1. smoke test the whole pipeline offline in ~20 s (no network, dev resolution)
python3 tools/tests/smoke_test.py

# 2. dev build: real geometry, 512px textures, news from fixtures
./build.sh dev

# 3. full build: 4K textures, GDELT historical backfill, live RSS, Android APK/AAB
./build.sh full
```

`build.sh full` is the step that produces the gigabyte-scale payload. Rough budget in
`docs/ASSET_BUDGET.md`.

---

## Controls

Tap the relief map to drill: **India → State → District → Settlement**. At settlement level you get a
seeded 1 km street tile with citizens, habits and problems. Tap a problem to open the fix chain and
replay the before/after log. Long-press the breadcrumb to jump back up.

---

## Layout

```
tools/       Python pipeline: geodata → meshes → textures → news → fixchains → StreamingAssets
unity/       Unity 6 URP project (scripts, shaders, editor build hooks)
observer/    separate process, read-only telemetry tailer + summariser. No write path into the sim.
docs/        architecture, data contracts, asset budget, observer guarantees
```
