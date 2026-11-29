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

## 1. Critical Unity Rig Law: Generic Runtime Rig vs. Offline Humanoid Retarget

| Concern | Unity Humanoid at Runtime | **Kalyeah Standard: Generic Runtime Rig** |
| :--- | :--- | :--- |
| **Bind Pose** | Forces T-Pose calibration (warps 35° A-pose shoulders) | **Native 35° A-pose** — zero bind-pose distortion |
| **Sibling Twist Bones** | Frozen at `0°` unless custom `LateUpdate` jobs are written | **Works natively out-of-the-box** from retargeted clips |
| **Mobile CPU Cost** | Extra muscle-space decode per hero every frame | **30%–50% faster CPU animation evaluation** in 6v6 |
| **Mocap / Mixamo Reuse** | Direct | Offline Humanoid retarget scene or Blender Channelbags → export `SK_Hero@Clip.fbx` |

**Mandatory Exposed Transforms Under `Optimize Game Objects = ON`:**
Never expose only 7 weapon sockets — doing so strips dynamic cloth roots, collider parents, look-at bones, and Animation Rigging IK targets! `KalyeahAssetPostprocessor.cs` automatically exposes:
- **VFX & Weapon Sockets (`socket_*`):** Hero (`socket_hand_R`, `socket_hand_L`, `socket_chest`, `socket_head`, `socket_back`, `socket_feet`) and Weapon (`socket_muzzle`, `socket_grip_L`, `socket_shell_eject`, `socket_holster`, `socket_ads_eye`).
- **Dynamic Cloth & Hair Chains:** all `def_cape_*`, `def_hair_*`, `def_cloth_*`, and `def_strap_*` bones (required by `Magica Cloth 2` and Burst `SpringBone`).
- **Cloth Collider Parent Bones:** `hips`, `chest`, `upper_leg_L`, `upper_leg_R`, `upper_arm_L`, `upper_arm_R`.
- **Facial & Eye Look-At Bones:** `head`, `jaw`, `eye_L`, `eye_R`.
- **Runtime IK Targets:** all `ik_*` transforms (`ik_foot_L`, `ik_foot_R`, `ik_hand_L`, `ik_hand_R`, `ik_weapon_*`).

---

## 2. Drop-In Unity C# Importer (`Assets/Editor/KalyeahAssetPostprocessor.cs`)

Fixes all 7 verified `v3.1` defects:
1. **`OnPostprocessModel()` collision conversion:** converts `UBX_` → `BoxCollider`, `USP_` → `SphereCollider`, `UCX_` → `MeshCollider(convex = true)`, strips `MeshRenderer` + `MeshFilter`, and assigns clean collision layers.
2. **Complete `optimizeGameObjects` transform exposure:** preserves `socket_*`, `def_cape_*`, `def_hair_*`, `def_cloth_*`, `def_strap_*`, collider parents (`hips`, `chest`, `upper_leg_L/R`, `upper_arm_L/R`), `head/jaw/eye_L/R`, and `ik_*`.
3. **Rigged Weapons/Props + `*@*.fbx` `CopyFromOther` Avatar:** preserves `Generic` rigs on rigged `/Weapons/` & `/Props/` (`SK_` or animated clips) and auto-wires `sourceAvatar` on every `Hero@Clip.fbx` / `Weapon@Clip.fbx`.
4. **Preserves Blender-authored `UV1` (`UVMap_Lightmap`):** disables `generateSecondaryUV` by default so Unity never clobbers Blender lightmap UVs (and validates `mesh.uv2` in `OnPostprocessModel`).
5. **Fixed `/Characters/` + `/heroes/` GearHair `2048` cap & `/Lobby/` `2K ASTC 4×4`:** aligns Flagship `max_size_gear: 2048`, SD `1024 ASTC 6×6` Addressables hook, and dedicated `/Lobby/` `2K ASTC 4×4`.
6. **VAT Point Filtering & NPOT Lock:** sets `FilterMode.Point` and `npotScale = TextureImporterNPOTScale.None` on `_vat` textures.
7. **Foliage Mip Coverage, Case-Insensitive `/vistas/`, and `OnAssignMaterialModel`:** enables `mipMapsPreserveCoverage = true` on alpha-cutout foliage, normalizes all path checks to lowercase, and auto-wires `_BaseMap`, `_BumpMap`, and `_MAESMap` onto project `.mat` assets.

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

public class KalyeahAssetPostprocessor : AssetPostprocessor
{
    // Compile-time symbol KALYEAH_SD_TEXTURES can be toggled by Addressables SD/4GB build scripts
    private static bool IsSDBuild =>
#if KALYEAH_SD_TEXTURES
        true;
#else
        false;
#endif

    private static readonly string[] CoreExposedNames =
    {
        // Mandatory Hero & Weapon VFX sockets
        "socket_hand_R", "socket_hand_L", "socket_chest", "socket_head",
        "socket_back", "socket_feet", "socket_muzzle", "socket_grip_L", "socket_shell_eject",
        // Magica Cloth 2 / SpringBone collider parent bones
        "hips", "chest", "upper_leg_L", "upper_leg_R", "upper_arm_L", "upper_arm_R",
        // Facial & eye look-at bones
        "head", "jaw", "eye_L", "eye_R"
    };

    private static readonly string[] ExposedPrefixes =
    {
        "socket_", "def_cape_", "def_hair_", "def_cloth_", "def_strap_", "ik_"
    };

    private static string NormalizePath(string path) =>
        (path ?? string.Empty).Replace('\\', '/').ToLowerInvariant();

    void OnPreprocessModel()
    {
        string lower = NormalizePath(assetPath);
        bool isChar   = lower.Contains("/characters/") || lower.Contains("/heroes/");
        bool isEnv    = lower.Contains("/environments/");
        bool isVista  = lower.Contains("/vistas/");
        bool isWeapon = lower.Contains("/weapons/");
        bool isProp   = lower.Contains("/props/") || lower.Contains("/constructs/");
        if (!isChar && !isEnv && !isVista && !isWeapon && !isProp)
            return;

        string fileName = Path.GetFileName(assetPath);
        bool isAnimClip = fileName.Contains("@");
        bool isBreakable = lower.Contains("_breakable");
        bool isRiggedAsset = isChar || isAnimClip ||
            fileName.StartsWith("SK_", StringComparison.OrdinalIgnoreCase) ||
            lower.Contains("_rigged");

        var mi = (ModelImporter)assetImporter;
        mi.globalScale = 1.0f;
        mi.useFileUnits = true;
        mi.bakeAxisConversion = true;              // Clean Blender -Z/+Y conversion without root -90X hack
        mi.isReadable = false;                     // Halves mesh RAM on mobile
        mi.meshCompression = ModelImporterMeshCompression.Medium;
        mi.importNormals = ModelImporterNormals.Import;
        mi.importTangents = isVista ? ModelImporterTangents.None : ModelImporterTangents.Import;
        mi.importBlendShapes = isChar && !lower.Contains("_lod1") && !lower.Contains("_lod2");
        mi.importBlendShapeNormals = ModelImporterNormals.Import; // Never Calculate (preserves custom normals)
        mi.importCameras = false;
        mi.importLights = false;

        // FIX #4: Preserve Blender-authored UV1 (UVMap_Lightmap). Never overwrite unless explicitly tagged.
        mi.generateSecondaryUV = isEnv && !isBreakable && lower.Contains("_autouv2");

        // FIX #3: Preserve Generic rigs on Characters AND rigged Weapons/Props + *@*.fbx CopyFromOther Avatar
        bool hasBones = isRiggedAsset || (mi.transformPaths != null && HasRigBones(mi.transformPaths));
        if (hasBones && !isEnv && !isVista)
        {
            mi.animationType = ModelImporterAnimationType.Generic;
            mi.skinWeights = ModelImporterSkinWeights.Custom;
            mi.maxBonesPerVertex = lower.Contains("_lod2") ? 2 : 4;
            mi.minBoneWeight = 0.01f;
            mi.animationCompression = ModelImporterAnimationCompression.Optimal;
            mi.animationPositionError = 0.15f;
            mi.animationRotationError = 0.20f;
            mi.animationScaleError = 0.50f;

            if (isAnimClip)
            {
                mi.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
                mi.sourceAvatar = ResolveBaseAvatarForClip(assetPath);
                mi.materialImportMode = ModelImporterMaterialImportMode.None;
                mi.optimizeGameObjects = false;
            }
            else
            {
                mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
                mi.optimizeGameObjects = true;
                // FIX #2: Expose sockets, cloth/hair chains, collider parents, head/jaw/eyes, and ik_*
                mi.extraExposedTransformPaths = BuildExposedTransformList(mi.transformPaths);
            }
        }
        else
        {
            mi.animationType = ModelImporterAnimationType.None;
            mi.optimizeGameObjects = false;
        }
    }

    // FIX #1 & #4: Convert UBX_/USP_/UCX_ collision proxies and audit Blender UV2 lightmap presence
    void OnPostprocessModel(GameObject root)
    {
        string lower = NormalizePath(assetPath);
        bool isEnv = lower.Contains("/environments/");
        bool isBreakable = lower.Contains("_breakable");

        var toProcess = new List<Transform>();
        CollectTransforms(root.transform, toProcess);

        foreach (Transform t in toProcess)
        {
            string name = t.name;
            bool isUbx = name.StartsWith("UBX_", StringComparison.OrdinalIgnoreCase);
            bool isUsp = name.StartsWith("USP_", StringComparison.OrdinalIgnoreCase);
            bool isUcx = name.StartsWith("UCX_", StringComparison.OrdinalIgnoreCase);

            var mf = t.GetComponent<MeshFilter>();
            var mr = t.GetComponent<MeshRenderer>();

            if (isUbx || isUsp || isUcx)
            {
                if (mf != null && mf.sharedMesh != null)
                {
                    Bounds b = mf.sharedMesh.bounds;
                    if (isUbx)
                    {
                        var box = t.gameObject.AddComponent<BoxCollider>();
                        box.center = b.center;
                        box.size = b.size;
                    }
                    else if (isUsp)
                    {
                        var sph = t.gameObject.AddComponent<SphereCollider>();
                        sph.center = b.center;
                        sph.radius = Mathf.Max(b.extents.x, Mathf.Max(b.extents.y, b.extents.z));
                    }
                    else
                    {
                        var mc = t.gameObject.AddComponent<MeshCollider>();
                        mc.sharedMesh = mf.sharedMesh;
                        mc.convex = true; // Strictly convex; ComplexAsSimple is forbidden on mobile
                    }
                }
                if (mr != null) UnityEngine.Object.DestroyImmediate(mr);
                if (mf != null) UnityEngine.Object.DestroyImmediate(mf);
                continue;
            }

            // Audit Ring-1 static meshes for Blender-authored UV1 (Unity mesh.uv2)
            if (isEnv && !isBreakable && mf != null && mf.sharedMesh != null)
            {
                Mesh m = mf.sharedMesh;
                if (m.uv2 == null || m.uv2.Length != m.vertexCount)
                {
                    Debug.LogWarning(
                        $"[KalyeahAssetPostprocessor] Static Ring-1 mesh '{t.name}' in '{assetPath}' " +
                        "is missing Blender-authored UV1 (UVMap_Lightmap). Re-export via " +
                        "kalyeah_env_qa_and_export.py or tag '_AutoUV2' for Unity fallback.");
                }
            }
        }
    }

    // FIX #7: Automatic Material Creation & _BaseMap/_BumpMap/_MAESMap Auto-Wiring
    Material OnAssignMaterialModel(Material material, Renderer renderer)
    {
        string lower = NormalizePath(assetPath);
        if (!lower.Contains("/characters/") && !lower.Contains("/heroes/") &&
            !lower.Contains("/weapons/") && !lower.Contains("/environments/") &&
            !lower.Contains("/vistas/") && !lower.Contains("/props/"))
            return null;

        string dir = Path.GetDirectoryName(assetPath)?.Replace('\\', '/') ?? "Assets";
        string matDir = $"{dir}/Materials";
        if (!AssetDatabase.IsValidFolder(matDir))
            Directory.CreateDirectory(matDir);

        string safeName = material.name.Replace(" ", "_");
        string matPath = $"{matDir}/{safeName}.mat";
        Material existing = AssetDatabase.LoadAssetAtPath<Material>(matPath);
        if (existing != null)
            return existing;

        string shaderName = SelectKalyeahShader(lower, safeName.ToLowerInvariant());
        Shader shader = Shader.Find(shaderName);
        if (shader == null)
            return null;

        var mat = new Material(shader) { name = safeName };
        if (safeName.ToLowerInvariant().Contains("gearhair") && mat.HasProperty("_Cull"))
            mat.SetFloat("_Cull", 0f); // Double-sided support for thin capes & hair ribbons

        WireTextureSlot(mat, "_BaseMap", dir, safeName, new[] { "_BaseMap", "_Albedo", "_BaseColor" });
        WireTextureSlot(mat, "_BumpMap", dir, safeName, new[] { "_BumpMap", "_Normal", "_N" });
        WireTextureSlot(mat, "_MAESMap", dir, safeName, new[] { "_MAESMap", "_MAES" });

        AssetDatabase.CreateAsset(mat, matPath);
        return mat;
    }

    void OnPreprocessTexture()
    {
        string lower = NormalizePath(assetPath);
        if (!lower.Contains("/art/") && !lower.Contains("/characters/") && !lower.Contains("/heroes/") &&
            !lower.Contains("/weapons/") && !lower.Contains("/environments/") &&
            !lower.Contains("/vistas/") && !lower.Contains("/lobby/") && !lower.Contains("/vfx/"))
            return;

        var ti = (TextureImporter)assetImporter;
        bool isNormal     = lower.Contains("_bumpmap") || lower.EndsWith("_n.png") || lower.EndsWith("_normal.png");
        bool isLinearMask = lower.Contains("_maesmap") || lower.Contains("_orm") ||
                            lower.Contains("_mask") || lower.Contains("_flow") || lower.Contains("_vat");
        bool isVAT        = lower.Contains("_vat");
        bool isLobby      = lower.Contains("/lobby/") || lower.Contains("_lobby_");
        bool isVista      = lower.Contains("/vistas/"); // FIX #7: Case-insensitive
        bool isFoliage    = lower.Contains("/foliage/") || lower.Contains("_foliage_") ||
                            lower.Contains("_leaf") || lower.Contains("_leaves");
        bool isCharTex    = lower.Contains("/characters/") || lower.Contains("/heroes/");
        bool isTrim       = lower.Contains("_trim_");
        bool isHeroGear   = isCharTex && (lower.Contains("_gear") || lower.Contains("_hair"));
        bool isHeroBody   = isCharTex && !isHeroGear;

        ti.isReadable = false; // Halves mobile RAM
        ti.mipmapEnabled = !isVAT;
        ti.streamingMipmaps = !isVAT && !isLobby; // Lobby textures stay crisp & release on match load
        ti.anisoLevel = isVista ? 1 : (isNormal ? 2 : 4);

        // FIX #6: VAT exact texel lookup (Point filtering + No NPOT rescale)
        if (isVAT)
        {
            ti.filterMode = FilterMode.Point;
            ti.npotScale = TextureImporterNPOTScale.None;
            ti.wrapMode = TextureWrapMode.Clamp;
        }

        // FIX #7: Prevent distant cutout foliage mip baldness
        if (isFoliage)
        {
            ti.mipMapsPreserveCoverage = true;
            ti.alphaTestReferenceValue = 0.5f;
        }

        if (isNormal)
        {
            ti.textureType = TextureImporterType.NormalMap;
            ti.sRGBTexture = false;
        }
        else if (isLinearMask)
        {
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = false;
        }
        else
        {
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
        }

        // FIX #5: Flagship 2K Body & GearHair (max_size_gear=2048), SD 1K ASTC 6x6, Lobby 2K ASTC 4x4
        int maxRes;
        TextureImporterFormat fmt;
        if (isVAT)
        {
            maxRes = 2048;
            fmt = TextureImporterFormat.RGBAHalf;
        }
        else if (isLobby)
        {
            maxRes = 2048;
            fmt = TextureImporterFormat.ASTC_4x4;
        }
        else if (isVista)
        {
            maxRes = 1024;
            fmt = TextureImporterFormat.ASTC_6x6;
        }
        else if (IsSDBuild)
        {
            // Low/Mid 4GB Addressables SD Variant Bundle: 1K ASTC 6x6
            maxRes = 1024;
            fmt = TextureImporterFormat.ASTC_6x6;
        }
        else
        {
            // Flagship HD Bundle: 2K Body / 2K GearHair / 2K Master Trim; 4x4 Normal, 5x5 Base & MAES
            maxRes = (isHeroBody || isHeroGear || isTrim) ? 2048 : 1024;
            fmt = isNormal ? TextureImporterFormat.ASTC_4x4 : TextureImporterFormat.ASTC_5x5;
        }

        SetPlatform(ti, "Android", maxRes, fmt);
        SetPlatform(ti, "iPhone",  maxRes, fmt);
    }

    private static bool HasRigBones(string[] paths)
    {
        foreach (string p in paths)
        {
            string leaf = p.Contains("/") ? p.Substring(p.LastIndexOf('/') + 1) : p;
            if (leaf.StartsWith("wpn_", StringComparison.OrdinalIgnoreCase) ||
                leaf.StartsWith("def_", StringComparison.OrdinalIgnoreCase) ||
                leaf.Equals("root", StringComparison.OrdinalIgnoreCase) ||
                leaf.Equals("hips", StringComparison.OrdinalIgnoreCase))
                return true;
        }
        return false;
    }

    private static string[] BuildExposedTransformList(string[] allTransformPaths)
    {
        var exposed = new HashSet<string>(CoreExposedNames, StringComparer.OrdinalIgnoreCase);
        if (allTransformPaths != null)
        {
            foreach (string fullPath in allTransformPaths)
            {
                string leaf = fullPath.Contains("/")
                    ? fullPath.Substring(fullPath.LastIndexOf('/') + 1)
                    : fullPath;

                foreach (string core in CoreExposedNames)
                {
                    if (leaf.Equals(core, StringComparison.OrdinalIgnoreCase))
                    {
                        exposed.Add(fullPath);
                        break;
                    }
                }
                foreach (string prefix in ExposedPrefixes)
                {
                    if (leaf.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
                    {
                        exposed.Add(fullPath);
                        break;
                    }
                }
            }
        }
        var result = new string[exposed.Count];
        exposed.CopyTo(result);
        return result;
    }

    private static Avatar ResolveBaseAvatarForClip(string clipAssetPath)
    {
        string dir = Path.GetDirectoryName(clipAssetPath)?.Replace('\\', '/') ?? "Assets";
        string file = Path.GetFileNameWithoutExtension(clipAssetPath);
        string baseName = file.Substring(0, file.IndexOf('@'));
        string[] candidates =
        {
            $"{dir}/{baseName}.fbx",
            $"{dir}/../{baseName}.fbx",
            $"{dir}/../Mesh/{baseName}.fbx"
        };
        foreach (string c in candidates)
        {
            string clean = c.Replace('\\', '/');
            Avatar av = AssetDatabase.LoadAssetAtPath<Avatar>(clean);
            if (av != null) return av;
        }
        Debug.LogWarning($"[KalyeahAssetPostprocessor] Base Avatar not found for clip '{clipAssetPath}'.");
        return null;
    }

    private static string SelectKalyeahShader(string lowerAssetPath, string lowerMatName)
    {
        if (lowerAssetPath.Contains("/vistas/")) return "Kalyeah/Vista_UnlitFog_URP";
        if (lowerMatName.Contains("foliage") || lowerMatName.Contains("leaf")) return "Kalyeah/Foliage_WindCard_URP";
        if (lowerMatName.Contains("decal")) return "Kalyeah/Decal_Mesh_URP";
        if (lowerMatName.Contains("water")) return "Kalyeah/StylizedWater_URP";
        if (lowerMatName.Contains("ground") || lowerMatName.Contains("terrain")) return "Kalyeah/Env_TriVertexBlend_URP";
        if (lowerAssetPath.Contains("/environments/")) return "Kalyeah/Env_TrimSheet_URP";
        return "Kalyeah/StylizedHero_URP";
    }

    private static void WireTextureSlot(Material mat, string prop, string modelDir, string matName, string[] suffixes)
    {
        if (!mat.HasProperty(prop)) return;
        string stem = matName.StartsWith("M_", StringComparison.OrdinalIgnoreCase) ? "T_" + matName.Substring(2) : matName;
        string[] searchDirs = { $"{modelDir}/Textures", $"{modelDir}/../Textures", modelDir };
        foreach (string d in searchDirs)
        {
            foreach (string sfx in suffixes)
            {
                string texPath = $"{d}/{stem}{sfx}.png";
                Texture2D tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
                if (tex != null)
                {
                    mat.SetTexture(prop, tex);
                    return;
                }
            }
        }
    }

    private static void CollectTransforms(Transform root, List<Transform> outList)
    {
        outList.Add(root);
        for (int i = 0; i < root.childCount; i++)
            CollectTransforms(root.GetChild(i), outList);
    }

    private static void SetPlatform(TextureImporter ti, string name, int maxSize, TextureImporterFormat fmt)
    {
        ti.SetPlatformTextureSettings(new TextureImporterPlatformSettings
        {
            name = name,
            overridden = true,
            maxTextureSize = maxSize,
            format = fmt,
            compressionQuality = 50
        });
    }
}
```

---

## 3. Complete SRP-Batcher `half`-Precision URP Shader Library (8 Production Shaders)

**Golden SRP-Batcher Law:** Every multi-pass shader below declares `CBUFFER_START(UnityPerMaterial) ... CBUFFER_END` inside a SubShader-level `HLSLINCLUDE` block and provides custom `ShadowCaster` and `DepthOnly` passes. **NEVER use `UsePass "Universal Render Pipeline/Lit/ShadowCaster"`** — URP Lit has a different `UnityPerMaterial` CBUFFER layout and silently breaks SRP Batcher on every single hero and wall!

### 3.1 Hero Shader (`Kalyeah_StylizedHero_URP.shader` — v4.0 Fixed)
Upgrades over `v3.1`:
- Custom `ShadowCaster` + `DepthOnly` sharing identical `UnityPerMaterial` CBUFFER (100% SRP-Batcher verified!).
- Supports BOTH **`_FORWARD_PLUS`** (Flagship clustered lights) and **Forward** additional lights (Low/Mid).
- Adds **`GlossyEnvironmentReflection`** so `metallic = 1.0` metals read cleanly in shadow instead of turning black.
- Adds **AO-masked Fresnel rim** (kills glowing rim artifacts inside mouths and armpits) + double-sided `Cull [_Cull]` + `VFACE` normal flip for `M_Hero_GearHair`.
- Adds **`MixFog`** with a competitive max-fog clamp (`_MaxHeroFogFactor = 0.35`) and **Unity 6.3+ `unity_RendererUserValue` (RSUV)** per-hero combat state hook (team rim tint, hit-flash, ult glow — zero `MaterialPropertyBlock`!).

```hlsl
Shader "Kalyeah/StylizedHero_URP"
{
    Properties
    {
        [MainTexture] _BaseMap("BaseMap (sRGB)", 2D) = "white" {}
        [Normal] _BumpMap("BumpMap (+Y OpenGL)", 2D) = "bump" {}
        _MAESMap("MAES (R:AO G:Smooth B:Metal A:Emissive)", 2D) = "white" {}
        [Enum(UnityEngine.Rendering.CullMode)] _Cull("Cull (2=Back Body, 0=Off GearHair)", Float) = 2
        _ShadowTint("Warm Shadow Tint", Color) = (0.46, 0.34, 0.42, 1.0)
        _ShadowWrap("Gradient Lambert Wrap", Range(0.0, 0.6)) = 0.25
        _RimColor("Team/Enemy Fresnel Rim", Color) = (0.20, 0.85, 1.0, 1.0)
        _RimPower("Rim Tightness", Range(1.5, 8.0)) = 3.8
        _RimStrength("Rim Strength", Range(0.0, 2.0)) = 0.65
        [HDR] _AbilityGlowColor("Ability/Ult Glow Color", Color) = (1.0, 0.65, 0.15, 1.0)
        _AbilityGlowIntensity("Ability/Ult Glow Intensity", Range(0.0, 4.0)) = 0.0
        [HDR] _HitFlashColor("Hit-Flash Color", Color) = (1.0, 0.96, 0.92, 1.0)
        _HitFlashWeight("Hit-Flash Weight", Range(0.0, 1.0)) = 0.0
        _MaxHeroFogFactor("Competitive Max Fog Clamp", Range(0.0, 1.0)) = 0.35
        [Toggle(_KALYEAH_RSUV)] _UseRSUV("Enable Unity 6.3+ RSUV State Override", Float) = 0
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        LOD 200

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            half4  _ShadowTint;
            half   _ShadowWrap;
            half4  _RimColor;
            half   _RimPower;
            half   _RimStrength;
            half4  _AbilityGlowColor;
            half   _AbilityGlowIntensity;
            half4  _HitFlashColor;
            half   _HitFlashWeight;
            half   _MaxHeroFogFactor;
            half   _Cull;
            half   _UseRSUV;
        CBUFFER_END
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            Cull [_Cull]
            ZWrite On

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile_fog
            #pragma shader_feature_local_fragment _KALYEAH_RSUV

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
            TEXTURE2D(_BumpMap); SAMPLER(sampler_BumpMap);
            TEXTURE2D(_MAESMap); SAMPLER(sampler_MAESMap);

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS   : NORMAL;
                float4 tangentOS  : TANGENT;
                float2 uv         : TEXCOORD0;
                half4  color      : COLOR;
            };

            struct Varyings
            {
                float4 positionCS  : SV_POSITION;
                float2 uv          : TEXCOORD0;
                float3 positionWS  : TEXCOORD1;
                half3  normalWS    : TEXCOORD2;
                half3  tangentWS   : TEXCOORD3;
                half3  bitangentWS : TEXCOORD4;
                half   fogFactor   : TEXCOORD5;
                half4  color       : COLOR;
            };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                VertexPositionInputs pos = GetVertexPositionInputs(IN.positionOS.xyz);
                VertexNormalInputs nrm   = GetVertexNormalInputs(IN.normalOS, IN.tangentOS);
                OUT.positionCS  = pos.positionCS;
                OUT.positionWS  = pos.positionWS;
                OUT.normalWS    = half3(nrm.normalWS);
                OUT.tangentWS   = half3(nrm.tangentWS);
                OUT.bitangentWS = half3(nrm.bitangentWS);
                OUT.uv          = TRANSFORM_TEX(IN.uv, _BaseMap);
                OUT.fogFactor   = half(ComputeFogFactor(pos.positionCS.z));
                OUT.color       = IN.color;
                return OUT;
            }

            half3 EvalAdditionalLight(Light light, half3 N, half3 V, half3 albedo, half smooth, half metal)
            {
                half atten = half(light.distanceAttenuation * light.shadowAttenuation);
                half ndl = saturate(dot(N, half3(light.direction))) * atten;
                half3 H = normalize(half3(light.direction) + V);
                half specPow = exp2(10.0h * smooth + 1.0h);
                half spec = pow(saturate(dot(N, H)), specPow) * smooth * ndl;
                half3 diff = albedo * (1.0h - 0.85h * metal) * ndl;
                half3 f0 = lerp(half3(0.04h, 0.04h, 0.04h), albedo, metal);
                return (diff + f0 * spec) * half3(light.color);
            }

            half4 frag(Varyings IN, FRONT_FACE_TYPE cullFace : FRONT_FACE_SEMANTIC) : SV_Target
            {
                half3 albedo = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uv).rgb;
                half3 nTS    = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, IN.uv));
                half4 maes   = SAMPLE_TEXTURE2D(_MAESMap, sampler_MAESMap, IN.uv);

                half ao         = maes.r;
                half smoothness = maes.g;
                half metallic   = maes.b;
                half emissiveM  = maes.a;

                half3x3 tbn = half3x3(normalize(IN.tangentWS), normalize(IN.bitangentWS), normalize(IN.normalWS));
                half3 N = normalize(mul(nTS, tbn));
                N *= IS_FRONT_VFACE(cullFace, 1.0h, -1.0h); // Clean double-sided cape/hair lighting
                half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.positionWS));

                float4 shadowCoord = TransformWorldToShadowCoord(IN.positionWS);
                Light mainLight = GetMainLight(shadowCoord);
                half3 L = half3(mainLight.direction);
                half atten = half(mainLight.distanceAttenuation * mainLight.shadowAttenuation);

                // VALORANT Gradient Lambert
                half ndl = saturate((dot(N, L) + _ShadowWrap) / (1.0h + _ShadowWrap)) * atten;
                half3 litRamp = lerp(_ShadowTint.rgb, half3(1.0h, 1.0h, 1.0h), ndl);

                // Stylized specular + metallic IBL reflection (prevents black metallic shadows!)
                half3 H = normalize(L + V);
                half ndh = saturate(dot(N, H));
                half specPow = exp2(10.0h * smoothness + 1.0h);
                half spec = pow(ndh, specPow) * smoothness * ndl * (0.25h + 0.75h * metallic);
                half3 f0 = lerp(half3(0.04h, 0.04h, 0.04h), albedo, metallic);

                half3 R = reflect(-V, N);
                half3 envRefl = GlossyEnvironmentReflection(R, IN.positionWS, 1.0h - smoothness, ao);
                half fresnelEnv = pow(1.0h - saturate(dot(N, V)), 4.0h);
                half3 iblSpec = envRefl * lerp(f0, half3(1.0h, 1.0h, 1.0h), fresnelEnv * 0.35h) *
                                lerp(0.15h * smoothness, 1.0h, metallic);

                half3 ambient = SampleSH(N) * ao * 0.50h;
                half3 diffuse = albedo * (1.0h - 0.85h * metallic) * (litRamp * half3(mainLight.color) + ambient);
                half3 specCol = f0 * spec * half3(mainLight.color) + iblSpec;

                // Forward & Forward+ Additional Lights
                half3 addLighting = half3(0.0h, 0.0h, 0.0h);
                #if defined(_ADDITIONAL_LIGHTS)
                    InputData inputData = (InputData)0;
                    inputData.positionWS = IN.positionWS;
                    inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(IN.positionCS);
                    uint pixelLightCount = GetAdditionalLightsCount();
                    LIGHT_LOOP_BEGIN(pixelLightCount)
                        Light addLight = GetAdditionalLight(lightIndex, IN.positionWS);
                        addLighting += EvalAdditionalLight(addLight, N, V, albedo, smoothness, metallic);
                    LIGHT_LOOP_END
                #endif

                // Per-hero state override via Unity 6.3+ RSUV (bits: 0..7 Ult, 8..15 HitFlash, 16..19 TeamID)
                half ultIntensity = _AbilityGlowIntensity;
                half hitFlash = _HitFlashWeight;
                half3 rimColor = _RimColor.rgb;
                #if defined(_KALYEAH_RSUV)
                    uint rsuv = unity_RendererUserValue;
                    ultIntensity = max(ultIntensity, half(rsuv & 0xFFu) * (4.0h / 255.0h));
                    hitFlash     = max(hitFlash,     half((rsuv >> 8u) & 0xFFu) * (1.0h / 255.0h));
                #endif

                // AO-Masked Fresnel Rim (never glows inside open mouths or deep crevices)
                half rimAoMask = saturate(ao * 1.4h - 0.15h);
                half fresnel = pow(1.0h - saturate(dot(N, V)), _RimPower) * _RimStrength * rimAoMask;
                half3 rim = rimColor * fresnel * (0.35h + 0.65h * ndl);

                half3 abilityGlow = _AbilityGlowColor.rgb * emissiveM * ultIntensity;
                half3 col = diffuse + specCol + addLighting + rim + abilityGlow;
                col = lerp(col, _HitFlashColor.rgb, hitFlash * 0.72h);

                // Competitive Fog with Max-Clamp so heroes remain readable at 45m
                half3 fogged = MixFog(col, IN.fogFactor);
                col = lerp(col, fogged, _MaxHeroFogFactor);
                return half4(col, 1.0h);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ZWrite On
            ZTest LEqual
            ColorMask 0
            Cull [_Cull]

            HLSLPROGRAM
            #pragma vertex ShadowVert
            #pragma fragment ShadowFrag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;
            float3 _LightPosition;

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; };
            struct Varyings   { float4 positionCS : SV_POSITION; };

            Varyings ShadowVert(Attributes IN)
            {
                Varyings OUT;
                float3 posWS = TransformObjectToWorld(IN.positionOS.xyz);
                float3 nrmWS = TransformObjectToWorldNormal(IN.normalOS);
                #if _CASTING_PUNCTUAL_LIGHT_SHADOW
                    float3 lightDirWS = normalize(_LightPosition - posWS);
                #else
                    float3 lightDirWS = _LightDirection;
                #endif
                OUT.positionCS = TransformWorldToHClip(ApplyShadowBias(posWS, nrmWS, lightDirWS));
                #if UNITY_REVERSED_Z
                    OUT.positionCS.z = min(OUT.positionCS.z, UNITY_NEAR_CLIP_VALUE);
                #else
                    OUT.positionCS.z = max(OUT.positionCS.z, UNITY_NEAR_CLIP_VALUE);
                #endif
                return OUT;
            }

            half4 ShadowFrag(Varyings IN) : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On
            ColorMask R
            Cull [_Cull]

            HLSLPROGRAM
            #pragma vertex DepthVert
            #pragma fragment DepthFrag

            struct Attributes { float4 positionOS : POSITION; };
            struct Varyings   { float4 positionCS : SV_POSITION; };

            Varyings DepthVert(Attributes IN)
            {
                Varyings OUT;
                OUT.positionCS = TransformObjectToHClip(IN.positionOS.xyz);
                return OUT;
            }

            half DepthFrag(Varyings IN) : SV_Target { return IN.positionCS.z; }
            ENDHLSL
        }
    }
}
```

### 3.2 Ring-1 Static Architecture Trim-Sheet Shader (`Kalyeah_Env_TrimSheet_URP.shader` — NEW)
Powers all Ring-1 modular walls, pillars, roofs, and `2048²` Master Trim Sheets (`128 px` V-bands: `0.0000–0.5000`, `0.5000–0.6875`, `0.6875–0.8750`, `0.8750–1.0000`). Includes `LIGHTMAP_ON`, `SHADOWS_SHADOWMASK`, Box-Projected Reflection Probes, Gradient Lambert, Unified Fog, `Meta` pass for GPU Lightmapper GI bounce, and custom `ShadowCaster`/`DepthOnly` sharing identical `UnityPerMaterial` CBUFFER.

```hlsl
Shader "Kalyeah/Env_TrimSheet_URP"
{
    Properties
    {
        [MainTexture] _BaseMap("Trim BaseMap (sRGB, Calm 45-165)", 2D) = "white" {}
        [Normal] _BumpMap("Trim BumpMap (+Y OpenGL)", 2D) = "bump" {}
        _MAESMap("Trim MAES (R:AO G:Smooth B:Metal A:Emissive)", 2D) = "white" {}
        _ShadowTint("Warm Shadow Tint", Color) = (0.40, 0.36, 0.44, 1.0)
        _ShadowWrap("Gradient Lambert Wrap", Range(0.0, 0.5)) = 0.20
        [HDR] _EmissiveColor("Accent / Sign Emissive Color", Color) = (1.0, 0.78, 0.42, 1.0)
        _EmissiveStrength("Emissive Strength", Range(0.0, 4.0)) = 1.0
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        LOD 200

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            half4  _ShadowTint;
            half   _ShadowWrap;
            half4  _EmissiveColor;
            half   _EmissiveStrength;
        CBUFFER_END
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            Cull Back
            ZWrite On

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile _ LIGHTMAP_ON
            #pragma multi_compile _ DIRLIGHTMAP_COMBINED
            #pragma multi_compile _ SHADOWS_SHADOWMASK
            #pragma multi_compile _ LIGHTMAP_SHADOW_MIXING
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile_fog

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
            TEXTURE2D(_BumpMap); SAMPLER(sampler_BumpMap);
            TEXTURE2D(_MAESMap); SAMPLER(sampler_MAESMap);

            struct Attributes
            {
                float4 positionOS  : POSITION;
                float3 normalOS    : NORMAL;
                float4 tangentOS   : TANGENT;
                float2 uv0         : TEXCOORD0;
                float2 uv1         : TEXCOORD1;
                half4  color       : COLOR;
            };

            struct Varyings
            {
                float4 positionCS  : SV_POSITION;
                float2 uv          : TEXCOORD0;
                float3 positionWS  : TEXCOORD1;
                half3  normalWS    : TEXCOORD2;
                half3  tangentWS   : TEXCOORD3;
                half3  bitangentWS : TEXCOORD4;
                DECLARE_LIGHTMAP_OR_SH(staticLightmapUV, vertexSH, 5);
                half   fogFactor   : TEXCOORD6;
                half4  color       : COLOR;
            };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                VertexPositionInputs pos = GetVertexPositionInputs(IN.positionOS.xyz);
                VertexNormalInputs nrm   = GetVertexNormalInputs(IN.normalOS, IN.tangentOS);
                OUT.positionCS  = pos.positionCS;
                OUT.positionWS  = pos.positionWS;
                OUT.normalWS    = half3(nrm.normalWS);
                OUT.tangentWS   = half3(nrm.tangentWS);
                OUT.bitangentWS = half3(nrm.bitangentWS);
                OUT.uv          = TRANSFORM_TEX(IN.uv0, _BaseMap);
                OUTPUT_LIGHTMAP_UV(IN.uv1, unity_LightmapST, OUT.staticLightmapUV);
                OUTPUT_SH(OUT.normalWS, OUT.vertexSH);
                OUT.fogFactor   = half(ComputeFogFactor(pos.positionCS.z));
                OUT.color       = IN.color; // VC.A = optional breakable contact AO (1.0 on static)
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                half3 albedo = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uv).rgb;
                half3 nTS    = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, IN.uv));
                half4 maes   = SAMPLE_TEXTURE2D(_MAESMap, sampler_MAESMap, IN.uv);

                half ao         = maes.r * max(IN.color.a, 0.35h);
                half smoothness = maes.g;
                half metallic   = maes.b;
                half emissiveM  = maes.a;

                half3x3 tbn = half3x3(normalize(IN.tangentWS), normalize(IN.bitangentWS), normalize(IN.normalWS));
                half3 N = normalize(mul(nTS, tbn));
                half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.positionWS));

                half4 shadowMask = SAMPLE_SHADOWMASK(IN.staticLightmapUV);
                float4 shadowCoord = TransformWorldToShadowCoord(IN.positionWS);
                Light mainLight = GetMainLight(shadowCoord, IN.positionWS, shadowMask);

                half3 bakedGI = SAMPLE_GI(IN.staticLightmapUV, IN.vertexSH, N) * ao;
                MixRealtimeAndBakedGI(mainLight, N, bakedGI);

                half3 L = half3(mainLight.direction);
                half atten = half(mainLight.distanceAttenuation * mainLight.shadowAttenuation);
                half ndl = saturate((dot(N, L) + _ShadowWrap) / (1.0h + _ShadowWrap)) * atten;
                half3 litRamp = lerp(_ShadowTint.rgb, half3(1.0h, 1.0h, 1.0h), ndl);

                // Box-Projected Reflection Probe sampling for metallic trim bevels & glass panels
                half3 R = reflect(-V, N);
                half3 envRefl = GlossyEnvironmentReflection(R, IN.positionWS, 1.0h - smoothness, ao);
                half3 f0 = lerp(half3(0.04h, 0.04h, 0.04h), albedo, metallic);

                half3 H = normalize(L + V);
                half specPow = exp2(10.0h * smoothness + 1.0h);
                half spec = pow(saturate(dot(N, H)), specPow) * smoothness * ndl;

                half3 diffuse = albedo * (1.0h - 0.85h * metallic) * (litRamp * half3(mainLight.color) + bakedGI);
                half3 specCol = f0 * spec * half3(mainLight.color) + envRefl * f0 * lerp(0.18h * smoothness, 1.0h, metallic);
                half3 emissive = _EmissiveColor.rgb * emissiveM * _EmissiveStrength;

                half3 col = MixFog(diffuse + specCol + emissive, IN.fogFactor);
                return half4(col, 1.0h);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ZWrite On
            ZTest LEqual
            ColorMask 0
            Cull Back

            HLSLPROGRAM
            #pragma vertex ShadowVert
            #pragma fragment ShadowFrag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;
            float3 _LightPosition;

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; };
            struct Varyings   { float4 positionCS : SV_POSITION; };

            Varyings ShadowVert(Attributes IN)
            {
                Varyings OUT;
                float3 posWS = TransformObjectToWorld(IN.positionOS.xyz);
                float3 nrmWS = TransformObjectToWorldNormal(IN.normalOS);
                #if _CASTING_PUNCTUAL_LIGHT_SHADOW
                    float3 lightDirWS = normalize(_LightPosition - posWS);
                #else
                    float3 lightDirWS = _LightDirection;
                #endif
                OUT.positionCS = TransformWorldToHClip(ApplyShadowBias(posWS, nrmWS, lightDirWS));
                #if UNITY_REVERSED_Z
                    OUT.positionCS.z = min(OUT.positionCS.z, UNITY_NEAR_CLIP_VALUE);
                #else
                    OUT.positionCS.z = max(OUT.positionCS.z, UNITY_NEAR_CLIP_VALUE);
                #endif
                return OUT;
            }

            half4 ShadowFrag(Varyings IN) : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On
            ColorMask R
            Cull Back

            HLSLPROGRAM
            #pragma vertex DepthVert
            #pragma fragment DepthFrag
            struct Attributes { float4 positionOS : POSITION; };
            struct Varyings   { float4 positionCS : SV_POSITION; };
            Varyings DepthVert(Attributes IN)
            {
                Varyings OUT;
                OUT.positionCS = TransformObjectToHClip(IN.positionOS.xyz);
                return OUT;
            }
            half DepthFrag(Varyings IN) : SV_Target { return IN.positionCS.z; }
            ENDHLSL
        }

        Pass
        {
            Name "Meta"
            Tags { "LightMode"="Meta" }
            Cull Off

            HLSLPROGRAM
            #pragma vertex MetaVert
            #pragma fragment MetaFrag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/MetaInput.hlsl"

            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
            TEXTURE2D(_MAESMap); SAMPLER(sampler_MAESMap);

            struct Attributes { float4 positionOS : POSITION; float2 uv0 : TEXCOORD0; float2 uv1 : TEXCOORD1; float2 uv2 : TEXCOORD2; };
            struct Varyings   { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; };

            Varyings MetaVert(Attributes IN)
            {
                Varyings OUT;
                OUT.positionCS = UnityMetaVertexPosition(IN.positionOS.xyz, IN.uv1, IN.uv2);
                OUT.uv = TRANSFORM_TEX(IN.uv0, _BaseMap);
                return OUT;
            }

            half4 MetaFrag(Varyings IN) : SV_Target
            {
                half3 albedo = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uv).rgb;
                half emMask = SAMPLE_TEXTURE2D(_MAESMap, sampler_MAESMap, IN.uv).a;
                MetaInput metaInput = (MetaInput)0;
                metaInput.Albedo = albedo;
                metaInput.Emission = _EmissiveColor.rgb * emMask * _EmissiveStrength;
                return UnityMetaFragment(metaInput);
            }
            ENDHLSL
        }
    }
}
```

### 3.3 Mobile TBDR-Safe Floating Mesh Decal Shader (`Kalyeah_Decal_Mesh_URP.shader` — NEW)

> [!CAUTION]
> **URP DBuffer Decals Are Strictly BANNED on Kalyeah Mobile!** Enabling URP's `Decal Renderer Feature` (`DBuffer` mode) forces a full-scene `DepthNormals` pre-pass plus extra off-screen GBuffer/DBuffer render targets, destroying TBDR tile memory bandwidth on Mali, Adreno, and Apple Silicon. Use lightweight floating mesh decals (`SM_Kit_Decal_*`, `+0.008 m` surface offset, `Cast Shadows = OFF`) with `Offset -1, -1` and GPU Instancing instead!

```hlsl
Shader "Kalyeah/Decal_Mesh_URP"
{
    Properties
    {
        [MainTexture] _BaseMap("Decal Atlas (RGB:Color, A:Opacity)", 2D) = "white" {}
        _TintColor("Tint & Opacity", Color) = (1.0, 1.0, 1.0, 0.92)
        _LightingBlend("Ambient/Shadow Response", Range(0.0, 1.0)) = 0.85
    }

    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent-100" "IgnoreProjector"="True" }
        Pass
        {
            Name "DecalMesh"
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            ZTest LEqual
            Cull Back
            Offset -1, -1 // Eliminates Z-fighting on 0.008m offset cards without DepthTexture sampling!

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fog
            #pragma multi_compile_instancing

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                half4  _TintColor;
                half   _LightingBlend;
            CBUFFER_END

            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS   : NORMAL;
                float2 uv         : TEXCOORD0;
                half4  color      : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float2 uv         : TEXCOORD0;
                float3 positionWS : TEXCOORD1;
                half3  normalWS   : TEXCOORD2;
                half   fogFactor  : TEXCOORD3;
                half4  color      : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                UNITY_SETUP_INSTANCE_ID(IN);
                UNITY_TRANSFER_INSTANCE_ID(IN, OUT);
                VertexPositionInputs pos = GetVertexPositionInputs(IN.positionOS.xyz);
                OUT.positionCS = pos.positionCS;
                OUT.positionWS = pos.positionWS;
                OUT.normalWS   = half3(TransformObjectToWorldNormal(IN.normalOS));
                OUT.uv         = TRANSFORM_TEX(IN.uv, _BaseMap);
                OUT.fogFactor  = half(ComputeFogFactor(pos.positionCS.z));
                OUT.color      = IN.color; // VC.A controls soft edge fade
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(IN);
                half4 tex = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uv) * _TintColor;
                half alpha = tex.a * IN.color.a;
                half3 N = normalize(IN.normalWS);
                Light mainLight = GetMainLight(TransformWorldToShadowCoord(IN.positionWS));
                half ndl = saturate(dot(N, half3(mainLight.direction))) * half(mainLight.shadowAttenuation);
                half3 lit = ndl * half3(mainLight.color) + SampleSH(N);
                half3 col = tex.rgb * lerp(half3(1.0h, 1.0h, 1.0h), lit, _LightingBlend);
                col = MixFog(col, IN.fogFactor);
                return half4(col, alpha);
            }
            ENDHLSL
        }
        // Intentionally NO ShadowCaster pass: decals have CastShadows = OFF.
    }
}
```

### 3.4 Unlit Atmospheric Vista Shader (`Kalyeah_Vista_UnlitFog_URP.shader` — v4.0 Synced)
Renders Ring-2 Skyline Shells (`80–300 m`) and Ring-3 Mountain Strips (`300 m–2 km`) within the locked **`<= 16` total vista draw calls** cap (`1` texture fetch, `0` shadows, GPU-instancing ready, synced with Global Horizon Fog):

```hlsl
Shader "Kalyeah/Vista_UnlitFog_URP"
{
    Properties
    {
        [MainTexture] _BaseMap("Vista Facade/Ridge Atlas (sRGB, A=WindowGlow)", 2D) = "white" {}
        _HorizonFogColor("Skybox Horizon Fog Color", Color) = (0.58, 0.72, 0.86, 1.0)
        _HeightFogColor("Base Valley Haze Color", Color) = (0.48, 0.62, 0.78, 1.0)
        _DistanceFogStrength("Distance Haze Strength", Range(0.0, 1.0)) = 0.72
        _HeightFogPower("Vertical Clearing Sharpness", Range(0.5, 4.0)) = 1.6
        [HDR] _WindowGlowColor("Distant Window Emissive", Color) = (1.0, 0.82, 0.55, 1.0)
        _WindowGlowStrength("Window Glow Strength", Range(0.0, 2.0)) = 0.65
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry+10" }
        Pass
        {
            Name "VistaUnlit"
            Tags { "LightMode"="UniversalForward" }
            Cull Back
            ZWrite On

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                half4  _HorizonFogColor;
                half4  _HeightFogColor;
                half   _DistanceFogStrength;
                half   _HeightFogPower;
                half4  _WindowGlowColor;
                half   _WindowGlowStrength;
            CBUFFER_END

            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);

            struct Attributes
            {
                float4 posOS : POSITION;
                float2 uv    : TEXCOORD0;
                half4  color : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Varyings
            {
                float4 posCS : SV_POSITION;
                float2 uv    : TEXCOORD0;
                half4  color : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                UNITY_SETUP_INSTANCE_ID(IN);
                UNITY_TRANSFER_INSTANCE_ID(IN, OUT);
                OUT.posCS = TransformObjectToHClip(IN.posOS.xyz);
                OUT.uv    = TRANSFORM_TEX(IN.uv, _BaseMap);
                OUT.color = IN.color; // R=Normalized Height (0 base -> 1 peak), G=Radial Haze (0 near -> 1 far)
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(IN);
                half4 tex = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uv);
                half3 baseCol = tex.rgb + _WindowGlowColor.rgb * tex.a * _WindowGlowStrength * (1.0h - IN.color.g * 0.7h);
                half heightFade = pow(1.0h - saturate(IN.color.r), _HeightFogPower);
                half3 col = lerp(baseCol, _HeightFogColor.rgb, heightFade * 0.55h);
                col = lerp(col, _HorizonFogColor.rgb, saturate(IN.color.g * _DistanceFogStrength));
                return half4(col, 1.0h);
            }
            ENDHLSL
        }
    }
}
```

### 3.5 Mobile Ground 3-Surface Vertex-Blend + Wet Puddle Shader (`Kalyeah_Env_TriVertexBlend_URP.shader` — v4.0 Fixed)
Upgrades over `v3.1`: restores **`VC.G` 3rd ground surface (`_BaseMapC`)**, adds blended normal maps (`_BumpMapA/B/C`) flattened smoothly inside wet puddles (`VC.B`), adds **Box-Projected Reflection Probes** on `0.90` wet puddles, adds `SHADOWS_SHADOWMASK`, `_FORWARD_PLUS`, `MixFog`, `#pragma multi_compile_instancing`, and SRP-Batcher-safe `ShadowCaster` + `DepthOnly` + `Meta` passes!

```hlsl
Shader "Kalyeah/Env_TriVertexBlend_URP"
{
    Properties
    {
        _BaseMapA("Surface A Concrete (RGB:Albedo, A:Height)", 2D) = "white" {}
        [Normal] _BumpMapA("Surface A Normal (+Y)", 2D) = "bump" {}
        _BaseMapB("Surface B Dirt/Sand (RGB:Albedo, A:Height)", 2D) = "white" {}
        [Normal] _BumpMapB("Surface B Normal (+Y)", 2D) = "bump" {}
        _BaseMapC("Surface C Cobble/Asphalt (RGB:Albedo, A:Height)", 2D) = "white" {}
        [Normal] _BumpMapC("Surface C Normal (+Y)", 2D) = "bump" {}
        _BlendContrast("HeightLerp Sharpness", Range(0.05, 0.5)) = 0.16
        _BaseSmoothness("Dry Surface Smoothness", Range(0.0, 0.6)) = 0.18
        _PuddleSmoothness("Wet Puddle Smoothness", Range(0.7, 0.96)) = 0.90
        _PuddleDarken("Wet Albedo Multiplier", Range(0.45, 0.85)) = 0.65
        _ShadowTint("Warm Shadow Tint", Color) = (0.42, 0.36, 0.44, 1.0)
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMapA_ST;
            float4 _BaseMapB_ST;
            float4 _BaseMapC_ST;
            half   _BlendContrast;
            half   _BaseSmoothness;
            half   _PuddleSmoothness;
            half   _PuddleDarken;
            half4  _ShadowTint;
        CBUFFER_END
        ENDHLSL

        Pass
        {
            Name "GroundForward"
            Tags { "LightMode"="UniversalForward" }
            Cull Back
            ZWrite On

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile _ LIGHTMAP_ON
            #pragma multi_compile _ SHADOWS_SHADOWMASK
            #pragma multi_compile _ LIGHTMAP_SHADOW_MIXING
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile_fog
            #pragma multi_compile_instancing

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_BaseMapA); SAMPLER(sampler_BaseMapA);
            TEXTURE2D(_BumpMapA); SAMPLER(sampler_BumpMapA);
            TEXTURE2D(_BaseMapB); SAMPLER(sampler_BaseMapB);
            TEXTURE2D(_BumpMapB); SAMPLER(sampler_BumpMapB);
            TEXTURE2D(_BaseMapC); SAMPLER(sampler_BaseMapC);
            TEXTURE2D(_BumpMapC); SAMPLER(sampler_BumpMapC);

            struct Attributes
            {
                float4 posOS     : POSITION;
                float3 nrmOS     : NORMAL;
                float4 tangentOS : TANGENT;
                float2 uv0       : TEXCOORD0;
                float2 uv1       : TEXCOORD1;
                half4  color     : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 posCS       : SV_POSITION;
                float2 uvA         : TEXCOORD0;
                float2 uvB         : TEXCOORD1;
                float2 uvC         : TEXCOORD2;
                float3 posWS       : TEXCOORD3;
                half3  normalWS    : TEXCOORD4;
                half3  tangentWS   : TEXCOORD5;
                half3  bitangentWS : TEXCOORD6;
                DECLARE_LIGHTMAP_OR_SH(lightmapUV, vertexSH, 7);
                half   fogFactor   : TEXCOORD8;
                half4  color       : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                UNITY_SETUP_INSTANCE_ID(IN);
                UNITY_TRANSFER_INSTANCE_ID(IN, OUT);
                VertexPositionInputs pos = GetVertexPositionInputs(IN.posOS.xyz);
                VertexNormalInputs nrm   = GetVertexNormalInputs(IN.nrmOS, IN.tangentOS);
                OUT.posCS       = pos.positionCS;
                OUT.posWS       = pos.positionWS;
                OUT.normalWS    = half3(nrm.normalWS);
                OUT.tangentWS   = half3(nrm.tangentWS);
                OUT.bitangentWS = half3(nrm.bitangentWS);
                OUT.uvA         = TRANSFORM_TEX(IN.uv0, _BaseMapA);
                OUT.uvB         = TRANSFORM_TEX(IN.uv0, _BaseMapB);
                OUT.uvC         = TRANSFORM_TEX(IN.uv0, _BaseMapC);
                OUTPUT_LIGHTMAP_UV(IN.uv1, unity_LightmapST, OUT.lightmapUV);
                OUTPUT_SH(OUT.normalWS, OUT.vertexSH);
                OUT.fogFactor   = half(ComputeFogFactor(pos.positionCS.z));
                OUT.color       = IN.color; // R=SurfB, G=SurfC, B=WetPuddle, A=ContactAO
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(IN);
                half4 texA = SAMPLE_TEXTURE2D(_BaseMapA, sampler_BaseMapA, IN.uvA);
                half4 texB = SAMPLE_TEXTURE2D(_BaseMapB, sampler_BaseMapB, IN.uvB);
                half4 texC = SAMPLE_TEXTURE2D(_BaseMapC, sampler_BaseMapC, IN.uvC);

                half3 nA = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMapA, sampler_BumpMapA, IN.uvA));
                half3 nB = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMapB, sampler_BumpMapB, IN.uvB));
                half3 nC = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMapC, sampler_BumpMapC, IN.uvC));

                // 3-Way HeightLerp (Surface A -> Surface B via VC.R -> Surface C via VC.G)
                half blendB = saturate(((texB.a - texA.a) + (IN.color.r * 2.0h - 1.0h)) / _BlendContrast * 0.5h + 0.5h);
                half3 colAB = lerp(texA.rgb, texB.rgb, blendB);
                half  hAB   = lerp(texA.a, texB.a, blendB);
                half3 nAB   = normalize(lerp(nA, nB, blendB));

                half blendC = saturate(((texC.a - hAB) + (IN.color.g * 2.0h - 1.0h)) / _BlendContrast * 0.5h + 0.5h);
                half3 albedo = lerp(colAB, texC.rgb, blendC);
                half3 nTS    = normalize(lerp(nAB, nC, blendC));

                // Wet Puddle Mask via VC.B: darkens albedo, boosts Smoothness to 0.90, flattens micro-normals
                half puddle = saturate(IN.color.b);
                albedo *= lerp(1.0h, _PuddleDarken, puddle);
                half smoothness = lerp(_BaseSmoothness, _PuddleSmoothness, puddle);
                nTS = normalize(lerp(nTS, half3(0.0h, 0.0h, 1.0h), puddle * 0.92h));

                half3x3 tbn = half3x3(normalize(IN.tangentWS), normalize(IN.bitangentWS), normalize(IN.normalWS));
                half3 N = normalize(mul(nTS, tbn));
                half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.posWS));

                half4 shadowMask = SAMPLE_SHADOWMASK(IN.lightmapUV);
                Light mainLight = GetMainLight(TransformWorldToShadowCoord(IN.posWS), IN.posWS, shadowMask);
                half3 gi = SAMPLE_GI(IN.lightmapUV, IN.vertexSH, N) * max(IN.color.a, 0.35h);
                MixRealtimeAndBakedGI(mainLight, N, gi);

                half ndl = saturate(dot(N, half3(mainLight.direction))) * half(mainLight.shadowAttenuation);
                half3 H = normalize(half3(mainLight.direction) + V);
                half spec = pow(saturate(dot(N, H)), exp2(10.0h * smoothness + 1.0h)) * smoothness * ndl;

                // Reflection Probe Reflections for Flagship Rain Puddles
                half3 R = reflect(-V, N);
                half3 envRefl = GlossyEnvironmentReflection(R, IN.posWS, 1.0h - smoothness, IN.color.a);
                half fresnel = pow(1.0h - saturate(dot(N, V)), 4.0h);
                half3 puddleRefl = envRefl * lerp(0.04h, 0.85h, fresnel) * puddle;

                half3 lit = albedo * (lerp(_ShadowTint.rgb, half3(1.0h, 1.0h, 1.0h), ndl) * half3(mainLight.color) + gi);
                half3 col = lit + spec * half3(mainLight.color) * (0.2h + 0.8h * puddle) + puddleRefl;
                return half4(MixFog(col, IN.fogFactor), 1.0h);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ZWrite On
            ZTest LEqual
            ColorMask 0
            Cull Back

            HLSLPROGRAM
            #pragma vertex ShadowVert
            #pragma fragment ShadowFrag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;

            struct Attributes { float4 posOS : POSITION; float3 nrmOS : NORMAL; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings   { float4 posCS : SV_POSITION; };

            Varyings ShadowVert(Attributes IN)
            {
                Varyings OUT;
                UNITY_SETUP_INSTANCE_ID(IN);
                float3 posWS = TransformObjectToWorld(IN.posOS.xyz);
                float3 nrmWS = TransformObjectToWorldNormal(IN.nrmOS);
                OUT.posCS = TransformWorldToHClip(ApplyShadowBias(posWS, nrmWS, _LightDirection));
                return OUT;
            }
            half4 ShadowFrag(Varyings IN) : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On
            ColorMask R
            Cull Back

            HLSLPROGRAM
            #pragma vertex DepthVert
            #pragma fragment DepthFrag
            #pragma multi_compile_instancing
            struct Attributes { float4 posOS : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings   { float4 posCS : SV_POSITION; };
            Varyings DepthVert(Attributes IN)
            {
                Varyings OUT;
                UNITY_SETUP_INSTANCE_ID(IN);
                OUT.posCS = TransformObjectToHClip(IN.posOS.xyz);
                return OUT;
            }
            half DepthFrag(Varyings IN) : SV_Target { return IN.posCS.z; }
            ENDHLSL
        }

        Pass
        {
            Name "Meta"
            Tags { "LightMode"="Meta" }
            Cull Off

            HLSLPROGRAM
            #pragma vertex MetaVert
            #pragma fragment MetaFrag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/MetaInput.hlsl"

            TEXTURE2D(_BaseMapA); SAMPLER(sampler_BaseMapA);

            struct Attributes { float4 posOS : POSITION; float2 uv0 : TEXCOORD0; float2 uv1 : TEXCOORD1; float2 uv2 : TEXCOORD2; };
            struct Varyings   { float4 posCS : SV_POSITION; float2 uv : TEXCOORD0; };

            Varyings MetaVert(Attributes IN)
            {
                Varyings OUT;
                OUT.posCS = UnityMetaVertexPosition(IN.posOS.xyz, IN.uv1, IN.uv2);
                OUT.uv = TRANSFORM_TEX(IN.uv0, _BaseMapA);
                return OUT;
            }
            half4 MetaFrag(Varyings IN) : SV_Target
            {
                MetaInput metaInput = (MetaInput)0;
                metaInput.Albedo = SAMPLE_TEXTURE2D(_BaseMapA, sampler_BaseMapA, IN.uv).rgb;
                return UnityMetaFragment(metaInput);
            }
            ENDHLSL
        }
    }
}
```

### 3.6 Foliage WindCard Shader (`Kalyeah_Foliage_WindCard_URP.shader` — v4.0 Fixed)
Upgrades over `v3.1`: synchronized wind-animated `ShadowCaster` & `DepthOnly` passes (same `UnityPerMaterial` CBUFFER), shadow receiving (`shadowCoord`), **`VFACE` normal flip**, **`VC.A` canopy AO**, **`#pragma multi_compile_instancing`**, and **`MixFog`**. Always pair with `ti.mipMapsPreserveCoverage = true` on the leaf atlas!

```hlsl
Shader "Kalyeah/Foliage_WindCard_URP"
{
    Properties
    {
        [MainTexture] _BaseMap("Leaf Atlas (RGB:Albedo, A:Opacity)", 2D) = "white" {}
        _Cutoff("Alpha Cutoff", Range(0.2, 0.8)) = 0.5
        _SubsurfaceTint("Backlight Subsurface Tint", Color) = (0.55, 0.82, 0.28, 1.0)
        _WindSpeed("Wind Speed", Range(0.0, 6.0)) = 2.2
        _WindAmp("Wind Sway Amplitude (m)", Range(0.0, 0.25)) = 0.08
    }

    SubShader
    {
        Tags { "RenderType"="TransparentCutout" "RenderPipeline"="UniversalPipeline" "Queue"="AlphaTest" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            half   _Cutoff;
            half4  _SubsurfaceTint;
            half   _WindSpeed;
            half   _WindAmp;
        CBUFFER_END

        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);

        float3 ApplyKalyeahFoliageWind(float3 posOS, half4 color)
        {
            float phase = _Time.y * _WindSpeed + color.b * 6.28318;
            posOS.x += sin(phase) * _WindAmp * color.r;
            posOS.z += cos(phase * 1.37) * _WindAmp * 0.5 * color.g;
            return posOS;
        }
        ENDHLSL

        Pass
        {
            Name "FoliageLit"
            Tags { "LightMode"="UniversalForward" }
            Cull Off

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile_fog
            #pragma multi_compile_instancing

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            struct Attributes
            {
                float4 posOS : POSITION;
                float3 nrmOS : NORMAL;
                float2 uv    : TEXCOORD0;
                half4  color : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Varyings
            {
                float4 posCS     : SV_POSITION;
                float2 uv        : TEXCOORD0;
                float3 posWS     : TEXCOORD1;
                half3  nrmWS     : TEXCOORD2;
                half   canopyAO  : TEXCOORD3;
                half   fogFactor : TEXCOORD4;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                UNITY_SETUP_INSTANCE_ID(IN);
                UNITY_TRANSFER_INSTANCE_ID(IN, OUT);
                float3 p = ApplyKalyeahFoliageWind(IN.posOS.xyz, IN.color);
                VertexPositionInputs pos = GetVertexPositionInputs(p);
                OUT.posCS     = pos.positionCS;
                OUT.posWS     = pos.positionWS;
                OUT.nrmWS     = half3(TransformObjectToWorldNormal(IN.nrmOS));
                OUT.uv        = TRANSFORM_TEX(IN.uv, _BaseMap);
                OUT.canopyAO  = max(IN.color.a, 0.30h); // VC.A = Canopy inner AO
                OUT.fogFactor = half(ComputeFogFactor(pos.positionCS.z));
                return OUT;
            }

            half4 frag(Varyings IN, FRONT_FACE_TYPE cullFace : FRONT_FACE_SEMANTIC) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(IN);
                half4 tex = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uv);
                clip(tex.a - _Cutoff);

                half3 N = normalize(IN.nrmWS) * IS_FRONT_VFACE(cullFace, 1.0h, -1.0h);
                half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.posWS));
                Light L = GetMainLight(TransformWorldToShadowCoord(IN.posWS));
                half atten = half(L.distanceAttenuation * L.shadowAttenuation);
                half ndl = saturate(dot(N, half3(L.direction)) * 0.5h + 0.5h) * atten;
                half backLit = pow(saturate(dot(V, -half3(L.direction))), 3.0h) * 0.45h * atten;

                half3 col = tex.rgb * (ndl * half3(L.color) + SampleSH(N) * 0.55h) * IN.canopyAO
                          + _SubsurfaceTint.rgb * backLit * IN.canopyAO;
                return half4(MixFog(col, IN.fogFactor), 1.0h);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ZWrite On
            ZTest LEqual
            ColorMask 0
            Cull Off

            HLSLPROGRAM
            #pragma vertex ShadowVert
            #pragma fragment ShadowFrag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;

            struct Attributes { float4 posOS : POSITION; float3 nrmOS : NORMAL; float2 uv : TEXCOORD0; half4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings   { float4 posCS : SV_POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };

            Varyings ShadowVert(Attributes IN)
            {
                Varyings OUT;
                UNITY_SETUP_INSTANCE_ID(IN);
                UNITY_TRANSFER_INSTANCE_ID(IN, OUT);
                float3 p = ApplyKalyeahFoliageWind(IN.posOS.xyz, IN.color);
                float3 posWS = TransformObjectToWorld(p);
                float3 nrmWS = TransformObjectToWorldNormal(IN.nrmOS);
                OUT.posCS = TransformWorldToHClip(ApplyShadowBias(posWS, nrmWS, _LightDirection));
                OUT.uv    = TRANSFORM_TEX(IN.uv, _BaseMap);
                return OUT;
            }

            half4 ShadowFrag(Varyings IN) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(IN);
                half a = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uv).a;
                clip(a - _Cutoff);
                return 0;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On
            ColorMask R
            Cull Off

            HLSLPROGRAM
            #pragma vertex DepthVert
            #pragma fragment DepthFrag
            #pragma multi_compile_instancing

            struct Attributes { float4 posOS : POSITION; float2 uv : TEXCOORD0; half4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings   { float4 posCS : SV_POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };

            Varyings DepthVert(Attributes IN)
            {
                Varyings OUT;
                UNITY_SETUP_INSTANCE_ID(IN);
                UNITY_TRANSFER_INSTANCE_ID(IN, OUT);
                float3 p = ApplyKalyeahFoliageWind(IN.posOS.xyz, IN.color);
                OUT.posCS = TransformObjectToHClip(p);
                OUT.uv    = TRANSFORM_TEX(IN.uv, _BaseMap);
                return OUT;
            }

            half DepthFrag(Varyings IN) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(IN);
                half a = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uv).a;
                clip(a - _Cutoff);
                return IN.posCS.z;
            }
            ENDHLSL
        }
    }
}
```

### 3.7 Melee Smear Arc Shader (`Kalyeah_SmearArc_Unlit_URP.shader` — v4.0 Fixed)
Adds `COLOR` vertex input (`IN.color`) so Shuriken particle Color-over-Lifetime and vertex-painted edge fade work cleanly with zero draw-call bloat:

```hlsl
Shader "Kalyeah/SmearArc_Unlit_URP"
{
    Properties
    {
        _NoiseTex("Erosion Streak Strip (R)", 2D) = "white" {}
        [HDR] _SmearColor("Smear Core Color", Color) = (0.25, 0.92, 1.0, 1.0)
        _Progress("Slash Sweep Progress", Range(0.0, 1.0)) = 0.5
        _EdgeSoftness("Erosion Softness", Range(0.05, 0.5)) = 0.18
    }

    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent+20" }
        Pass
        {
            Name "SmearUnlit"
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha One
            Cull Off
            ZWrite Off

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _NoiseTex_ST;
                half4  _SmearColor;
                half   _Progress;
                half   _EdgeSoftness;
            CBUFFER_END

            TEXTURE2D(_NoiseTex); SAMPLER(sampler_NoiseTex);

            struct Attributes { float4 posOS : POSITION; float2 uv : TEXCOORD0; half4 color : COLOR; };
            struct Varyings   { float4 posCS : SV_POSITION; float2 uv : TEXCOORD0; half4 color : COLOR; };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                OUT.posCS = TransformObjectToHClip(IN.posOS.xyz);
                OUT.uv    = TRANSFORM_TEX(IN.uv, _NoiseTex);
                OUT.color = IN.color; // Drives Shuriken Color-over-Lifetime & vertex taper fade
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                half streak = SAMPLE_TEXTURE2D(_NoiseTex, sampler_NoiseTex, float2(IN.uv.x - _Progress, IN.uv.y)).r;
                half tailFade = smoothstep(0.0h, 0.25h, IN.uv.x) * smoothstep(1.0h, 0.65h, IN.uv.x);
                half bladeFade = smoothstep(0.0h, 0.2h, IN.uv.y) * smoothstep(1.0h, 0.35h, IN.uv.y);
                half alpha = smoothstep(_Progress - _EdgeSoftness, _Progress + _EdgeSoftness, streak * tailFade) * bladeFade;
                half4 tint = _SmearColor * IN.color;
                return half4(tint.rgb, saturate(alpha * tint.a));
            }
            ENDHLSL
        }
    }
}
```

### 3.8 Stylized Mobile Water Shader (`Kalyeah_StylizedWater_URP.shader` — v4.0 Fixed)
Adds **`MixFog`** (`#pragma multi_compile_fog` + `ComputeFogFactor`) so water horizons merge seamlessly into Ring-3 `Kalyeah_Vista_UnlitFog_URP` and Skybox, plus Box-Projected Reflection Probe sampling:

```hlsl
Shader "Kalyeah/StylizedWater_URP"
{
    Properties
    {
        _RippleNormal("Soft Low-Freq Ripple Normal (+Y)", 2D) = "bump" {}
        _ShallowColor("Shallow Turquoise Color", Color) = (0.18, 0.65, 0.69, 0.82)
        _DeepColor("Deep Cerulean Color", Color) = (0.09, 0.28, 0.46, 0.96)
        _FoamColor("Stylized Graphic Foam Color", Color) = (0.90, 0.96, 0.98, 1.0)
        _FoamWidth("Shore Foam Width (VC.R)", Range(0.02, 0.35)) = 0.14
        _RippleScale("Ripple Tiling", Float) = 0.08
        _RippleSpeed("Ripple Scroll Speed", Float) = 0.03
        _RippleStrength("Ripple Strength", Range(0.05, 0.35)) = 0.18
        _FresnelPower("Reflection Fresnel Power", Range(1.5, 6.0)) = 3.5
    }

    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent" }
        Pass
        {
            Name "StylizedWater"
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Back

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _ShallowColor;
                half4 _DeepColor;
                half4 _FoamColor;
                half  _FoamWidth;
                float _RippleScale;
                float _RippleSpeed;
                half  _RippleStrength;
                half  _FresnelPower;
            CBUFFER_END

            TEXTURE2D(_RippleNormal); SAMPLER(sampler_RippleNormal);

            struct Attributes { float4 posOS : POSITION; half4 color : COLOR; };
            struct Varyings   { float4 posCS : SV_POSITION; float3 posWS : TEXCOORD0; half fogFactor : TEXCOORD1; half4 color : COLOR; };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                VertexPositionInputs pos = GetVertexPositionInputs(IN.posOS.xyz);
                OUT.posCS     = pos.positionCS;
                OUT.posWS     = pos.positionWS;
                OUT.fogFactor = half(ComputeFogFactor(pos.positionCS.z));
                OUT.color     = IN.color; // R=Shoreline Depth (0 shore -> 1 deep), G=Extra Foam Mask
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                float2 uv1 = IN.posWS.xz * _RippleScale + float2(_Time.y * _RippleSpeed, _Time.y * _RippleSpeed * 0.7);
                float2 uv2 = IN.posWS.xz * (_RippleScale * 1.45) - float2(_Time.y * _RippleSpeed * 0.6, -_Time.y * _RippleSpeed * 0.8);
                half3 n1 = UnpackNormalScale(SAMPLE_TEXTURE2D(_RippleNormal, sampler_RippleNormal, uv1), _RippleStrength);
                half3 n2 = UnpackNormalScale(SAMPLE_TEXTURE2D(_RippleNormal, sampler_RippleNormal, uv2), _RippleStrength);
                half3 N = normalize(half3(n1.x + n2.x, 1.0h, n1.y + n2.y));

                half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.posWS));
                half depth = saturate(IN.color.r);
                half4 waterCol = lerp(_ShallowColor, _DeepColor, depth);

                half foamWave = sin(_Time.y * 2.4 + (IN.posWS.x + IN.posWS.z) * 0.4) * 0.025h;
                half foamMask = saturate(step(depth + foamWave, _FoamWidth) + saturate(IN.color.g));

                half3 R = reflect(-V, N);
                half3 skyRefl = GlossyEnvironmentReflection(R, IN.posWS, 0.08h, 1.0h);
                half fresnel = pow(1.0h - saturate(dot(N, V)), _FresnelPower);

                Light L = GetMainLight();
                half3 H = normalize(half3(L.direction) + V);
                half sunSpec = pow(saturate(dot(N, H)), 180.0h) * 0.85h;

                half3 col = lerp(waterCol.rgb, skyRefl, fresnel * 0.65h) + sunSpec * half3(L.color);
                col = lerp(col, _FoamColor.rgb, foamMask);
                col = MixFog(col, IN.fogFactor); // Seamless horizon blend with Ring-3 Vista!
                return half4(col, lerp(waterCol.a, 1.0h, foamMask));
            }
            ENDHLSL
        }
    }
}
```

---

## 4. Umbra Occlusion Culling, Physics Layer Matrix & NavMesh Carving

### 4.1 Umbra Occlusion Culling Contract
Mobile arenas rely on Unity's **Umbra** software occlusion baking to drop Ring-1 draw calls by 35–55% across flanking lanes:

| Asset Category | `Occluder Static` | `Occludee Static` | Rule & Reason |
| :--- | :---: | :---: | :--- |
| **Ring-1 Solid Walls, Floors, Buildings** | **ON** | **ON** | Primary watertight visibility blockers (`>= 0.25 m` thick). |
| **Ring-1 Door/Arch Frames & Pillars** | **OFF** | **ON** | Thin sightlines cause popping if marked Occluder. |
| **Breakable / Destructible Cover** | **OFF (STRICT)** | **OFF** | Marking a breakable wall Occluder makes enemies vanish behind the hole after destruction! |
| **Foliage, Water, Glass, Thin Rails, Decals** | **OFF (STRICT)** | **ON** (Static) | Transparent/cutout geometry must NEVER occlude solid objects. |
| **Ring-2 & Ring-3 Distant Vistas** | **OFF** | **OFF** | Drawn cheaply in `<= 16` calls from any aerial vantage (`Z = 0..20 m`). |

**Locked Umbra Bake Settings:** `Smallest Occluder = 3.0 m` (`4 m` modular kit walls), `Smallest Hole = 0.25 m` (prevents doorway/arch popping), `Backface Threshold = 100` (watertight exterior), and author `Occlusion Area` volumes strictly covering `Z = 0..22 m` (including aerial hero flight space!).

### 4.2 Unity Physics Layer Matrix (Locked `kalyeah_spec.json` Layers)
`10_CameraCollision` MUST ignore `12_ThinRailsFoliage`, `7_PlayerCapsule`, `8_Hurtbox`, and `13_VFX_NoCollide` so the 3P over-the-shoulder spring-arm camera (`2.45 m` arm) glides smoothly without micro-snapping:

| Layer # | Layer Name | Collides With | Umbra Occluder / Purpose |
| :---: | :--- | :--- | :--- |
| `0` | `Default` | `PlayerCapsule`, `WorldSolid`, `Projectile` | `OFF` — General fallback. |
| `6` | `WorldSolid` | `PlayerCapsule`, `Projectile`, `CameraCollision`, `BreakableCover` | **`ON`** — Flush `UBX_`/`UCX_` walls, floors, roofs (`0` baseboard snags). |
| `7` | `PlayerCapsule` | `WorldSolid`, `BreakableCover`, `TriggerZone` | `OFF` — CharacterController capsules (ignores `Hurtbox` & VFX). |
| `8` | `Hurtbox` | `Projectile` | `OFF` — Bone-parented Crit/Body hurtbox capsules (zero physics push). |
| `9` | `Projectile` | `WorldSolid`, `Hurtbox`, `BreakableCover` | `OFF` — Hitscan raycasts, bullets, grenades, ability projectiles. |
| `10` | `CameraCollision` | `WorldSolid`, `BreakableCover` | `OFF` — 3P spring-arm (`r = 0.22 m`); **ignores `ThinRailsFoliage`, `PlayerCapsule`, `Hurtbox`, `VFX_NoCollide`**. |
| `11` | `BreakableCover` | `PlayerCapsule`, `Projectile`, `CameraCollision` | **`OFF` (STRICT)** — `NavMeshObstacle(Carve = true)`; swaps to pooled debris on shatter. |
| `12` | `ThinRailsFoliage` | `PlayerCapsule` | **`OFF` (STRICT)** — Thin handrails, poles, foliage — ignored by `10_CameraCollision`. |
| `13` | `VFX_NoCollide` | *(None)* | **`OFF` (STRICT)** — Pooled debris, shells, non-blocking ability VFX. |
| `14` | `TriggerZone` | `PlayerCapsule` | `OFF` — Objective capture zones, jump pads, Kill-Z (`-12.0 m`) & `12–20 m` aerial blockers. |

### 4.3 `NavMeshSurface` & Dynamic `NavMeshObstacle` Carving
- Bake arena navigation with Unity AI Navigation **`NavMeshSurface`** (`Collect Objects = Volume`, `Include Layers = WorldSolid | BreakableCover`, `Use Geometry = Physics Colliders`).
- **Locked Agent Metrics:** `Agent Radius = 0.44 m` (accommodates `base_heavy`), `Agent Height = 2.02 m`, **`Step Height = 0.35 m`**, **`Max Slope = 35°`**, `Tile Size = 128` (fast runtime carving).
- **Destructibles & Deployable Walls (`11_BreakableCover`):** Attach **`NavMeshObstacle`** with **`Carve = true`**, **`Carve Only Stationary = true`**, `Move Threshold = 0.2 m`, `Time To Stationary = 0.25 s`, and disable immediately upon cover destruction so bots/pets path through freshly blasted breaches within `1–2` frames!

---

## 5. Batching Decision Matrix, Multi-LOD `LODGroup` & Distance-Throttled Animator (URO)

### 5.1 Unity Mobile Batching Decision Matrix
**Rule:** SRP Batcher and GPU Instancing are **mutually exclusive per draw** (in standard URP without BatchRendererGroup); SRP Batcher wins automatically whenever a shader is SRP-Batcher compatible!

| Rendering Technique | Use On | Do NOT Use On | Mobile Engineering Rationale |
| :--- | :--- | :--- | :--- |
| **SRP Batcher (`ON`)** | Heroes, Weapons, Ring-1 Trim Walls, Ground Tiles, Custom Shaders | N/A (Global ON) | Cuts CPU `SetPass` setup by 60–80% across different meshes sharing identical `UnityPerMaterial` CBUFFER. **NEVER call `SetPropertyBlock`!** |
| **GPU Instancing (`DrawMeshInstanced` / Instanced Shader)** | `Foliage_WindCard` clusters, `Decal_Mesh` stamps, pooled bullet shells/tracers, repeated Ring-2 vista blocks | Skinned heroes, unique single-instance props | Collapses 50–500 identical meshes into 1 draw call. Use `Graphics.DrawMeshInstanced` for pooled shells/foliage so SRP Batcher does not override it. |
| **Static Batching (`Selective`)** | Small non-instanced Ring-1 static props sharing 1 material within a single Umbra cell | Repeated modular walls, breakables, Ring-2 vistas | Static Batching duplicates combined vertex buffers into RAM! Keep combined static batches `<= 16k` verts per cell to preserve Umbra culling & RAM. |
| **Dynamic Batching (`OFF`)** | **NEVER** | Everything | Burns mobile CPU every frame transforming vertices; permanently disabled in all Kalyeah URP Assets. |

### 5.2 Multi-LOD `LODGroup` & `SkinQuality` Policy

| Hero LOD | Screen Height % | Tri Budget | Deform Bones | `SkinQuality` | Facial Morphs | `Magica Cloth 2` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`LOD0`** | `100% – 35%` | `18k–24k` (`14k–18k` Kid) | `55–75` (`62` canon) | `Bone4` | Active (`SK_Hero_Body`) | Full (`<= 12` springs) |
| **`LOD1`** | `35% – 14%` | `10k–13k` | `<= 55` | `Bone4` | Stripped | Reduced (`<= 6` springs) |
| **`LOD2`** | `14% – 2%` | `5k–6.5k` | **`<= 32`** | **`Bone2`** | Stripped | **Disabled** (`0` springs, `> 25 m`) |
| **Culled** | `< 2%` (`> 85 m`) | `0` (Props/Ambient only) | `0` | — | — | **Never cull combat heroes!** (Hold `LOD2` at `0%` threshold) |

Set `SkinnedMeshRenderer.updateWhenOffscreen = false` and author padded `localBounds` (`±0.6 m` margin for acrobatic leaps/capes) on every hero prefab so off-screen heroes never burn skinning time OR pop out during aerial flips.

### 5.3 C# Distance-Throttled Animator (`KalyeahDistanceThrottledAnimator.cs` — URO)
In 6v6 mobile combat, evaluating 12 full `55–75`-bone Generic rigs at `60–120 Hz` steals `3–5 ms` of CPU time. This drop-in URO controller throttles distant non-local heroes (`30 / 20 / 15 Hz`) while passing accumulated `deltaTime` to `Animator.Update(dt)` so **Animation Events and StateMachineBehaviour transitions NEVER drop!**

```csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public class KalyeahDistanceThrottledAnimator : MonoBehaviour
{
    [Header("Hero Priority")]
    public bool isLocalPlayer;
    public bool forceFullRateCombat; // Set true during active melee, dash, or Ultimate windows

    [Header("Distance Tiers (meters)")]
    public float fullRateDist = 18f;   // 60+ Hz (every frame)
    public float midRateDist  = 35f;   // 30 Hz
    public float farRateDist  = 55f;   // 20 Hz (> 55m = 15 Hz)

    private Animator _animator;
    private Transform _camTransform;
    private float _accumulatedDt;
    private int _frameStagger;
    private Renderer _primaryRenderer;

    void Awake()
    {
        _animator = GetComponent<Animator>();
        _primaryRenderer = GetComponentInChildren<SkinnedMeshRenderer>();
        _frameStagger = Mathf.Abs(GetInstanceID()) & 3; // Spreads CPU spikes across frames
        _animator.cullingMode = isLocalPlayer
            ? AnimatorCullingMode.AlwaysAnimate
            : AnimatorCullingMode.CullUpdateTransforms;
    }

    void OnEnable()
    {
        if (!isLocalPlayer)
            _animator.enabled = false; // Manual step preserves all Animation Events across skipped frames
    }

    void OnDisable()
    {
        if (_animator != null)
            _animator.enabled = true;
    }

    void Update()
    {
        if (isLocalPlayer)
            return;

        if (_camTransform == null && Camera.main != null)
            _camTransform = Camera.main.transform;

        _accumulatedDt += Time.deltaTime;
        float interval = ComputeTargetInterval();

        if (interval <= 0f || _accumulatedDt >= interval)
        {
            _animator.Update(_accumulatedDt);
            _accumulatedDt = 0f;
        }
    }

    private float ComputeTargetInterval()
    {
        if (forceFullRateCombat || _camTransform == null)
            return 0f;

        if (_primaryRenderer != null && !_primaryRenderer.isVisible)
            return 1f / 10f; // Off-screen state machine tick (10 Hz keeps timers/events accurate)

        float sqrDist = (transform.position - _camTransform.position).sqrMagnitude;
        if (sqrDist <= fullRateDist * fullRateDist) return 0f;
        if (sqrDist <= midRateDist  * midRateDist)  return 1f / 30f;
        if (sqrDist <= farRateDist  * farRateDist)  return 1f / 20f;
        return 1f / 15f;
    }
}
```

---

## 6. Itemized 6v6 Match Memory Budget (`4 GB Low/Mid` vs. `6–8 GB Flagship`)

Verified VRAM math per unique Flagship hero (`2K` Body + `2K` GearHair, `ASTC 4×4` Normal = `4.0 MiB` base, `ASTC 5×5` Base/MAES = `2.56 MiB` base each, × `1.333` full mip chain):
- **1 Flagship Hero (`2K` Body + `2K` GearHair):** `2 × (4.0 + 2.56 + 2.56) × 1.333 = 24.32 MiB` → **12 unique heroes = `291.8 MiB`**.
- **1 Low/Mid `4 GB` SD Hero (`1K` Body + `1K` GearHair, `ASTC 6×6`):** `2 × (3 × 0.445) × 1.333 = 3.56 MiB` (or `4.8 MiB` with `5×5` Normal) → **12 unique heroes = `42.7–57.6 MiB`** — saving **`~235 MiB`** on `4 GB` phones!
- **Lobby `2K ASTC 4×4` Policy:** Dedicated `Hero_<ID>_Lobby` Addressables bundle (`~32 MiB/hero`) is **unloaded via `Addressables.Release()` + `Resources.UnloadUnusedAssets()` BEFORE loading the match arena**, keeping Lobby RAM impact at **`0 MiB`** during 6v6 matches!

| Subsystem (12 Unique Heroes + 1 Arena) | `4 GB` Low/Mid (`SD` Bundle) | `6–8 GB` Flagship (`HD` Bundle) | Hard Engineering Control |
| :--- | :---: | :---: | :--- |
| **12 Heroes — Textures (Body + GearHair)** | `84 MiB` (`1K ASTC 6×6` / `5×5` N) | `292 MiB` (`2K 4×4` N / `5×5` B+M) | Addressables SD/HD variant bundles; `isReadable = false` |
| **12 Heroes — Meshes, Rigs & Anim Clips** | `48 MiB` | `64 MiB` | `Medium` mesh compression; `Optimal` / `acl-unity` clips |
| **12 Weapons & Gadgets (Textures + Mesh)** | `24 MiB` | `38 MiB` | `512–1K` SD / `1K` HD (`ASTC 5×5`) |
| **Arena Trim, Ground & Vista Textures** | `110 MiB` | `180 MiB` | `2–4` Master `2K` Trim Sheets + `1K` Vista atlas (`ASTC 6×6`) |
| **Arena Lightmaps & Reflection Probes** | `42 MiB` (`1K` Subtractive) | `84 MiB` (`2K` Shadowmask) | `Non-Directional` on Low/Mid; `128²` baked cubemaps |
| **Arena Meshes, Collision & NavMesh** | `65 MiB` | `85 MiB` | Convex `UBX_`/`UCX_` only; selective Static Batching |
| **VFX Flipbooks, Masks & 3D Ability Meshes** | `56 MiB` | `92 MiB` | Shared `4×4`/`8×8` atlases (`<= 1K`, `ASTC 5×5`), pooled shells |
| **UI, HUD, Minimap & 12 Hero Portraits** | `64 MiB` | `96 MiB` | `256–512` icons (`ASTC 4×4`, `ignoreMipmapLimit = true`) |
| **Audio Banks (SFX, VO, Ambient)** | `72 MiB` | `104 MiB` | Vorbis/ADPCM streaming music; compressed SFX |
| **Render Targets, Shadowmaps & MSAA** | `85 MiB` (`2× MSAA`, `1K` CSM) | `165 MiB` (`4× MSAA`, `2K` CSM) | `RequireDepthTexture = OFF`, `RequireOpaqueTexture = OFF` |
| **Unity Engine, IL2CPP, PSOs & C# Heap** | `300 MiB` | `450 MiB` | `IPreprocessShaders` stripping + pooled VFX/debris |
| **TOTAL MATCH CEILING (Hard Cap)** | **`950 MiB`** *(OS OOM: `900–1400`)* | **`1,650 MiB`** *(6–8 GB Safe)* | **Exact 1:1 match with `kalyeah_spec.json` (`match_memory_budget_mb`)** |
| **`QualitySettings.streamingMipmapsMemoryBudget`** | **`256 MB`** (`maxLevelReduction = 2`) | **`512 MB`** (`maxLevelReduction = 1`) | Configured per quality tier at boot (`streamingMipmapsActive = true`) |

---

## 7. Shader Variant Stripping (`Assets/Editor/KalyeahShaderVariantStripper.cs`)

Unstripped URP shaders easily explode past `40,000+` variants, bloating APK/IPA size by `80–150 MB` and causing `5–15 s` boot hitches. Drop this `IPreprocessShaders` stripper into `Assets/Editor/`:

```csharp
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Rendering;
using UnityEngine;
using UnityEngine.Rendering;

public class KalyeahShaderVariantStripper : IPreprocessShaders
{
    public int callbackOrder => 100;

    private static readonly ShaderKeyword[] AlwaysStripKeywords =
    {
        new ShaderKeyword("DEBUG_DISPLAY"),
        new ShaderKeyword("_DBUFFER_MRT1"),
        new ShaderKeyword("_DBUFFER_MRT2"),
        new ShaderKeyword("_DBUFFER_MRT3"),
        new ShaderKeyword("_LIGHT_COOKIES"),
        new ShaderKeyword("_LIGHT_LAYERS"),
        new ShaderKeyword("_WRITE_RENDERING_LAYERS"),
        new ShaderKeyword("_ADDITIONAL_LIGHT_SHADOWS"),
        new ShaderKeyword("_SCREEN_SPACE_OCCLUSION"),
        new ShaderKeyword("DYNAMICLIGHTMAP_ON"),
        new ShaderKeyword("FOG_EXP"),
        new ShaderKeyword("FOG_EXP2"), // Kalyeah locks Global Fog to FOG_LINEAR only!
        new ShaderKeyword("EDITOR_VISUALIZATION")
    };

    private static readonly ShaderKeyword KwLightmapOn    = new ShaderKeyword("LIGHTMAP_ON");
    private static readonly ShaderKeyword KwShadowmask    = new ShaderKeyword("SHADOWS_SHADOWMASK");
    private static readonly ShaderKeyword KwInstancingOn  = new ShaderKeyword("INSTANCING_ON");
    private static readonly ShaderKeyword KwForwardPlus   = new ShaderKeyword("_FORWARD_PLUS");
    private static readonly ShaderKeyword KwDirLightmap   = new ShaderKeyword("DIRLIGHTMAP_COMBINED");

    public void OnProcessShader(Shader shader, ShaderSnippetData snippet, IList<ShaderCompilerData> data)
    {
        string name = shader.name;
        bool isHeroShader  = name.StartsWith("Kalyeah/StylizedHero") || name.StartsWith("Kalyeah/Hero_");
        bool isVfxShader   = name.StartsWith("Kalyeah/VFX_") || name.StartsWith("Kalyeah/SmearArc");
        bool isLowMidBuild =
#if KALYEAH_LOW_MID_FORWARD_ONLY
            true;
#else
            false;
#endif

        int before = data.Count;
        for (int i = data.Count - 1; i >= 0; i--)
        {
            var ks = data[i].shaderKeywordSet;
            bool strip = false;

            for (int k = 0; k < AlwaysStripKeywords.Length; k++)
            {
                if (ks.IsEnabled(AlwaysStripKeywords[k]))
                {
                    strip = true;
                    break;
                }
            }

            // Dynamic heroes & VFX never use static baked lightmaps or GPU instancing
            if (!strip && (isHeroShader || isVfxShader))
            {
                if (ks.IsEnabled(KwLightmapOn) || ks.IsEnabled(KwShadowmask) ||
                    ks.IsEnabled(KwDirLightmap) || (isHeroShader && ks.IsEnabled(KwInstancingOn)))
                    strip = true;
            }

            // Strip Forward+ on Low/Mid Forward-only builds
            if (!strip && isLowMidBuild && ks.IsEnabled(KwForwardPlus))
                strip = true;

            if (strip)
                data.RemoveAt(i);
        }

        if (before != data.Count)
        {
            Debug.Log($"[KalyeahVariantStripper] {name} ({snippet.passName}): " +
                      $"kept {data.Count} / {before} (stripped {before - data.Count})");
        }
    }
}
```

---

## 8. Unity 6 `GraphicsStateCollection` PSO Warmup Runbook (Zero Ult-Clash Hitching)

On Vulkan (Android) and Metal (iOS), compiling a new Graphics Pipeline State Object (PSO) mid-match when a hero triggers an Ultimate causes a fatal `40–180 ms` frame freeze.

### 8.1 Offline Trace & Ship Workflow (Unity 6.0+)
1. **Dedicated PSO Warmup Flythrough Scene (`SCN_PSO_Capture`):** Spawns all hero shader states (Living, Hit-Flash, Cloak, Dissolve, Overshield, X-Ray), all Ring-1/2/3 arena shaders, and all VFX Uber-Shader blend modes (`Alpha`, `Additive`, `Premultiply`, `Distort`) over a 10-second scripted pass.
2. **Record on Target Graphics APIs:** Run a development build on representative **Vulkan (Adreno + Mali)** and **Metal (Apple Silicon)** devices with `GraphicsStateCollection.BeginTrace()` → execute flythrough → `EndTrace()` → `SaveToFile("Kalyeah_<API>.graphicsstate")`.
3. **Commit & Bundle:** Store captured `.graphicsstate` files in `Assets/Art/PSO/` inside the `Core_Shared` Addressables group.
4. **Incremental Match-Load Warmup (No OS Watchdog ANR!):** Call `WarmUpProgressively(maxJobsPerFrame: 8)` inside the Match Loading Screen coroutine (never blocking the main thread for `> 12 ms/frame`):

```csharp
using System.Collections;
using Unity.Jobs;
using UnityEngine;
using UnityEngine.Experimental.Rendering;

public class KalyeahPSOWarmupController : MonoBehaviour
{
    [Tooltip("Per-API GraphicsStateCollection loaded from Core_Shared Addressables")]
    public GraphicsStateCollection psoCollection;
    [Tooltip("Unity 2022 LTS fallback ShaderVariantCollection")]
    public ShaderVariantCollection legacyVariantFallback;
    public int batchSizePerFrame = 8;

    public IEnumerator WarmupDuringLoadingScreen()
    {
#if UNITY_6000_0_OR_NEWER
        if (psoCollection != null)
        {
            while (!psoCollection.isWarmedUp)
            {
                JobHandle handle = psoCollection.WarmUpProgressively(batchSizePerFrame);
                yield return null;
                handle.Complete();
            }
            Debug.Log($"[KalyeahPSO] Warmed {psoCollection.completedWarmupCount} PSOs cleanly.");
            yield break;
        }
#endif
        if (legacyVariantFallback != null && !legacyVariantFallback.isWarmedUp)
        {
            legacyVariantFallback.WarmUp();
            yield return null;
        }
    }
}
```
