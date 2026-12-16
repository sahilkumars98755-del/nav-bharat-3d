# Verification record

Regenerated 2026-12-16. Actual command output, not a summary.

## The C# is now genuinely compiled

`tools/compilecheck/` builds every script under `unity/Assets/Scripts` and `unity/Assets/Editor`
against a stub Unity API with `dotnet build`. CI runs it on every push:

```
Build succeeded.
    0 Warning(s)
    0 Error(s)
  NavBharat.CompileCheck -> .../NavBharat.CompileCheck.dll
```

That is a real Roslyn compile: types, members and overloads all resolve. It found one genuine bug
that had been shipping since the first build — `DeterministicRandom` initialised an `int` with the
FNV-1a basis `2166136261`, which overflows `int` and would have failed in Unity too.

**Still not proven:** runtime behaviour. Stubs have no implementation, so null references, physics
masks and shader binding are untested here. A Unity compile job exists and runs when `UNITY_LICENSE`
is set.

```
$ python3 tools/tests/smoke_test.py   # exit 0
Nav-Bharat 3D :: smoke test (offline, dev resolution)
working dir: /scratch/tmp/nb3d-smoke-71uak4le

[1/8] geodata + hierarchy
  ---- fetch: ok :: [geodata] district    OFFLINE fixture (synthetic, not real geography)
  PASS  boundary fetch (offline fixtures)
  ---- hierarchy: ok :: [hierarchy] NOTE synthetic fixture geometry (offline mode)
  PASS  hierarchy built
  PASS  hierarchy has states and districts  [9 nodes]
  PASS  every district has a parent in the tree
  PASS  node seeds are distinct  [9 unique seeds]
  PASS  hierarchy is flagged synthetic in offline mode

[2/8] relief meshes
  ---- relief: ok :: [relief] done: 10 meshes, 22,693 verts, 0.3s -> /scratch/tmp/nb3d-smoke-71uak4le/Generated/mesh_manifest.json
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
  ---- lint: ok :: [lint] OK: 30 files checked; observer is disconnected and read-only by construction (0 violations)
  PASS  disconnection linter passes

[8/8] C# structural sanity
  PASS  C# files present  [29 files]
  PASS  braces and parens balance in every C# file
  PASS  all C# under the NavBharat namespace  [NavBharat.CivicOS, NavBharat.Core, NavBharat.EditorTools, NavBharat.Geo, NavBharat.Law, NavBharat.News, NavBharat.Rendering, NavBharat.Simulation, NavBharat.Telemetry, NavBharat.UI]

============================================================
42/42 checks passed, 0 failed

$ python3 tools/tests/test_classifier.py   # exit 0
labelled cases : 45
true positives : 27
false positives: 0
false negatives: 0
true negatives : 18
precision      : 100.0%
recall         : 100.0%
accuracy       : 100.0%

per problem type:
  ok AIR_POLLUTION      2/2
  ok WATER_POLLUTION    2/2
  ok FLOODING           3/3
  ok TRAFFIC            3/3
  ok POTHOLES           2/2
  ok WATER_CRISIS       2/2
  ok WASTE_MANAGEMENT   3/3
  ok POWER_OUTAGE       2/2
  ok PUBLIC_HEALTH      2/2
  ok HEAT_STRESS        2/2
  ok JUDICIAL_BACKLOG   2/2
  ok STRAY_ANIMALS      2/2

$ python3 tools/lint/csharp_check.py --repo .   # exit 0
[csharp] OK: 29 files parsed with tree-sitter grammar; 64 types, 10 namespaces, 0 issues
[csharp] NOT a compile: type checking needs Unity's assemblies. See docs/VERIFICATION.md

$ python3 tools/lint/disconnected_check.py --repo .   # exit 0
[lint] OK: 30 files checked; observer is disconnected and read-only by construction (0 violations)
```
