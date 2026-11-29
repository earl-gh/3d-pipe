---
name: kalyeah-unity
description: >-
  Kalyeah Unity URP for flagship mobile: the hardened
  KalyeahAssetPostprocessor importer, SRP-Batcher shaders, URP tier assets,
  lightmaps, probes and fog, combat states (CVD outlines, X-ray, hit-flash,
  cloak, dissolve), 6v6 memory, shader stripping and PSO warmup. Use when
  importing Kalyeah assets into Unity, writing or fixing Kalyeah shaders or
  C# tools, lighting a map, or chasing frame drops, hitches or memory ("ult
  clash hitches", "outlines missing for colorblind players").
---

# Kalyeah Unity URP

Paths are in the hub folder `../kalyeah-3d-pipeline/`. The C# and shader code lives in the references as code blocks. Copy it into the Unity project using the folder tree in `references/studio_ops_vcs_ci_handoff.md`.

## Rules

- **The SRP Batcher stays on.** Never use `MaterialPropertyBlock`; use a 32-bit RSUV or the pre-allocated material pool.
- **No `clip()` in the living-hero shader.** Swap to `Kalyeah_Hero_Dissolve_URP` on death.
  - Why: alpha test defeats early-Z on tile-based GPUs.
- **No URP DBuffer decals,** and no `RequireDepthTexture` on mobile tiers.
- **Import settings:**
  - `ModelImporter.bakeAxisConversion = true`
  - `isReadable = false`
  - OpenGL +Y normals
  - Expose the transforms that springs, IK and sockets need under `Optimize Game Objects`
- **ASTC tiers** come from `urp_quality_tiers`. Release the lobby texture set on match load.
- **CVD outlines** use the quarter-resolution stencil renderer feature with colors from `colorblind_team_palettes`.

## Load

Read only the part you need.

| Task | Reference |
| :--- | :--- |
| Generic rig, `KalyeahAssetPostprocessor.cs` | `references/unity_import_and_rig.md` |
| Hero and smear shaders, SRP Batcher rules | `references/unity_shaders_hero_and_fx.md` |
| Trim, decal, vista, ground, foliage, water shaders | `references/unity_shaders_environment.md` |
| Occlusion, physics layers, NavMesh, batching, LODGroup | `references/unity_scene_culling_batching.md` |
| 6v6 memory, variant stripping, PSO warmup | `references/unity_memory_variants_pso.md` |
| URP tiers, lightmaps, probes, exposure, fog, lobby stage | `references/lighting_and_urp_render_pipeline.md` |
| CVD outlines, X-ray, hit-flash, cloak, dissolve | `references/combat_gameplay_shaders_urp.md` |
| Runtime IK and animation | `kalyeah-animation` |

The index of the split Unity reference: `references/unity_urp_integration.md`. Spec keys: `urp_quality_tiers`, `lighting`, `physics_layers`, `match_memory_budget_mb`, `target_engine`.

## Steps

1. **Install** the importer and shaders from the references into the project tree.
2. **Import** the FBX and confirm the importer converted colliders and kept `UVMap_Lightmap`.
3. **Light** maps per the lighting reference. Breakables use probes only.
4. **Profile** a 6v6 scene against `match_memory_budget_mb` and the VFX overdraw caps.

## Gate

- Static check: from the repo root, `python3 tools/kalyeah_code_lint.py <Unity Assets folder>` reports 0 problems for every C# file and shader you wrote or changed. It runs without Unity.
- Pre-flight for merge: the headless `KalyeahCIValidator.cs` passes (`-batchmode -nographics -quit -executeMethod`). Without Unity, report it `not run`.

## Hand off

The user's build or CI. Report gates per the router's done report.
