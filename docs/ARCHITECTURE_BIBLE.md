# Nav-Bharat 3D — Architecture Bible

Version 2.0 · Unity 6 LTS / URP 17 · Android + iOS

---

## 1. What this is

A mobile 3D simulation of India you can drill into from the whole country down to one street. Every
administrative unit is real geography from public boundary data; every street, citizen and problem
below district level is generated deterministically from that unit's id, so nothing about a
settlement is stored and everything regenerates identically on any device.

The world has no parties, no elections and no officeholders. A fictional civic rulebook is enforced
by sensors, verification and an append-only ledger. Section 10 states the fiction boundary
explicitly; read it before changing anything in the governance layer.

---

## 2. The five layers

```
   DATA            tools/geodata       real boundaries + real elevation
   CONTENT         tools/assets        procedural 4K PBR + mesh kits
   SIGNAL          tools/news          live and historical civic problems
   RULES           tools/civic         fix-chain DSL, validated at build time
   RUNTIME         unity/Assets        drill-down, simulation, 3D fixes, ledger
```

The pipeline is the only writer of content. The runtime never calls the network for content, so a
build is reproducible and works offline. News is ingested at build time, not at runtime: that makes
"live" and "historical" the same code path (a date range) and removes runtime rate limits and
privacy exposure from the app.

---

## 3. Geodata

### 3.1 Sources and vintage

| Layer | Source | Count | Vintage |
|---|---|---|---|
| States / UTs | datta07/INDIAN-SHAPEFILES `INDIA_STATES.geojson` | 36 (28 states + 8 UTs) | post-2019 |
| Districts | `INDIA_DISTRICTS.geojson` | 789 | post-2022 AP, post-2016 Telangana |
| Sub-districts | `INDIAN_SUB_DISTRICTS.geojson` | 5,466 nested (of 5,966) | older, mixed |
| Elevation | AWS Open Data terrain tiles (Terrarium, SRTM-derived) | 2,816 × 3,328 px | — |

The previous build used Census 2011 boundaries, which predate Telangana (2014) and the J&K
reorganisation (2019). That is why Telangana had zero districts. The 2019-vintage set carries all 33
Telangana districts.

### 3.2 Data repair

Real files are dirty. Three classes of defect, all measured on the actual source:

**Mojibake.** 51 district names carry a consistent encoding round-trip:
`DIB>NG VALLEY` → Dibang Valley, `HAM|RPUR` → Hamirpur, `DEHRAD@N` → Dehradun,
`Bengal#ru` → Bengaluru, `B\dar` → Bidar. `tools/geodata/admin_names.py` reverses this with a
character map derived from the observed values, and asserts zero malformed names remain.

**State-name drift.** The same state is spelled differently in each file:
`ANDAMAN AND NICOBAR ISLANDS` vs `ANDAMAN & NICOBAR`; `CHATTISGARH` vs `CHHATTISGARH`;
`TAMILNADU` vs `TAMIL NADU`; `DADAR` vs `DADRA`. A canonical key (uppercase, `&`→`AND`, punctuation
dropped, explicit alias table) collapses them so cross-layer joins work.

**Vintage drift.** The district layer is newer than the sub-district layer. Andhra Pradesh's 2022
reorganisation (13 → 26 districts) means sub-districts still name ANANTAPUR and Y S R, which no
longer exist as districts. Matching is therefore tiered and conservative:

| Tier | Meaning | Count |
|---|---|---|
| exact | canonical keys agree | 5,117 |
| token-subset | `KENDUJHAR` ⊂ `KEONJHAR KENDUJHAR` | 49 |
| fuzzy | one unambiguous ≥0.90 spelling match | 300 |
| unresolved | belongs to a district that no longer exists | 486 |

Unresolved sub-districts are **excluded from the tree and reported by state**, not force-fitted to a
surviving district. Inventing that relationship would be fabricating administrative geography.

### 3.3 Coordinate spaces

* **WGS84** `(lat, lon)` — canonical truth, carried in every record.
* **India-local metric** `(x=east m, y=north m)` — equirectangular anchored at 22°N / 79°E.
  Longitude scaled by `cos(lat)`. Error under 0.5% across India's extent; areas read ~3% high.
* **Unity local** `Vector3(x, height, z)` with `z = north`.

Per-state anchoring keeps float32 precision usable at district scale; a single country-wide origin
gives ~0.5 m jitter in the far south, visible as shimmer on a 1 km street tile.

---

## 4. Determinism

Every random draw goes through `DeterministicRandom` (xorshift128), seeded from
`crc32(node_id) ^ named_stream`. Streams are `"street"`, `"citizen"`, `"habit"`, `"verify"`,
`"district-pick"`.

Consequence: the district is 200 bytes of JSON and it regenerates the same streets, the same citizens
with the same names, the same habit pressures, forever, on any device. Storage scales with the number
of places (7,900 nodes ≈ 3.4 MB), not with the detail.

This is also what makes the observer's replay checkable: two runs of the same build produce the same
ledger.

---

## 5. Relief and meshes

`build_relief_mesh.py` rasterises projected rings into an int32 id raster, computes an inside
distance transform (two-pass chamfer, pure NumPy, no scipy), and drives height as

```
h = min(maxHeight, slope × distance_from_border) + demScale × max(0, elevation)
```

The bevel gives the plate-of-clay look with an edge that never self-intersects and needs no polygon
triangulation. The DEM term adds real Himalaya, Western Ghats and Eastern Ghats geometry, sampled
bilinearly from the Terrarium tiles in Web-Mercator space and exaggerated 5× (classic raised-relief
exaggeration — at true scale, 8,000 m is invisible across a 3,000 km map).

Outputs per state: LOD0 (~260k verts at full profile), LOD1 (~65k), plus a flat district-plate mesh
with one `o` group per district for tap-picking. The same raster becomes `state_id_map.png` (16-bit)
for cheap overview picking.

---

## 6. Textures

`gen_pbr_4k.py` synthesises tileable noise by spectral shaping: white noise → FFT → multiply by
`1/f^β` → inverse FFT. Periodic by construction, so there are no seams to paint out and no
photogrammetry licence to worry about. Per biome the stack composes height, albedo, normal (Sobel),
roughness and cavity AO. 21 biome recipes × 7 variants × 5 maps at 4096² — 735 maps, 13.13 GB measured.

"Photorealistic" here means *plausible PBR at distance*. On a 6-inch screen at relief-map distance it
reads as real; up close it reads as clean stylised.

---

## 7. News and the Civic OS

### 7.1 Ingestion

RSS/Atom is parsed with ElementTree (no feedparser dependency). A dead feed is logged and skipped,
never fatal. `enrich.py` then fetches full article bodies for articles showing any civic signal,
because headlines are one-line teasers.

Body extraction is the hard part. A publisher page is a JS shell plus a sidebar of other headlines,
and naive tag-stripping makes every article look like it is about everything — that is how a
dog-theft story became a "water crisis". `enrich.py` therefore uses per-domain containers, strips
boilerplate markers (`Trending`, `Also read`, `Top searches`), and requires the body to be *about*
the headline (≥30% of distinctive title tokens present) before attaching it.

### 7.2 Classification

A 12-type lexicon with word-boundary matching, because plain substring matching puts `aqi` inside
`Aaqib` and `water` inside `watermelon`. At least one strong term is required; weak vocabulary alone
cannot classify, because a 6,000-character crime story mentions "water" five times.

Measured on a 45-case labelled benchmark (27 positive, 18 negative including 10 adversarial
near-misses such as "stray bullet", "water purifier", "heat a pan"): **precision 100%, recall 100%**.
That is an upper bound — the cases were written alongside the lexicon — and the benchmark exists as a
regression gate, not as a field estimate.

Live yield on the day of writing: 181 articles → 18 events after enrichment, from 2 reachable
publishers. Volume comes from continuous polling plus the GDELT historical backfill, which the build
network refused.

### 7.3 Fix chains

A chain is a declarative state machine: `DETECT → CLASSIFY → DECIDE → NUDGE → DEPLOY → ACT → VERIFY →
LEDGER`. The compiler rejects any chain without a VERIFY step carrying a measurable evidence key, and
any resolution whose metric is never measured. That is what makes "and then it was fixed" a checkable
claim rather than narration.

At runtime `FixChainRunner` executes the same JSON. Verification is not a formality: a failed verify
re-runs the ACT step once, then escalates, leaving the problem unresolved and the ledger entry marked
unverified. **The simulation is allowed to fail a fix.**

---

## 8. The observer

A separate OS process that opens telemetry `O_RDONLY`, summarises, and writes only to its own `out/`.
Four guarantees, each mechanically enforced: read-only handle (refuses a writable one), no write path
into the sim, no socket, non-authoritative (the runtime has no import that could read it).
`tools/lint/disconnected_check.py` fails the build if any C# references it.

---

## 9. Build pipeline

```
./build.sh dev     ~3 min    512px, offline-safe, for iteration
./build.sh full    40-60 min 4096px, GDELT backfill, Android AAB
```

Stages are separate processes; the pipeline stops at the first failure rather than shipping a
half-built StreamingAssets folder. `tools/out/asset_report.json` records measured sizes per stage.

---

## 10. The fiction boundary

"Nav-Bharat 3D" is a **work of fiction and a systems sandbox**. Within the game world, parties,
elections and politicians do not exist; a fictional civic charter is enforced by an automated Civic
OS. `law_registry.json` is **invented game content**, written to be playable mechanics. It is not a
proposal for, a draft of, or a commentary on the actual Constitution of India, and it carries no
legal weight. Nothing in this repository asserts anything about real Indian law, real officials or
real institutions. Real news headlines are used as *inputs to a classifier* to seed simulation
events; the simulation's "fix" animations are fictional and must not be read as claims about how any
real problem was or could be solved.

---

## 11. Known limits

1. **The C# has never been compiled.** No Unity or dotnet toolchain exists in the build box. It is
   syntax-validated by a real C# grammar (tree-sitter), and cross-file type references are checked,
   but type resolution needs Unity's assemblies. CI runs a real compile when a Unity licence secret
   is present.
2. **486 sub-districts cannot be nested** without inventing a relationship (see 3.2).
3. **Village-level boundaries are not available pan-India** from open sources. The settlement
   generator provides village granularity procedurally; those hamlets are fictional and labelled so.
4. **No real photogrammetry.** All 4K surfaces are procedural.
