# Kalyeah Unity URP Mobile Integration Reference (`v4.0.0`)

Drop-in Unity (`2022 LTS` / `Unity 6.0–6.3+`) URP Mobile pipeline files matching [`resources/kalyeah_spec.json`](../resources/kalyeah_spec.json). Every C# editor tool, HLSL shader, batching policy, and memory budget below is locked to **Kalyeah v4.0.0** truth constants:

| Locked v4.0.0 Invariant | Value / Rule |
| :--- | :--- |
| **Render Path** | **`Forward+`** on Flagship Mobile; **`Forward`** on Low/Mid `4 GB` Mobile |
| **Hero Skeleton** | **`55–75`** deform bones (`62` canonical `LOD0`), `<= 55` (`LOD1`), `<= 32` (`LOD2`); Generic Runtime Rig |
| **Gameplay ASTC (Flagship)** | `2K` Body / `1–2K` Gear (`max_size_gear: 2048`): `ASTC 4×4` Normal, `ASTC 5×5` Base & MAES |
| **Gameplay ASTC (Low/Mid `4 GB`)** | `1K` (`1024`) `ASTC 6×6` via Addressables **SD/HD** variant bundles |
| **Lobby / Showcase ASTC** | Dedicated `/Lobby/` `2K ASTC 4×4` (Base/Normal/MAES), **unloaded on match load** |
| **Trim-Sheet V-Bands (`2048²`)** | Exact `128 px` multiples: `0.0000–0.5000`, `0.5000–0.6875`, `0.6875–0.8750`, `0.8750–1.0000` |
| **Arena & Vista Caps** | Min ceiling `4.5 m`; Ring 2 + Ring 3 Vista `<= 16` draw calls (`0` vista colliders/shadows) |

---

## Where each part lives

This reference is split so an agent loads only the part its task needs.

| Need | File |
| :--- | :--- |
| Generic runtime rig vs offline Humanoid; the `KalyeahAssetPostprocessor.cs` importer (colliders, lightmap UVs, exposed transforms, ASTC) | [`unity_import_and_rig.md`](./unity_import_and_rig.md) |
| SRP-Batcher shader rules; `Kalyeah_StylizedHero_URP`; `Kalyeah_SmearArc_Unlit_URP` | [`unity_shaders_hero_and_fx.md`](./unity_shaders_hero_and_fx.md) |
| `Kalyeah_Env_TrimSheet_URP`, `Kalyeah_Decal_Mesh_URP`, `Kalyeah_Vista_UnlitFog_URP`, `Kalyeah_Env_TriVertexBlend_URP`, `Kalyeah_Foliage_WindCard_URP`, `Kalyeah_StylizedWater_URP` | [`unity_shaders_environment.md`](./unity_shaders_environment.md) |
| Umbra occlusion, physics layer matrix, NavMesh carving, batching matrix, `LODGroup`, distance-throttled animator | [`unity_scene_culling_batching.md`](./unity_scene_culling_batching.md) |
| 6v6 match memory budget, `KalyeahShaderVariantStripper.cs`, `GraphicsStateCollection` PSO warmup | [`unity_memory_variants_pso.md`](./unity_memory_variants_pso.md) |
