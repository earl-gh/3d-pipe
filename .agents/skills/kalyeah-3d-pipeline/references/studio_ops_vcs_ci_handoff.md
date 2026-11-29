# Kalyeah Studio Ops, Repository Taxonomy, VCS Hygiene, Headless Unity CI & Handoff SOP (v4.0.0)

> **Purpose:** End-to-end studio operations blueprint governing **canonical Unity repository paths**, **`VAL-01` naming regex**, **Prefab & Variant architecture**, **Addressables SD/HD & Lobby memory lifecycle**, **Git LFS / Perforce VCS hygiene**, **Headless Unity CI validation**, **Audio Surface / Minimap baking**, **Mobile TBDR GPU profiling**, and **3-Stage Production Handoffs** for **Kalyeah v4.0.0**.

---

## 1. Canonical Unity Repository Tree & `VAL-01` Strict Naming Regex

Every asset path read by `KalyeahAssetPostprocessor.cs` and `KalyeahCIValidator.cs` is locked to one unambiguous repository taxonomy—eliminating legacy `/heroes/` vs. `/Characters/` import drift:

```text
Assets/
├── Art/
│   ├── Characters/
│   │   └── <HeroName>/
│   │       ├── Meshes/       (SK_<Hero>_Body_LOD0..2.fbx, SK_<Hero>_GearHair_LOD0..2.fbx)
│   │       ├── Animations/   (SK_<Hero>@<ClipName>.fbx + .events.json sidecar)
│   │       ├── Textures/     (T_<Hero>_{Body,GearHair}_{BaseColor,Normal,MAES}.png)
│   │       ├── Materials/    (M_<Hero>_Body.mat, M_<Hero>_GearHair.mat)
│   │       ├── Lobby/        (T_<Hero>_Lobby_* 2K ASTC 4x4, M_<Hero>_Lobby_*.mat)
│   │       └── Prefabs/      (PF_Hero_<Hero>.prefab, PF_Hero_<Hero>_Skin_<ID>.prefab)
│   ├── Weapons/
│   │   └── <WeaponName>/     (Meshes/, Animations/, Textures/, Materials/, Prefabs/)
│   ├── Constructs/
│   │   └── <ConstructName>/  (Drones, Turrets, Mechs, Pets, Deployables)
│   ├── Environments/
│   │   └── <ArenaName>/      (Meshes/, TrimSheets/, Breakables/, Foliage/, Decals/, Minimap/)
│   ├── Vistas/
│   │   └── <ArenaName>/      (Ring 2/3 Meshes/, Textures/, Materials/, Prefabs/)
│   ├── VFX/
│   │   └── <Category>/       (Meshes/, Flipbooks/, Materials/, Prefabs/)
│   ├── Lobby/                (Stages/, Lighting/, PortraitRig/, Prefabs/)
│   └── Shared/               (Shaders/, Materials/, PhysicsMaterials/, Templates/)
└── Editor/
    ├── KalyeahAssetPostprocessor.cs
    ├── KalyeahCIValidator.cs
    ├── KalyeahHeroPrefabBuilder.cs
    ├── KalyeahShaderVariantStripper.cs
    ├── KalyeahLookdevRigBuilder.cs
    └── KalyeahMinimapBaker.cs
```

### 1.1 `VAL-01` Machine-Enforced Naming Regex Contract

All assets under `Assets/Art/` MUST match `VAL-01` (enforced both in Blender `kalyeah_qa_gate.py` and Unity `KalyeahCIValidator.cs`). No spaces, lowercase leading prefixes, or stray `.001` Blender suffixes are permitted:

| Asset Category | Strict `VAL-01` Regex Pattern | Valid Example |
| :--- | :--- | :--- |
| **Hero Skeletal Mesh** | `^SK_[A-Z][A-Za-z0-9]+_(Body\|GearHair)(_LOD[0-2])?\.fbx$` | `SK_Juno_Body_LOD0.fbx` |
| **Generic Animation Clip** | `^SK_[A-Z][A-Za-z0-9]+@[A-Z][A-Za-z0-9_]+\.fbx$` | `SK_Juno@Dash_Fwd.fbx` |
| **Weapon / Construct Mesh** | `^(SK\|SM)_(Wpn\|Con)_[A-Z][A-Za-z0-9_]+(_LOD[0-2])?\.fbx$` | `SK_Wpn_PulseRifle_LOD0.fbx` |
| **Environment / Vista Mesh** | `^SM_(Kit\|Env\|Vista\|Cover\|Fol\|VFX)_[A-Z][A-Za-z0-9_]+(_Breakable)?(_LOD[0-2])?\.fbx$` | `SM_Cover_Kiosk_Breakable.fbx` |
| **Texture Map** | `^T_[A-Z][A-Za-z0-9_]+_<MapType>\.(png\|tga\|exr)$` | `T_Juno_Body_MAES.png` |
| **Material** | `^M_[A-Z][A-Za-z0-9_]+\.mat$` | `M_Juno_GearHair.mat` |
| **Prefab / Variant** | `^PF_(Hero\|Wpn\|Con\|Env\|Cover\|VFX\|Vista)_[A-Z][A-Za-z0-9_]+\.prefab$` | `PF_Hero_Juno_Skin_Cyber.prefab` |
| **Convex Sub-Collider** | `^(UBX\|UCX\|USP)_[A-Za-z0-9_]+(_\d{2})?$` | `UBX_Wall_Door_Left_01` |
| **Audio Physics Material** | `^Surf_[A-Z][A-Za-z0-9]+\.(physicMaterial\|physicsMaterial)$` | `Surf_Concrete.physicsMaterial` |

*Allowed `<MapType>` enum in `VAL-01` Texture Regex:* `BaseColor|Normal|MAES|Mask|Emissive|Flipbook|VAT|Minimap|Portrait`.

---

## 2. Prefab Variant Contract & Multi-LOD Assembly (`KalyeahHeroPrefabBuilder.cs`)

### 2.1 Three-Tier Hero Prefab Variant Hierarchy

Never duplicate gameplay scripts, hitboxes, or `AnimatorController` state machines across heroes or skins. Lock every playable character to a 3-tier **Unity Prefab Variant** chain:

```mermaid
flowchart LR
    B["PF_Hero_Base.prefab\nCharacterController · Animator · RigBuilder\nHurtboxes · LODGroup · IK · Facial · Audio"] --> H["PF_Hero_Name.prefab\nArchetype Armature · AOC_Name\nSK_Body + SK_GearHair LOD0..2 · MagicaCloth"]
    H --> S["PF_Hero_Name_Skin_ID.prefab\nSkin Material / Cut-Seam Mesh Overrides\nRGBA Chroma Tint · Zero Logic Duplication"]
```

1. **`PF_Hero_Base.prefab`:** Contains all shared gameplay code (`CharacterController`, `Animator` pointing to Master `AC_Hero_Master.controller`, `RigBuilder`, `KalyeahGenericFootAndHandIK`, `KalyeahTurnInPlace`, `KalyeahFacialController`, `LODGroup`, hurtbox capsule skeleton, combat state controller, audio surface emitter).
2. **`PF_Hero_<Name>.prefab` (Variant of Base):** Assigns hero-specific `AnimatorOverrideController` (`AOC_<Name>`), canonical shared `Armature` (`55–75` deform bones, `62` standard), multi-LOD `SkinnedMeshRenderer`s (`SK_<Name>_Body_LOD0..2` and `SK_<Name>_GearHair_LOD0..2` all bound to the **exact same Armature**!), `Magica Cloth 2` leaf chains (`<= 12` LOD0 / `<= 6` LOD1 / `0` LOD2), and 7 VFX `socket_*` transforms.
3. **`PF_Hero_<Name>_Skin_<ID>.prefab` (Variant of Hero):** Overrides only skin-specific materials, RGBA Chroma tint values, or cut-seam modular meshes—inheriting 100% of animation clips, hitboxes, and gameplay balance patches automatically!

### 2.2 Automated Shared-Armature Multi-LOD Prefab Builder (`KalyeahHeroPrefabBuilder.cs`)

```csharp
#if UNITY_EDITOR
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace Kalyeah.Editor
{
    public static class KalyeahHeroPrefabBuilder
    {
        // Shared Armature LODGroup thresholds + SkinQuality + padded localBounds
        public static void AssembleHeroVariant(
            string heroName, GameObject basePrefab, GameObject lod0Fbx,
            GameObject lod1Fbx, GameObject lod2Fbx,
            AnimatorOverrideController overrideCtrl, string outPrefabPath)
        {
            GameObject root = (GameObject)PrefabUtility.InstantiatePrefab(basePrefab);
            root.name = $"PF_Hero_{heroName}";

            GameObject inst0 = (GameObject)PrefabUtility.InstantiatePrefab(lod0Fbx, root.transform);
            inst0.name = "RigRoot";
            var anim = root.GetComponent<Animator>();
            anim.runtimeAnimatorController = overrideCtrl;
            anim.cullingMode = AnimatorCullingMode.CullUpdateTransforms;

            // Build bone lookup table from the single shared LOD0 Armature
            var boneMap = new Dictionary<string, Transform>();
            foreach (Transform t in inst0.GetComponentsInChildren<Transform>(true))
                boneMap[t.name] = t;

            var lod0Smrs = ConfigureSmrTier(inst0, boneMap, SkinQuality.Bone4, true);
            var lod1Smrs = AttachLodMeshes(inst0.transform, lod1Fbx, boneMap, SkinQuality.Bone4, 1);
            var lod2Smrs = AttachLodMeshes(inst0.transform, lod2Fbx, boneMap, SkinQuality.Bone2, 2);

            var lg = root.GetComponent<LODGroup>() ?? root.AddComponent<LODGroup>();
            lg.SetLODs(new[]
            {
                new LOD(0.40f, lod0Smrs), // LOD0: 100% -> 40% screen height
                new LOD(0.15f, lod1Smrs), // LOD1:  40% -> 15% screen height
                new LOD(0.03f, lod2Smrs), // LOD2:  15% ->  3% screen height
            });
            lg.RecalculateBounds();

            PrefabUtility.SaveAsPrefabAsset(root, outPrefabPath);
            Object.DestroyImmediate(root);
        }

        private static Renderer[] ConfigureSmrTier(
            GameObject host, Dictionary<string, Transform> boneMap,
            SkinQuality quality, bool padBounds)
        {
            var smrs = host.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            foreach (var smr in smrs)
            {
                smr.quality = quality;
                smr.updateWhenOffscreen = false; // Never waste CPU recomputing bounds per frame!
                if (padBounds)
                {
                    Bounds b = smr.localBounds;
                    b.Expand(new Vector3(0.8f, 0.8f, 0.8f)); // +/-0.4m acrobatic dash/flip margin
                    smr.localBounds = b;
                }
                RebindBones(smr, boneMap);
            }
            return smrs;
        }

        private static Renderer[] AttachLodMeshes(
            Transform parent, GameObject lodFbx, Dictionary<string, Transform> boneMap,
            SkinQuality quality, int lodIdx)
        {
            var list = new List<Renderer>();
            if (lodFbx == null) return list.ToArray();
            foreach (var src in lodFbx.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var go = new GameObject($"{src.name}_LOD{lodIdx}");
                go.transform.SetParent(parent, false);
                var dst = go.AddComponent<SkinnedMeshRenderer>();
                dst.sharedMesh = src.sharedMesh;
                dst.sharedMaterials = src.sharedMaterials;
                dst.quality = quality;
                dst.updateWhenOffscreen = false;
                Bounds b = src.localBounds;
                b.Expand(new Vector3(0.8f, 0.8f, 0.8f));
                dst.localBounds = b;
                dst.rootBone = boneMap.TryGetValue(src.rootBone.name, out var rb) ? rb : parent;
                var bones = new Transform[src.bones.Length];
                for (int i = 0; i < bones.Length; i++)
                    bones[i] = boneMap.TryGetValue(src.bones[i].name, out var t) ? t : dst.rootBone;
                dst.bones = bones;
                list.Add(dst);
            }
            return list.ToArray();
        }

        private static void RebindBones(SkinnedMeshRenderer smr, Dictionary<string, Transform> map)
        {
            if (smr.rootBone != null && map.TryGetValue(smr.rootBone.name, out var rb))
                smr.rootBone = rb;
            var bones = smr.bones;
            for (int i = 0; i < bones.Length; i++)
                if (bones[i] != null && map.TryGetValue(bones[i].name, out var t))
                    bones[i] = t;
            smr.bones = bones;
        }
    }
}
#endif
```

---

## 3. Addressables SD/HD Lifecycle & `< 200 MB` Mobile Store Split

Kalyeah strictly enforces **Google Play `< 200 MB` AAB + Play Asset Delivery (PAD)** and **Apple App Store On-Demand Resources (ODR)** packaging, separating **Lobby `2K ASTC 4×4`** from **Gameplay `ASTC 5×5 / 6×6`** so 4 GB mobile devices never OOM during 6v6 matches:

| Addressables Group | Store Delivery Pack | Texture / ASTC Profile | Exact Load & Release Lifecycle |
| :--- | :---: | :--- | :--- |
| **`Core_Shared`** | Base Install (`< 200 MB` AAB/IPA) | UI `ASTC 4×4`, Shaders, PSO `GraphicsStateCollection`, `PF_Hero_Base`, core SFX | Loaded at boot; kept resident across session. |
| **`Hero_<ID>_Gameplay_HD`** | Fast-Follow (`PAD`) / `ODR` (`tier_hd`) | Flagship `6–8 GB`: `2K` Body / `1–2K` GearHair (`ASTC 4×4` N, `ASTC 5×5` Base/_MAES) | Loaded on match lock for the 12 active heroes; **`Addressables.Release()` at match end!** |
| **`Hero_<ID>_Gameplay_SD`** | Fast-Follow (`PAD`) / `ODR` (`tier_sd`) | Low/Mid `4 GB`: `1K` Body & GearHair (`ASTC 5×5` N, `ASTC 6×6` Base/_MAES) | Selected at boot if `SystemInfo.systemMemorySize < 5120`; released at match end! |
| **`Hero_<ID>_Lobby`** | On-Demand (`PAD`/`ODR`) | Dedicated **`2K ASTC 4×4`** Base/Normal/MAES + Lobby showcase BlendShape materials | Loaded **ONLY** in Hero Select / Locker / MVP screen. **MUST be `Release()`'d + unloaded BEFORE Arena load begins!** |
| **`Arena_<ID>_HD` / `_SD`** | Fast-Follow / On-Demand | `2048²` Master Trim Sheets (`HD`) or `1024²` (`SD`), Lightmaps, Probes, Vistas, Minimap | Loaded on match start; strictly released on return to Lobby. |

> [!IMPORTANT]
> **Zero Mid-Match GC / Unload Law:** Never call `Resources.UnloadUnusedAssets()` or `GC.Collect()` during active combat. Run the exact teardown sequence strictly behind the Post-Match Transition Screen: `Addressables.ReleaseInstance(hero)` → `Addressables.Release(groupHandle)` → `await Resources.UnloadUnusedAssets()` → `GC.Collect()`.

---

## 4. Unity VCS Hygiene (Git LFS, `.gitignore`, Perforce `p4 typemap`, `.meta` Safety)

### 4.1 `.gitattributes` (Git LFS + Exclusive File Locking)

```gitattributes
# Source code, shaders, JSON contracts & Unity YAML meta files (normalized LF)
*.cs     text eol=lf diff=csharp
*.hlsl   text eol=lf
*.shader text eol=lf
*.json   text eol=lf
*.yml    text eol=lf
*.yaml   text eol=lf
*.meta   text eol=lf

# Binary & unmergeable Unity scene/prefab assets tracked in Git LFS with exclusive lockable flag
*.fbx      filter=lfs diff=lfs merge=lfs -text lockable
*.blend    filter=lfs diff=lfs merge=lfs -text lockable
*.png      filter=lfs diff=lfs merge=lfs -text lockable
*.tga      filter=lfs diff=lfs merge=lfs -text lockable
*.exr      filter=lfs diff=lfs merge=lfs -text lockable
*.psd      filter=lfs diff=lfs merge=lfs -text lockable
*.wav      filter=lfs diff=lfs merge=lfs -text lockable
*.ogg      filter=lfs diff=lfs merge=lfs -text lockable
*.unity    filter=lfs diff=lfs merge=lfs -text lockable
*.prefab   filter=lfs diff=lfs merge=lfs -text lockable
*.asset    filter=lfs diff=lfs merge=lfs -text lockable
*.lighting filter=lfs diff=lfs merge=lfs -text lockable
*.cubemap  filter=lfs diff=lfs merge=lfs -text lockable
*.bytes    filter=lfs diff=lfs merge=lfs -text lockable
```

### 4.2 `.gitignore` (Unity + Blender Cleanliness)

```gitignore
/[Ll]ibrary/
/[Tt]emp/
/[Oo]bj/
/[Bb]uild/
/[Bb]uilds/
/[Ll]ogs/
/[Uu]ser[Ss]ettings/
/[Mm]emoryCaptures/
Assets/AssetStoreTools*
*.csproj
*.unityproj
*.sln
*.suo
*.tmp
*.user
*.pidb
*.booproj
*.svd
*.blend1
*.blend2
__pycache__/
*.pyc
.DS_Store
Thumbs.db
```

### 4.3 Perforce `p4 typemap` (Studios Using Helix Core)

```text
TypeMap:
    binary+l   //....fbx
    binary+l   //....blend
    binary+l   //....png
    binary+l   //....tga
    binary+l   //....exr
    binary+l   //....psd
    binary+l   //....wav
    binary+l   //....unity
    binary+l   //....prefab
    binary+l   //....asset
    binary+l   //....cubemap
    binary+wS2 //....lighting
    binary+wS2 //....navmesh
    text       //....cs
    text       //....shader
    text       //....hlsl
    text       //....json
    text       //....meta
```

### 4.4 Four Unbreakable `.meta` GUID Safety Rules

1. **Project Settings Lock:** Set `Version Control Mode = Visible Meta Files` and `Asset Serialization Mode = Force Text`.
2. **Atomic Move/Rename Law:** Never move, rename, or delete a file in Windows Explorer without moving its exact paired `<filename>.meta` atomically (prefer Unity Editor rename or `git mv` / `p4 move` on both files together).
3. **Never Copy-Paste `.meta` Files:** Duplicating a `.meta` file creates a duplicate GUID collision that silently corrupts prefab/material references across the entire project.
4. **CI Enforcement:** `KalyeahCIValidator.cs` fails any PR containing an orphaned `.meta`, a missing `.meta`, or a duplicate GUID inside `Assets/`.

---

## 5. Headless Unity CI Validation Gate (`KalyeahCIValidator.cs` + GitHub Actions)

### 5.1 Drop-In Headless Unity Validator (`Assets/Editor/KalyeahCIValidator.cs`)

Invoke headless from CI via:
`Unity -batchmode -nographics -quit -projectPath . -executeMethod Kalyeah.Editor.KalyeahCIValidator.RunHeadlessCI -logFile ci_unity.log`

```csharp
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Kalyeah.Editor
{
    public static class KalyeahCIValidator
    {
        private static readonly Regex ReHeroMesh = new(
            @"^SK_[A-Z][A-Za-z0-9]+_(Body|GearHair)(_LOD[0-2])?\.fbx$");
        private static readonly Regex ReAnimClip = new(
            @"^SK_[A-Z][A-Za-z0-9]+@[A-Z][A-Za-z0-9_]+\.fbx$");
        private static readonly Regex ReTexture = new(
            @"^T_[A-Z][A-Za-z0-9_]+_" +
            @"(BaseColor|Normal|MAES|Mask|Emissive|Flipbook|VAT|Minimap|Portrait)" +
            @"\.(png|tga|exr)$");

        [Serializable]
        private class CiReport
        {
            public string version = "4.0.0";
            public bool pass;
            public int errorCount;
            public List<string> errors = new();
        }

        public static void RunHeadlessCI()
        {
            var report = new CiReport();
            AuditMetaAndGuids("Assets/Art", report.errors);
            AuditModelsAndTextures("Assets/Art", report.errors);
            AuditHeroPrefabs("Assets/Art/Characters", report.errors);
            AuditMobileUrpRendererFeatures(report.errors);

            report.errorCount = report.errors.Count;
            report.pass = report.errorCount == 0;
            File.WriteAllText("ci_validation_report.json", JsonUtility.ToJson(report, true));

            if (!report.pass)
            {
                Debug.LogError($"[KalyeahCI] FAILED with {report.errorCount} error(s).");
                foreach (string e in report.errors) Debug.LogError($"  - {e}");
                EditorApplication.Exit(1);
            }
            Debug.Log("[KalyeahCI] PASSED (0 errors).");
            EditorApplication.Exit(0);
        }

        private static void AuditMetaAndGuids(string root, List<string> errors)
        {
            if (!Directory.Exists(root)) return;
            var guids = new Dictionary<string, string>();
            foreach (string meta in Directory.GetFiles(root, "*.meta", SearchOption.AllDirectories))
            {
                string target = meta.Substring(0, meta.Length - 5);
                if (!File.Exists(target) && !Directory.Exists(target))
                    errors.Add($"Orphan .meta file: {meta}");
                foreach (string line in File.ReadLines(meta))
                {
                    if (!line.StartsWith("guid: ")) continue;
                    string g = line.Substring(6).Trim();
                    if (guids.TryGetValue(g, out string prev))
                        errors.Add($"Duplicate GUID {g}: {prev} vs {meta}");
                    else guids[g] = meta;
                    break;
                }
            }
        }

        private static void AuditModelsAndTextures(string root, List<string> errors)
        {
            foreach (string guid in AssetDatabase.FindAssets("t:Model", new[] { root }))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                string file = Path.GetFileName(path);
                bool isHeroMesh = path.Contains("/Characters/") && path.Contains("/Meshes/");
                if (isHeroMesh && !ReHeroMesh.IsMatch(file))
                    errors.Add($"VAL-01 Hero mesh naming violation: {path}");
                if (path.Contains("/Animations/") && !ReAnimClip.IsMatch(file))
                    errors.Add($"VAL-01 Anim clip naming violation: {path}");

                var mi = AssetImporter.GetAtPath(path) as ModelImporter;
                if (mi != null && mi.isReadable)
                    errors.Add($"isReadable MUST be false on Model: {path}");
            }

            foreach (string guid in AssetDatabase.FindAssets("t:Texture2D", new[] { root }))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                string file = Path.GetFileName(path);
                if (!ReTexture.IsMatch(file))
                    errors.Add($"VAL-01 Texture naming violation: {path}");

                var ti = AssetImporter.GetAtPath(path) as TextureImporter;
                if (ti == null) continue;
                if (ti.isReadable)
                    errors.Add($"isReadable MUST be false on Texture: {path}");
                if (file.Contains("_MAES.") && ti.sRGBTexture)
                    errors.Add($"_MAESMap MUST set sRGB=false (linear): {path}");
                if (file.Contains("_Normal.") && ti.textureType != TextureImporterType.NormalMap)
                    errors.Add($"_Normal MUST set TextureType=NormalMap: {path}");
                if (path.Contains("/Lobby/"))
                {
                    var android = ti.GetPlatformTextureSettings("Android");
                    if (android.format != TextureImporterFormat.ASTC_4x4)
                        errors.Add($"Lobby texture MUST use ASTC_4x4: {path}");
                }
            }
        }

        private static void AuditHeroPrefabs(string root, List<string> errors)
        {
            if (!Directory.Exists(root)) return;
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", new[] { root }))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var go = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (go == null) continue;

                var lg = go.GetComponent<LODGroup>();
                if (lg == null || lg.lodCount < 2)
                {
                    errors.Add($"Hero prefab missing multi-LOD LODGroup: {path}");
                    continue;
                }
                var lod0 = lg.GetLODs()[0].renderers.OfType<SkinnedMeshRenderer>().ToArray();
                if (lod0.Length == 0 || lod0.Length > 2)
                    errors.Add($"Hero LOD0 SMR count must be 1..2 (got {lod0.Length}): {path}");

                int lod0Tris = 0;
                foreach (var smr in lod0)
                {
                    if (smr.sharedMesh != null) lod0Tris += smr.sharedMesh.triangles.Length / 3;
                    if (smr.bones.Length > 75)
                        errors.Add($"Hero LOD0 bone count {smr.bones.Length} > 75: {path}");
                    if (smr.updateWhenOffscreen)
                        errors.Add($"updateWhenOffscreen must be false: {path}");
                }
                if (lod0Tris > 24000)
                    errors.Add($"Hero LOD0 tris {lod0Tris} > 24000 flagship cap: {path}");

                // Ban non-convex MeshColliders on character/dynamic prefabs
                foreach (var mc in go.GetComponentsInChildren<MeshCollider>(true))
                    if (!mc.convex) errors.Add($"Non-convex MeshCollider banned on mobile: {path}");
            }
        }

        private static void AuditMobileUrpRendererFeatures(List<string> errors)
        {
            foreach (string guid in AssetDatabase.FindAssets("t:UniversalRendererData"))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var rd = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(path);
                if (rd == null) continue;
                foreach (var feat in rd.rendererFeatures)
                {
                    if (feat != null && feat.isActive && feat.GetType().Name.Contains("Decal"))
                        errors.Add($"URP DBuffer Decal RendererFeature BANNED on mobile TBDR: {path}");
                }
            }
        }
    }
}
#endif
```

### 5.2 GitHub Actions Pipeline (`.github/workflows/kalyeah-asset-ci.yml`)

```yaml
name: Kalyeah v4.0 Asset & Unity CI Gate

on:
  pull_request:
    paths:
      - "Assets/Art/**"
      - "Assets/Editor/**"
      - ".agents/skills/kalyeah-3d-pipeline/**"

jobs:
  blender-asset-qa:
    runs-on: self-hosted-blender-52
    steps:
      - uses: actions/checkout@v4
        with: { lfs: true }
      - name: Run Blender 5.2.2 LTS QA Gate on Changed FBX/Blend Assets
        shell: pwsh
        run: |
          $blender = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
          $changed = git diff --name-only origin/${{ github.base_ref }}...HEAD -- "Assets/Art/**/*.fbx"
          foreach ($f in $changed) {
            if (Test-Path $f) {
              # kalyeah_qa_gate.py audits the open scene, so import the FBX first.
              & $blender -b --factory-startup --python-exit-code 1 `
                --python-expr "import bpy; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=r'$f')" `
                -P ".agents\skills\kalyeah-3d-pipeline\scripts\kalyeah_qa_gate.py" -- `
                --out-json "qa_$([IO.Path]::GetFileNameWithoutExtension($f)).json"
            }
          }

  unity-headless-ci:
    needs: blender-asset-qa
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { lfs: true }
      - name: Run Headless Unity Asset & Prefab Validator
        uses: game-ci/unity-builder@v4
        env:
          UNITY_LICENSE: ${{ secrets.UNITY_LICENSE }}
        with:
          unityVersion: 6000.0.28f1
          buildMethod: Kalyeah.Editor.KalyeahCIValidator.RunHeadlessCI
          customParameters: "-nographics -quit"
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: kalyeah-ci-report
          path: ci_validation_report.json
```

---

## 6. Audio Surface `PhysicsMaterial` Registry, Minimap Baker & Reverb Zones

### 6.1 Footstep & Bullet-Impact Surface `PhysicsMaterial` Registry

Assign one canonical `PhysicsMaterial` from `Assets/Art/Shared/PhysicsMaterials/` to every playable floor, cover, and construct collider:

| `PhysicsMaterial` Asset | Wwise / FMOD Surface ID | Footstep / Impact Audio | Bullet Impact Decal & VFX |
| :--- | :---: | :--- | :--- |
| **`Surf_Concrete`** | `0` (Default) | Crisp hard heel tap / stone chip | Concrete crater card + grey dust puff |
| **`Surf_Wood`** | `1` | Hollow warm thud / timber splinter | Wood gouge card + warm splinter sparks |
| **`Surf_Metal`** | `2` | Sharp metallic clank / ricochet ping | Scorch dent card + bright spark cone |
| **`Surf_Puddle`** | `3` *(VC.B override)* | Wet splash / shallow water slap | Expanding water-ripple ring VFX (`0` decal) |
| **`Surf_Grass`** | `4` *(VC.R override)* | Soft turf rustle / muted dirt thud | Small soil puff (`0` persistent decal) |
| **`Surf_Cardboard`** | `5` | Dry papery crunch / light punch | Torn fiber crease + light paper flecks |

**Runtime Vertex-Color Puddle / Turf Query Without `isReadable = true`:**
Because `Kalyeah_Env_TriVertexBlend_URP.shader` paints puddles (`VC.B`) and grass/dirt (`VC.R`) onto a single non-readable floor mesh (`isReadable = false`), do **NOT** set `isReadable = true` just to query footstep splashes! Instead, bake a tiny **`128 × 128` 1-byte CPU Surface Lookup Grid** (`16 KB` RAM per arena!) in Editor from `VC.R/G/B`:
- At runtime on `AE_Footstep_L/R`, convert foot `(worldX, worldZ)` into grid cell `(gx, gz)`:
  - If `VC.B >= 0.45` → return **`Surf_Puddle`** immediately (splash SFX + ripple VFX).
  - Else if `VC.R >= 0.50` → return **`Surf_Grass`** (or arena secondary terrain tag).
  - Else → fall back to `raycastHit.collider.sharedMaterial` (`Surf_Concrete` / `Surf_Wood` / `Surf_Metal` / `Surf_Cardboard`).

### 6.2 Orthographic *VALORANT* Minimap / Radar Baker & World-Bounds Mapping

Every Ring-1 arena exports a razor-clean top-down tactical minimap (`T_<Arena>_Minimap.png`, `1024²`, `ASTC 4×4`, `MipMaps = OFF`) paired with an `ArenaMinimapBounds` `ScriptableObject`:
- **Bake Camera Setup (`KalyeahMinimapBaker.cs`):** Orthographic camera at `(CenterX, +60 m, CenterZ)`, Euler `(90°, 0°, 0°)`, `orthographicSize = ArenaHalfExtent`. Cull `VisualOnly`, `Debris`, `Vistas`, and `Foliage_Canopy` layers so rooftops/trees never obscure playable lanes; tint elevated `+4.0 m` decks `12%` brighter than ground floor and stamp crisp A-Site / Mid / B-Site callout glyphs.
- **Exact World-to-Minimap UV Formula:**
  - `u = saturate((worldPos.x - boundsMin.x) / (boundsMax.x - boundsMin.x))`
  - `v = saturate((worldPos.z - boundsMin.z) / (boundsMax.z - boundsMin.z))`
  - Enforce a strict square world bounding box (`boundsMax.x - boundsMin.x == boundsMax.z - boundsMin.z`) so player cones and ability AoE radius rings never stretch into ellipses!

### 6.3 Audio Reverb & Acoustic Portal Zones

- Author simple box `AudioReverbZone` / Wwise `AkRoom` volumes aligned strictly to the `4.0 m` grid using 4 standardized presets: **`Rev_OpenCourtyard`** (short crisp slapback), **`Rev_ConcreteCorridor`** (tight mid-band echo), **`Rev_TightAlley`** (narrow reflective walls), and **`Rev_MetalWarehouse`** (metallic high-end ring).
- Place lightweight **Acoustic Portal** trigger planes across every `SM_Kit_Wall_Door_4x4` and `SM_Kit_Wall_Arch_4x4` opening so gunshots, dashes, and enemy footsteps muffle cleanly through solid walls while staying within a **`<= 0.4 ms`** mobile CPU audio DSP budget.

---

## 7. Mobile GPU Profiling Gate SOP (Mandatory Pre-Milestone Sign-Off)

No Hero, Arena, or VFX pack enters release without passing all **4 Mobile Profiling Gates** on physical target hardware (never trust Unity Editor Game View FPS!):

| Gate | Profiling Tool | Target Hardware | Mandatory Pass Criteria |
| :---: | :--- | :--- | :--- |
| **1** | **Unity Frame Debugger** (SRP Batcher Audit) | Flagship + Mid Android | 12 heroes = `<= 24` SRP draw calls; **`0`** `"SRP Batcher: Not Compatible"` breaks; **`0`** `MaterialPropertyBlock` splits; Ring 2+3 vistas **`<= 16`** draw calls; total frame `120–300` draw calls. |
| **2** | **Unity Memory Profiler** (`.snap` Capture) | `4 GB` Mid + `6–8 GB` Flagship | `Hero_<ID>_Lobby` (`2K ASTC 4×4`) = **`0 MiB`** during match; `isReadable = false` on 100% of meshes/textures; total 6v6 match footprint **`<= 900 MB`** (`4 GB` tier) / **`<= 1.6 GB`** (`6–8 GB` tier). |
| **3** | **RenderDoc (Vulkan)** & **Xcode Metal Capture** | Adreno / Mali / Apple Silicon | Depth & MSAA attachments strictly **`Load=DontCare / Store=DontCare`** (`memoryless` on Metal / `TRANSIENT_ATTACHMENT` on Vulkan); **`0`** `_CameraDepthTexture` copy on Low/Mid; **`0`** DBuffer Decal passes; 6v6 Ult-clash overdraw **`<= 2–3×`**. |
| **4** | **15-Minute Thermal Soak** (Live 6v6 Combat Loop) | Reference Android & iOS phones | Zero thermal throttling below target FPS floor (**`60 FPS`** Mid / **`90–120 FPS`** Flagship); `P99` frame time `<= 18.5 ms` (`60 Hz`); skin temp `<= 42°C`; **`0`** runtime PSO shader-compile hitches. |

---

## 8. Three-Stage Production Handoff Checklists

### Stage 1: Blender Art → Unity Art Import Handoff
- `[ ]` Phase 0 `<asset>_contract.json` frozen & Gate 1.5 ortho turnaround signed off (`IoU >= 0.88`, `Hausdorff <= 3.5% H`).
- `[ ]` `kalyeah_qa_gate.py` (and `kalyeah_anim_qa.py` for clips) returns `"pass": true`, `error_count == 0`.
- `[ ]` Hero merged to `<= 2` SMRs (`SK_Hero_Body`, `SK_Hero_GearHair`), `55–75` deform bones, `<= 12` spring bones (`LOD0`), `<= 4` weights (`LOD0/1`), `<= 2` weights (`LOD2`), custom normals verified post-triangulation, and `240f` ROM poke-through report clean.
- `[ ]` Exported FBX + OpenGL `+Y` `_Normal`, sRGB `_BaseColor`, linear `_MAESMap` (`R=AO, G=Smoothness, B=Metallic, A=Emissive`), and `.events.json` sidecar dropped into exact `Assets/Art/<Category>/<Asset>/` paths matching `VAL-01`.

### Stage 2: Unity Art → Gameplay Engineering Handoff
- `[ ]` `KalyeahAssetPostprocessor.cs` ran cleanly: `isReadable = false`, Generic `Avatar`, exposed `socket_*`/`def_*`/`ik_*` transforms, `UBX_`/`UCX_` converted to real Colliders with stripped renderers, `UV1` lightmaps preserved on static kits.
- `[ ]` Prefab Variant (`PF_Hero_<Name>`) assembled via `KalyeahHeroPrefabBuilder.cs` with shared Armature `LOD0/1/2`, padded `localBounds`, `AnimatorOverrideController`, `Magica Cloth 2` colliders, and `Surf_*` `PhysicsMaterial` assigned.
- `[ ]` Textures split cleanly into `Hero_<ID>_Gameplay_HD/SD` and `Hero_<ID>_Lobby` (`2K ASTC 4×4`) Addressables groups; Arena Minimap baked + `128×128` puddle lookup grid generated.
- `[ ]` Headless `KalyeahCIValidator.cs` returns **0 errors** in PR check.

### Stage 3: Gameplay Engineering → Release / Profiling Sign-Off
- `[ ]` Generic `RigBuilder` Foot/Hand IK, Mesh-Space `Aim_Offset_9Pt`, `KalyeahTurnInPlace`, and **interrupt-safe `StateMachineBehaviour.OnStateExit`** Hitbox/Smear/UltGlow teardown verified under stun/cancel spam.
- `[ ]` Combat Shader States (CVD Ally/Enemy outlines, Hit-Flash, Cloak depth pre-pass, Death Dissolve swap, RSUV/24-material pool) and `GraphicsStateCollection` PSO warmup produce `0` runtime hitches.
- `[ ]` All 4 Mobile Profiling Gates (Frame Debugger SRP audit, Memory Profiler `.snap`, RenderDoc/Xcode TBDR Load/Store audit, 15-min Thermal Soak) signed off and archived.
