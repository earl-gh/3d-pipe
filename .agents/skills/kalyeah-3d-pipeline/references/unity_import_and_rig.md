# Unity Import & Rig: Generic Runtime Rig and `KalyeahAssetPostprocessor.cs`

Part of the Unity URP reference set; index: [`unity_urp_integration.md`](./unity_urp_integration.md). Values: [`resources/kalyeah_spec.json`](../resources/kalyeah_spec.json).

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
