---
name: kalyeah-unity
description: >-
  Kalyeah Unity URP side: the hardened KalyeahAssetPostprocessor importer,
  core SRP-Batcher shaders, URP tier assets, lightmaps, probes and fog, combat
  states (CVD outlines, X-ray, hit-flash, cloak, dissolve), 6v6 memory
  budgets, shader stripping and PSO warmup. Use when importing Kalyeah assets
  into Unity, writing or fixing Kalyeah shaders or C# import tools, setting up
  lighting, or profiling mobile memory and draw calls.
---

# Kalyeah Unity URP

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. The C# and shader code lives in the references as code blocks. Copy it into the Unity project at the folder tree from `references/studio_ops_vcs_ci_handoff.md`.

## Load

| Task | Reference |
| :--- | :--- |
| Importer, core shaders, physics layers, NavMesh, memory, PSO warmup | `references/unity_urp_integration.md` (large; read only the section you need) |
| URP tier assets, lightmapper, probes, exposure, sky, fog, lobby stage | `references/lighting_and_urp_render_pipeline.md` |
| CVD outlines, X-ray, hit-flash, cloak, dissolve, material pool | `references/combat_gameplay_shaders_urp.md` |
| Runtime IK and animation | `kalyeah-animation` |

Spec keys: `urp_quality_tiers`, `lighting`, `physics_layers`, `match_memory_budget_mb`, `target_engine`.

## Import rules

- `KalyeahAssetPostprocessor.cs` turns `UBX_`, `USP_` and `UCX_` meshes into colliders. It keeps `UVMap_Lightmap`, and exposes the transforms that springs, IK and sockets need under `Optimize Game Objects`.
- Set `ModelImporter.bakeAxisConversion = true`, `isReadable = false`, and normal maps to OpenGL +Y.
- ASTC tiers come from `urp_quality_tiers`. Release the lobby texture set on match load.

## Never

- Use `MaterialPropertyBlock`. Use a 32-bit RSUV or the pre-allocated material pool.
- Use `clip()` in the living-hero shader. Swap to `Kalyeah_Hero_Dissolve_URP` on death.
- Use URP DBuffer decals, or `RequireDepthTexture` on mobile tiers.

## Gate

Pre-flight for merge: the headless `KalyeahCIValidator.cs` passes (`-batchmode -nographics -quit -executeMethod`). With no Unity installed, the gate is `not run`.
