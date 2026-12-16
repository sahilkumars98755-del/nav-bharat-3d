# unity/ — Nav-Bharat 3D runtime (Unity 6 LTS, URP 17)

Open this folder as a project with Unity 6 LTS (6000.0.x). If Unity Hub offers a newer 6000.x patch,
take it and let it rewrite `ProjectSettings/ProjectVersion.txt`.

## First open

1. Unity imports `Assets/Generated/Meshes/*.obj` and `Assets/Generated/Textures/*.png` and creates a
   `NavBharatMeshRegistry` asset in `Assets/Resources/` automatically. If it does not, run
   **Nav-Bharat ▸ Rebuild Mesh Registry**.
2. Press Play. There is no scene to build: `Bootstrap` creates the camera, light, services and HUD at
   runtime from an empty scene. The batch build creates `Assets/Scenes/Main.unity` if it is missing.
3. If nothing renders, the pipeline has not run — `Assets/StreamingAssets/` must contain
   `hierarchy.json`, `problem_events.jsonl`, `fixchains.json` and `law_registry.json`.

## Input handling

`InputCompat` compiles against either backend. Whatever **Project Settings ▸ Player ▸ Active Input
Handling** is set to (Old, New, or Both) will work.

## What is generated vs hand-written

| Folder | Source | Safe to edit by hand? |
|---|---|---|
| `Assets/Generated/` | `tools/` pipeline | no — regenerated |
| `Assets/StreamingAssets/` | `tools/` pipeline (+ `law_registry.json`, authored) | `law_registry.json` only |
| `Assets/Scripts/` | hand-written | yes |
| `Assets/Shaders/` | hand-written | yes |
| `Assets/Editor/` | hand-written | yes |

## Known gaps on first open

* No `.meta` files are committed; Unity generates them. Expect one noisy first import.
* The HUD is IMGUI. It is functional and ugly on purpose — swap it for uGUI when the layout settles.
* `Assets/Generated/` is gitignored, so a fresh clone has no meshes until `./build.sh dev` runs.
