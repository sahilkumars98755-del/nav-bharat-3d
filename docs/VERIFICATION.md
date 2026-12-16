# Verification record

Produced by `python3 tools/tests/smoke_test.py` on 2026-12-16, offline, at dev
resolution. This is the actual output, not a summary.

Scope: every Python stage of the pipeline, the artifact invariants (OBJ face indices, JSON schema
alignment with the C# DTOs, coordinate containment), the observer's read-only contract, and the
disconnection linter. The test runs entirely inside a temp directory and never touches the shipped
build.

**Not covered:** the C# has never been compiled. No Unity or dotnet toolchain existed where this was
written. The structural checks below (namespace, brace balance, DTO field alignment) are the limit of
what could be verified without an editor. Expect to fix import-level nits on first open.

```
Nav-Bharat 3D :: smoke test (offline, dev resolution)
working dir: /scratch/tmp/nb3d-smoke-53isbz1x

[1/8] geodata + hierarchy
  ---- fetch: ok :: [geodata] district    OFFLINE fixture (synthetic, not real geography)
  PASS  boundary fetch (offline fixtures)
  ---- hierarchy: ok :: [hierarchy] NOTE build used synthetic fixture geometry (offline mode)
  PASS  hierarchy built
  PASS  hierarchy has states and districts  [9 nodes]
  PASS  every district has a parent in the tree
  PASS  node seeds are distinct  [9 unique seeds]
  PASS  hierarchy is flagged synthetic in offline mode

[2/8] relief meshes
  ---- relief: ok :: [relief] done: 10 meshes, 22,693 verts, 0.3s -> /scratch/tmp/nb3d-smoke-53isbz1x/Generated/mesh_manifest.json
  PASS  relief mesh build
  PASS  manifest lists meshes  [10 meshes]
  PASS  overview OBJ indices are valid  [3840 verts, 1980 faces, max index 3786]
  PASS  every manifest path exists on disk
  PASS  state id map written

[3/8] textures
  ---- pbr: ok :: [pbr] done: 2 biomes, 0.2 MB, 0.1s
  PASS  texture generation
  PASS  five maps per biome  [2 biomes]
  PASS  height maps are 16-bit

[4/8] news ingestion + classification
  ---- ingest: ok :: [ingest] 10 unique articles -> /scratch/work/navbharat3d/tools/out/raw_articles.jsonl
  PASS  RSS ingest (fixture)
  ---- events: ok :: [events] WATER_CRISIS:1, PUBLIC_HEALTH:1, TRAFFIC:1, FLOODING:1, POTHOLES:1, JUDICIAL_BACKLOG:1, POWER_OUTAGE:1, WASTE_MANAGEMENT:1, AIR_POLLUTION:1, STRAY_ANIMALS:1
  PASS  event emission
  PASS  events produced  [10 events]
  PASS  every event resolves to a known district
  PASS  event ids unique
  PASS  event coordinates fall inside the district bbox
  PASS  severity and confidence are normalised

[5/8] fix chains
  ---- fixchain: ok ::   chain.water_pollution.v1           WATER_POLLUTION        8 steps  16.3s  do_mgl 2.1 -> 5.0
  PASS  fix-chain compiler accepts all chains
  PASS  12 problem chains + 6 habit chains  [18 chains]
  PASS  every chain has a VERIFY step with evidence
  PASS  every chain declares a before/after metric
  PASS  taxonomy fully covered
  PASS  all six habits covered

[6/8] C# contract alignment
  PASS  ProblemEvent DTO matches problem_events.jsonl  [all JSON keys have a C# field]
  PASS  ProblemEventSource DTO matches event source  [all JSON keys have a C# field]
  PASS  FixStep DTO matches fixchains.json  [all JSON keys have a C# field]
  PASS  FixChain DTO matches fixchains.json  [all JSON keys have a C# field]
  PASS  GeoNode DTO matches hierarchy.json  [all JSON keys have a C# field]

[7/8] observer + disconnection invariant
  ---- observer: ok :: [observer] 11 lines, 2 chains completed, 2 verified -> report.md, state.json
  PASS  observer runs
  PASS  report contains the fix ledger
  PASS  observer flags the unclosed chain
  PASS  observer flags the failed verification
  PASS  observer computed a before/after delta
  ---- selfcheck: ok ::   [ok]   observer is read-only and disconnected
  PASS  observer self-check passes
  ---- lint: ok :: [lint] OK: 26 files checked; observer is disconnected and read-only by construction (0 violations)
  PASS  disconnection linter passes

[8/8] C# structural sanity
  PASS  C# files present  [25 files]
  PASS  braces and parens balance in every C# file
  PASS  all C# under the NavBharat namespace  [NavBharat.CivicOS, NavBharat.Core, NavBharat.EditorTools, NavBharat.Geo, NavBharat.Law, NavBharat.News, NavBharat.Simulation, NavBharat.Telemetry, NavBharat.UI]

============================================================
42/42 checks passed, 0 failed

```
