# Asset budget — measured

These are measured sizes from an actual run, not estimates. Regenerate with `./build.sh full`;
the pipeline writes `tools/out/asset_report.json` each time.

| Asset class | Count | Measured | Notes |
|---|---|---|---|
| 4K PBR texture stacks | 147 stacks (735 maps) | **13.13 GB** | 21 biome recipes x 7 variants x 5 maps at 4096² |
| Relief + district meshes | 112 OBJ | 0.34 GB | 37 states LOD0/LOD1 + 791 district plates + overview, DEM-driven |
| StreamingAssets | 6 files | 3.41 MB | hierarchy 3.4 MB, events, chains, law |
| **Pipeline output** | | **13.47 GB** | before Unity's own build |
| Engine + IL2CPP + shader variants | — | ~0.4 GB | added by the player build |
| **Installed footprint** | | **~13.9 GB** | |

## Where it comes from

The 4K stack dominates, as intended. Per map at 4096²:

| Map | Typical size |
|---|---|
| albedo (RGB) | 7-9 MB |
| normal (RGB) | 30-38 MB |
| height (16-bit) | 24-28 MB |
| roughness (L) | 4-6 MB |
| ambient occlusion (L) | 5-7 MB |

Normal and height maps are the expensive ones because they carry high-frequency detail that PNG
cannot compress. 147 stacks x ~89 MB = 13.1 GB.

## Shrinking it

| Change | Result |
|---|---|
| `--res 2048` | ~6 GB |
| `--variants 2` | ~4 GB |
| `--biomes urban_asphalt,rural_soil,...` | proportional to biome count |
| `--jobs 1` at 4096 | required on 8 GB RAM; each worker peaks near 1 GB |

## Timing, measured

* One 4096² stack: **9.4 s**
* Full run (147 stacks, `--jobs 1`): **23 min 18 s**
* Relief rebuild at 2048 raster with DEM: **48 s**

Ship with Addressables groups per state so the Play Store download stays under the initial-install
cap and states stream on demand.
