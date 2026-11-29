# Script Catalog (full descriptions)

Load when choosing between scripts or wiring a recipe. Each script's module docstring has its exact `Usage`; read that before running it. All scripts need Blender 5.2.2 LTS (`bpy`, `bmesh`, `numpy`); none need pip installs.

Run any script live via MCP (`import <mod>; mod.run(...)`) or headless CLI from the skill folder:
```sh
blender -b in.blend --factory-startup --python-exit-code 1 -P scripts/<script>.py -- <args>
```
On Windows, `blender` is `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"` and the path separator is `\`.

### Track A — Archetype Templates, Prep, Wrapping, Modular Gear, Lookdev & Weapons (Scripts 1–9)
1. **[`scripts/kalyeah_template_rig_builder.py`](../scripts/kalyeah_template_rig_builder.py)** — Reproducible builder generating canonical `assets/templates/kalyeah_base_{kid,agile,heavy}.blend` (`1.50/1.75/2.02 m`, 62-bone Generic DEF skeleton + eyelids, sockets, 16 L/R + viseme morphs).
2. **[`scripts/kalyeah_prep_highpoly.py`](../scripts/kalyeah_prep_highpoly.py)** — Gate 1.5 sculpt intake: for a hand-made high-poly sculpt, auto-orient `-Y`, ground `Z = 0`, weld doubles, normalize to archetype height, emit symmetry + landmark anchor JSON.
3. **[`scripts/kalyeah_wrap_template.py`](../scripts/kalyeah_wrap_template.py)** — Shape-key-safe Biharmonic RBF Landmark Warp (warping Armature edit-bones + sockets + Jacobian shape keys) + exclusion-masked BVH Shrinkwrap + volume-preserving Taubin smooth + zero-bleed weight transfer.
4. **[`scripts/kalyeah_modular_gear_rig.py`](../scripts/kalyeah_modular_gear_rig.py)** — Strip-and-Seal hidden body faces, role-based skinning (`rigid_single_bone`, `leaf_chain_only` with `0.0` leg bleed, `foot_toe_split`, `deform_transfer`), and VFX `socket_*` empty parenting.
5. **[`scripts/kalyeah_uv_td_pack.py`](../scripts/kalyeah_uv_td_pack.py)** — Hard-Edge ↔ UV-Seam sync, zone-weighted TD (`1.5–1.85×` Face, `1.2–1.6×` Back-Hair), `+1.0 U` mirror stacking, exact `128 px` Trim-Sheet V-band projection, and horizontal-U weapon camo alignment.
6. **[`scripts/kalyeah_hair_normals_uv.py`](../scripts/kalyeah_hair_normals_uv.py)** — Stylized *VALORANT* hair processor: spherical dome `DATA_TRANSFER` custom normals (`60–75%`), vertical ribbon UV rectification, and root-to-tip vertex-color gradient.
7. **[`scripts/kalyeah_facial_blendshapes.py`](../scripts/kalyeah_facial_blendshapes.py)** — Jacobian-aware facial morph transfer, symmetric-to-L/R vertex-mask splitting, and progressive `Blink_Half → Blink_Full` eyeball/cornea clearance checker.
8. **[`scripts/kalyeah_bake_and_synth.py`](../scripts/kalyeah_bake_and_synth.py)** — Metallic-safe Emission albedo bake, isolated smooth-cage Cycles baking, multi-slot `--preset-overrides`, real `_MAESMap.A` Emissive, `<= 0.45` env saturation enforcement, NumPy Voronoi dilation (`< 1 s` @ 2K), and TPDF OpenGL `+Y` normals.
9. **[`scripts/kalyeah_hardsurface_weapon_prep.py`](../scripts/kalyeah_hardsurface_weapon_prep.py)** — 1-seg bevel + FWN, exploded high/low bake layout, weapon mechanical skeleton (`wpn_root/slide/mag/trigger/core` + `socket_muzzle/grip_L/...`), and `--build-vfx` procedural smear/shockwave/beam builder.

### Track B — Animation, ROM, LODs, QA, Visual-Diff, Export & Orchestration (Scripts 10–16 & 21)
10. **[`scripts/kalyeah_anim_retarget.py`](../scripts/kalyeah_anim_retarget.py)** — Channelbags Mixamo/Cascadeur retargeter with T→`35°` A-pose delta, vertical-bob-safe `in_place`, child/sibling swing-twist math (`upper/lower_arm`, `upper_leg`), 30 fingers, quaternion continuity, `--manifest` batch mode, and `--events-out` `AE_*` JSON sidecar.
11. **[`scripts/kalyeah_rom_channelbags.py`](../scripts/kalyeah_rom_channelbags.py)** — Channelbags 240-frame acrobatic ROM stress test (all core blendshapes + twist/limb/jaw/eye/finger poses) + BVH cloth poke-through & edge-stretch telemetry JSON.
12. **[`scripts/kalyeah_anim_qa.py`](../scripts/kalyeah_anim_qa.py)** — Headless clip validator auditing `> 150°` gimbal spikes, loop pose/velocity seam continuity, non-unit scale keys, root-motion drift, and `AE_*` sidecar schema.
13. **[`scripts/kalyeah_lod_generator.py`](../scripts/kalyeah_lod_generator.py)** — Custom-normal-preserving (`DATA_TRANSFER`) `_LOD1` (`<= 55` bones, `<= 6` springs, `0` morphs) & `_LOD2` (`<= 32` bones, `0` springs, `<= 2` weights) generator with verified decimated tri caps.
14. **[`scripts/kalyeah_qa_gate.py`](../scripts/kalyeah_qa_gate.py)** — Comprehensive `kalyeah_spec.json` + `--contract` QA gate supporting `--mode hero`, `--mode weapon` (grip-at-origin), `--mode prop`, and `--mode construct` + `VAL-01` naming regex.
15. **[`scripts/kalyeah_visual_diff_qa.py`](../scripts/kalyeah_visual_diff_qa.py)** — Closed-loop NumPy quantitative QA: Silhouette IoU (`>= 0.88`), Contour Hausdorff diff PNG, 3D anthropometry, aim-lane intrusion, true `420 px` + 2 px blur composite, Rec.709 vertical slope, 60-30-10 & `>= 15%` grayscale delta, and Brettel/Viénot CVD contrast gate.
16. **[`scripts/kalyeah_export_unity.py`](../scripts/kalyeah_export_unity.py)** — Custom-normal-safe triangulation, strict 2-SMR merge (`SK_<Hero>_Body_LOD0` + `SK_<Hero>_GearHair_LOD0`) with unified UVs & `EMPTY` sockets, hardened FBX round-trip check, and 6-Camera Visual Truth Sheet.
21. **[`scripts/kalyeah_hero_pipeline.py`](../scripts/kalyeah_hero_pipeline.py)** — Declarative master orchestrator reading `<asset>_contract.json` + `<hero>_recipe.json` and chaining prep → wrap → gear/UV/hair → bake → ROM → LOD → QA → export with wired checkpoints (`after_wrap`, `after_bake_synth`, `after_240f_rom`) and `--dry-run`.

### Track C — Modular Arena Kits, Foliage, Terrain/Breakables & Distant Vistas (Scripts 17–20)
17. **[`scripts/kalyeah_env_qa_and_export.py`](../scripts/kalyeah_env_qa_and_export.py)** — `4 m` grid audit, `>= 4.5 m` ceiling check, FWN + Hard-Edge↔UV-Seam checks, O(N) Z-fighting detector, `UV1` Lightmap pack (skips `_Breakable`), multi-hull doorway-safe `UBX_`/`UCX_` + stair ramp wedges, static LODs with FWN transfer, and Unity FBX round-trip export.
18. **[`scripts/kalyeah_vista_builder.py`](../scripts/kalyeah_vista_builder.py)** — Declarative Ring-2 non-overlapping skyline shells (`6–12` draw calls) & Ring-3 concentric mountain/horizon strips (`2–4` draw calls, `<= 16` combined) with accurate `0.55–0.85` radial depth-parallax vertex fog.
19. **[`scripts/kalyeah_foliage_prep.py`](../scripts/kalyeah_foliage_prep.py)** — Tight leaf-card alpha audit (`< 20%` dead alpha), canopy dome custom normal transfer, and vertex-color wind baker (`R = phase`, `G = flutter`, `B = sway`, `A = canopy AO`).
20. **[`scripts/kalyeah_env_terrain_breakable.py`](../scripts/kalyeah_env_terrain_breakable.py)** — Ground tri-vertex color (`R/G/B` puddle) & stylized water shore-foam VC bakers, manifold `_Breakable` pre-fracture debris generator (mobile prefab-swap), and `--qa-vfx` polar-UV / VC validator.

### Edit safety

22. **[`scripts/kalyeah_scene_snapshot.py`](../scripts/kalyeah_scene_snapshot.py)** — Writes the names and counts Unity binds to (objects, parents, material slots, modifiers, vertex groups, UV maps, shape keys, attributes, bones, actions) as JSON. Diff a before and after snapshot with `python3 tools/kalyeah_scene_diff.py` (runs without Blender) to prove an edit was surgical.
