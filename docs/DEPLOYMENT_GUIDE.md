# Nav-Bharat 3D — Local Build & Mobile Deployment Guide

---

## 1. What you need

| Requirement | Version | Notes |
|---|---|---|
| Unity | 6 LTS (6000.0.x) | with **Android Build Support** + SDK/NDK/JDK |
| Python | 3.11+ | pipeline only; the app does not run Python |
| Disk | ~40 GB free | 4K assets are the bulk; ~14 GB for a full profile |
| RAM | 8 GB+ | texture generation peaks around 1 GB per worker |

iOS additionally needs macOS with Xcode and an Apple developer account.

---

## 2. First run

```bash
unzip NavBharat3D-source.zip && cd navbharat3d
python3 -m venv .venv && source .venv/bin/activate
pip install -r tools/requirements.txt
pip install tree_sitter tree_sitter_c_sharp   # optional, for the C# validator

# verify the whole pipeline offline in ~20 s
python3 tools/tests/smoke_test.py

# build content: boundaries, DEM, meshes, textures, news, chains
./build.sh dev          # ~3 min, 512px
```

Then open `unity/` with Unity Hub and press Play. There is no scene to wire: `Bootstrap` creates the
camera, light, services and HUD at runtime from an empty scene.

---

## 3. Profiles

| | dev | full |
|---|---|---|
| Texture resolution | 512² | 4096² |
| Texture variants | 1 | 7 per biome |
| Relief raster | 512 px | 4096 px |
| State mesh budget | 24k verts | 260k verts |
| News | fixtures or live | live + GDELT backfill |
| Wall time | ~3 min | 40–60 min |
| Output | ~0.15 GB | ~12–14 GB |

```bash
./build.sh full
```

If the texture stage is the long pole, run it separately and in the background:

```bash
python3 tools/assets/gen_pbr_4k.py --res 4096 --biomes all --variants 7 --jobs 1
```

Keep `--jobs 1` at 4096. Each worker peaks near 1 GB; three workers will exhaust an 8 GB machine.

---

## 4. Android build

```bash
export UNITY_PATH=/path/to/Unity/Editor/Unity      # the Editor binary, not the Hub
./build.sh full
```

or by hand: **Nav-Bharat ▸ Build Android** from the menu.

Outputs to `unity/Builds/Android/`:

* `NavBharat3D-dev.apk` (development build)
* `NavBharat3D-release.aab` (release, for Play Store)

Settings the builder applies: ARM64 only, IL2CPP, minSdk 26, ASTC + ETC2 fallback, Medium stripping
for release.

### Device install

```bash
adb install -r unity/Builds/Android/NavBharat3D-dev.apk
adb logcat -s Unity | grep NavBharat
```

### First-launch checklist

1. The relief map renders and the breadcrumb reads "India".
2. Tapping a state descends and the camera flies in.
3. Tapping a district plate descends again.
4. Tapping once more drops you into a street with citizens walking.
5. Problems appear on the right panel; tapping one runs a fix chain you can watch.
6. The ledger footer count rises as chains complete.

If step 1 fails, `Assets/StreamingAssets/hierarchy.json` is missing — the pipeline has not run.

---

## 5. iOS build

1. `Nav-Bharat ▸ Build iOS` (or `PlayerBuilder.BuildIOS` in a script).
2. Open the exported Xcode project, set a signing team.
3. Metal is the only graphics API; the relief shader is URP/HLSL and compiles to Metal unchanged.
4. Test on device: the 3.4 MB hierarchy parse plus first mesh load takes ~1.5 s on an A12.

---

## 6. Where the gigabytes go

| Asset class | Full profile |
|---|---|
| 4K PBR stacks (21 biomes × 7 variants × 5 maps) | ~11.5 GB |
| Relief + district meshes | ~2.4 GB |
| Engine + IL2CPP + shader variants | ~0.4 GB |
| StreamingAssets | ~0.02 GB |
| **Installed footprint** | **~14.3 GB** |

To shrink: `--res 2048` halves textures (~6 GB total); `--variants 2` cuts to ~4 GB;
`--biomes urban_asphalt,rural_soil,...` generates only what your scene uses.

Use Addressables groups per state so the Play Store download stays under the initial-install cap and
states stream on demand.

---

## 7. Troubleshooting

**"hierarchy.json not found"** — run `./build.sh dev`. StreamingAssets is gitignored.

**Map is grey / no mesh** — the mesh registry has not been rebuilt. Unity ▸ **Nav-Bharat ▸ Rebuild
Mesh Registry**.

**Textures look flat** — the importer keys off filename suffixes (`_albedo`, `_normal`, `_rough`,
`_ao`, `_height`). Renaming a generated file breaks its import settings.

**OOM during texture generation** — you are running `--jobs > 1` at 4096. Use 1.

**News produces almost nothing** — expected on a thin day, or the publisher is serving a JS shell.
Check `tools/out/raw_articles.jsonl` count and run `enrich.py`; TOI bodies are JS-rendered and often
unavailable without a browser.

**Observer sees nothing** — point it at the device file:
`adb pull /sdcard/Android/data/in.navbharat.sim3d/files/telemetry.jsonl`

---

## 8. CI

`.github/workflows/ci.yml` runs the Python pipeline tests, the classifier benchmark, the C# validator
and the disconnection linter on every push. A Unity compile job runs when `UNITY_LICENSE` is set in
repository secrets; without it that job is skipped rather than failed, so forks still get the rest.

---

## 9. Verifying a build before you ship it

```bash
python3 tools/tests/smoke_test.py        # 42 artifact assertions
python3 tools/tests/test_classifier.py   # precision/recall gate
python3 tools/lint/csharp_check.py       # C# syntax + namespace resolution
python3 tools/lint/disconnected_check.py # observer stays disconnected
```

All four are wired into `build.sh` and CI. A build that fails any of them is not a build.
