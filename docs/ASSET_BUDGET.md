# Asset budget — where the gigabytes come from

Estimates, not measurements. Run `./build.sh full` and read
`tools/out/asset_report.json` for real numbers. PNG sizes assume near-incompressible procedural
content at 4096², 8-bit except where noted.

| Item | Count | Each | Total |
|---|---|---|---|
| PBR biome stacks (albedo, normal, rough, ao, height16) | 12 biomes × 5 maps | ~28 MB | **1.7 GB** |
| Building kit atlases (facades, roofs, signage) | 40 | ~12 MB | 0.5 GB |
| Vegetation impostor atlases (4K, RGBA) | 24 | ~40 MB | 0.9 GB |
| Decals / road markings / civic props | 60 | ~8 MB | 0.5 GB |
| UI atlas + fonts + icon set | 1 set | — | 0.1 GB |
| State relief meshes LOD0-3 (uncompressed OBJ → mesh asset) | 36 states × 4 | 8–40 MB | **2.4 GB** |
| District plates (flat, LOD0) | 780 | ~0.6 MB | 0.5 GB |
| Settlement prop meshes (generated kits) | 120 | ~2 MB | 0.2 GB |
| Citizen/prop animation clips + rigs | 40 | ~4 MB | 0.2 GB |
| Ambient audio beds + SFX (procedural, 48 kHz) | 300 | ~1 MB | 0.3 GB |
| Addressables bundles (compressed, ASTC on device) | — | — | ~1.6 GB |
| StreamingAssets (hierarchy, events, fixchains, law) | — | — | 0.02 GB |
| Engine + IL2CPP + URP runtime + shader variants | — | — | ~0.4 GB |
| **Installed footprint** | | | **≈ 9.0–9.6 GB** |

The 4K stack is the single biggest lever: `--tex-res 2048` halves the build to ~5 GB;
`--tex-res 1024` lands ~3.2 GB. `--biomes urban_asphalt,rural_soil` cuts further.

Texture generation is the slow part: roughly 25–40 s per 4096² map on a modern laptop core, so a full
run is 30–50 minutes single-threaded. `--jobs N` runs biomes in parallel processes.
