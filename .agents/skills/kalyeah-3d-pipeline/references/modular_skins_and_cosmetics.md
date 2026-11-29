# Kalyeah Modular Hero Skins, Cut-Seam Contracts & Chroma-Tint Pipeline (v4.0)

> **Purpose:** Production architecture for shipping **high-velocity hero cosmetics** (Chromas, Rare/Epic modular swaps, Mythic reskins) on **100% shared `@Clip.fbx` Generic animations** without skin cracks, normal seams, VRAM explosion, or breaking the `<= 2` gameplay SMR/material draw-call ceiling.
>
> **Version:** Kalyeah `v4.0.0` · **Blender Tooling:** `scripts/kalyeah_modular_gear_rig.py` · **Unity Rig:** Shared 62-bone Generic Master Skeleton.

---

## 1. The Four Hero Cosmetic Tiers (VRAM & Engineering Cost Matrix)

| Skin Tier | What Changes | Draw Calls / SMRs | Added Texture VRAM per Skin | Animation Compatibility |
| :--- | :--- | :---: | :---: | :--- |
| **Tier 1: Chroma Tint** *(Zone-Mask)* | `10 KB` Material instance tinting 3 zones via shared `512²` RGBA mask | `<= 2` (identical) | **`~0.17 MiB` shared once** (`0 MiB` per extra chroma!) | 100% shared `@Clip.fbx` |
| **Tier 2: Textured Rare** | New `_BaseMap` + `_MAESMap` (`ASTC 5×5`), same mesh & normal map | `<= 2` (identical) | `~3.4–6.8 MiB` (only loaded if equipped) | 100% shared `@Clip.fbx` |
| **Tier 3: Epic Modular Swap** | Swapped hair/headwear/jacket/cape/boots merged into `SK_Hero_SkinX.fbx` | `<= 2` (`Body` + `GearHair`) | `~12–24 MiB` (replaces base skin in RAM!) | 100% shared `@Clip.fbx` + skin leaf springs |
| **Tier 4: Mythic Overhaul** | Full custom mesh + custom weapon + custom VFX + `AnimatorOverrideController` | `<= 2` Hero + `1` Weapon | `~24 MiB` (replaces base skin in RAM!) | Shared base locomotion + custom Ult/Emote clips |

> **6v6 Mobile Draw-Call Law:** Modular authoring happens in **Blender** (6–8 separate parts) OR via runtime swap assembling into **at most `2` `SkinnedMeshRenderer`s (`SK_Hero_Body` + `SK_Hero_GearHair`)** in combat! Never ship a 6-SMR "paper-doll" character into 6v6 mobile gameplay (6 SMRs × 12 heroes = `72` character draw calls vs. `24`).

---

## 2. Locked Anatomical Cut-Seam Ring Contracts (Zero Cracks, Zero Shading Lines)

Whenever a hero supports modular head/hair, glove/sleeve, torso/legs, or boot/footwear swaps, every modular boundary MUST terminate cleanly on one of **6 locked canonical edge rings** stored inside `assets/templates/kalyeah_base_{kid,agile,heavy}.blend`.

| Seam Ring ID | Anatomical Cut Plane | Locked Vertex Count | Exact Seam-Ring Bone Weights | Boundary Normal Lock |
| :--- | :--- | :---: | :--- | :--- |
| **`SEAM_NECK`** | Base of neck collar (`~82% H`, angled along clavicle) | **`16` verts** | `0.65 neck` + `0.35 upper_chest` | Transferred from uncut bare-body proxy |
| **`SEAM_WRIST_L/R`** | Dorsal wrist crease (`10 mm` proximal to `hand_L/R`) | **`12` verts** | `0.50 lower_arm_twist` + `0.50 hand` | Transferred from uncut bare-body proxy |
| **`SEAM_WAIST`** | Natural belt line (`~59–61% H`, above `hips` pivot) | **`24` verts** | `0.55 spine` + `0.45 hips` | Transferred from uncut bare-body proxy |
| **`SEAM_ANKLE_L/R`** | Just above malleolus (`~6.5% H`, boot cuff line) | **`12` verts** | `0.65 lower_leg` + `0.35 foot` | Transferred from uncut bare-body proxy |

### 2.1 The Three Unbreakable Seam Rules (Zero Cracks During `175°` / `125°` Poses)

1. **Exact Vertex Coordinate & Count Parity:** Both sides of a cut (e.g., upper sleeve cuff and bare forearm at `SEAM_WRIST_L`) MUST share identical vertex positions (`<= 0.05 mm` tolerance) and identical ring count (`12`, `16`, or `24`).
2. **Bit-Identical Seam-Ring Skin Weights:** Copy vertex weights on boundary vertices directly from the locked ring table above (`<= 2` bones per seam vertex, sum `== 1.0000`). If one side weights `0.60/0.40` and the other weights `0.50/0.50`, a black gap tears open the moment the hero sprints!
3. **Locked Boundary Split Normals (`DATA_TRANSFER`):** Before exporting modular skin parts, transfer `CUSTOM_NORMAL` from the uncut watertight bare-body proxy onto the boundary loop vertices of both adjacent pieces. Without locked boundary normals, Unity recalculates split edge normals at the cut ring and paints a sharp horizontal dark shadow band across bare necks/wrists!

---

## 3. Strip-and-Seal Authoring Rules (`kalyeah_modular_gear_rig.py`)

Never leave an entire double-layered bare torso or legs hidden underneath opaque pants, hoodies, or boots — hidden interior polygons waste `25–40%` of your `18k–24k` tri budget and poke through clothing on `LOD1`/`LOD2` decimation!

1. **When to Strip & Seal (Default for Permanent Skin Outfits):**
   - Run `scripts/kalyeah_modular_gear_rig.py --strip-by <outerwear objects> --border-rings 2` (add `--seal-borders` only where an opening exposes the border) to delete all bare-body faces fully occluded (`> 4 mm` inside) by opaque outerwear (`jacket`, `pants`, `boots`, `gloves`).
   - Preserve **`1–2` tucked interior rim loops (`8–12 mm` deep)** inside open collars, rolled sleeves, shorts hems, and boot tops so extreme upward/downward 3P camera angles during backflips never reveal hollow backside voids.
   - Cap/seal hidden open borders cleanly only where silhouette openings expose them (otherwise keep single-sided tucked rims to save triangles).
2. **When to Keep Full Under-Gear Anatomy:**
   - Keep full bare face/ears/toes underneath **toggleable** masks, visors, hats, or removable jackets declared in `<asset>_contract.json` (Phase 0 Grill Q7).
3. **Role-Based Garment Skinning (`kalyeah_modular_gear_rig.py`):**
   - `deform_transfer`: Fitted shirts, pants, sleeves → normalized `<= 4`-bone `DATA_TRANSFER` from warped bare-body proxy.
   - `rigid_single_bone`: Armor plates, buckles, holsters, masks, glasses, badges → **`1.0` single-bone weight** (Anti-Rubber Law — rigid hardware never bends!).
   - `leaf_chain_only`: Capes, coat tails, sashes, ribbons → weighted exclusively to `def_cape_*` / `def_cloth_*` + anchor (`upper_chest` / `hips`), with **`0.0` leg weight bleed** guaranteed.
   - `foot_toe_split`: Boots & sandals → sharp weighted split across the ball of the foot (`foot_L/R` vs. `toe_L/R`) so stylized chunky soles bend naturally at the toe box without squashing the heel.

---

## 4. Unity Generic Runtime `SkinnedMeshRenderer.bones` Rebinding & Skin Leaf Chains

When swapping modular meshes at runtime (e.g., Hero Locker preview or Epic skin swap onto a persistent Hero root rig), **never instantiate a duplicate `Animator` or duplicate 62-bone skeleton**. Rebind the incoming skin's `SkinnedMeshRenderer` directly onto the active Hero's master Generic `Armature`, and graft ONLY skin-specific leaf chains (`def_cape_*`, `def_hair_*`, `def_cloth_*`).

### 4.1 How Skin-Specific Leaf Chains Work Without Breaking `@Clip.fbx`

- **Shared Core Animations:** Every `@Clip.fbx` targets the **62 canonical core bone paths** (`root/hips/spine/...`). Unity's `Generic` `Avatar` binds curves strictly by relative transform path.
- **Adding Unique Hair/Cape Bones on an Epic Skin:** Suppose the base hero has short hair (`0` hair bones), while Epic Skin B has twin-tails (`def_hair_L_01..03`, `def_hair_R_01..03`) and a flowing scarf (`def_cloth_scarf_01..03`).
  1. Keep all 62 core bone names and paths **100% identical** in Skin B's FBX.
  2. Parent Skin B's extra leaf chains (`<= 12` total) under canonical exposed anchors (`head`, `upper_chest`, `hips`).
  3. At runtime, graft those leaf bone GameObjects under the Hero's exposed `head` / `upper_chest` / `hips` transforms, rebind `smr.bones`, and let `Magica Cloth 2` drive them procedurally!
  4. **Result:** Every single base `@Clip.fbx` animation plays with **zero errors and zero re-exporting**, while the Epic skin's unique hair/cape physics come alive automatically!
- **Important `Optimize Game Objects` Note:** Any bone that will serve as a dynamic skin-graft anchor (`head`, `upper_chest`, `hips`, `hand_L`, `hand_R`) or receive runtime modular rebinding MUST remain listed in `KalyeahAssetPostprocessor.cs`'s `extraExposedTransformPaths` (or keep `optimizeGameObjects = false` on modular-assembled Lobby rigs while baking full-FBX Epic skins with `optimizeGameObjects = true` for combat matches!).

### 4.2 Drop-In Runtime Rebinding Helper (`KalyeahModularSkinBinder.cs`)

```csharp
using System.Collections.Generic;
using UnityEngine;

namespace Kalyeah.Character
{
    /// <summary>
    /// Rebinds a modular skin SkinnedMeshRenderer onto an active Kalyeah Generic Armature
    /// without duplicating the Animator or breaking shared @Clip.fbx playback.
    /// Supports grafting skin-specific leaf chains (def_hair_*, def_cape_*, def_cloth_*).
    /// </summary>
    public static class KalyeahModularSkinBinder
    {
        private static readonly string[] LeafPrefixes =
        {
            "def_hair_", "def_cape_", "def_cloth_", "def_strap_"
        };

        public static bool RebindToMasterRig(
            SkinnedMeshRenderer targetSmr,
            Transform masterArmatureRoot,
            List<Transform> outGraftedLeaves = null)
        {
            if (!targetSmr || !masterArmatureRoot) return false;

            // 1. Index all active transforms in the Hero's master skeleton
            var masterMap = new Dictionary<string, Transform>(96);
            foreach (Transform t in masterArmatureRoot.GetComponentsInChildren<Transform>(true))
            {
                if (!masterMap.ContainsKey(t.name))
                    masterMap.Add(t.name, t);
            }

            Transform[] srcBones = targetSmr.bones;
            var remapped = new Transform[srcBones.Length];

            // 2. Remap canonical 62 bones directly; graft skin-specific dynamic leaf bones
            for (int i = 0; i < srcBones.Length; i++)
            {
                Transform sb = srcBones[i];
                if (!sb) continue;

                if (masterMap.TryGetValue(sb.name, out Transform masterBone))
                {
                    remapped[i] = masterBone;
                    continue;
                }

                if (IsDynamicLeaf(sb.name) && sb.parent != null &&
                    masterMap.TryGetValue(sb.parent.name, out Transform anchor))
                {
                    // Reparent skin-specific leaf chain onto master rig anchor (preserving bind pose!)
                    Vector3 lPos = sb.localPosition;
                    Quaternion lRot = sb.localRotation;
                    Vector3 lScale = sb.localScale;
                    sb.SetParent(anchor, worldPositionStays: false);
                    sb.localPosition = lPos;
                    sb.localRotation = lRot;
                    sb.localScale = lScale;

                    masterMap[sb.name] = sb;
                    remapped[i] = sb;
                    outGraftedLeaves?.Add(sb);
                }
                else
                {
                    Debug.LogError(
                        $"[KalyeahSkinBinder] Missing '{sb.name}' on '{masterArmatureRoot.name}'.");
                    return false;
                }
            }

            targetSmr.bones = remapped;
            if (masterMap.TryGetValue("hips", out Transform hips))
                targetSmr.rootBone = hips;

            // 3. Expand localBounds for acrobatic flips/capes so Unity never false-culls SMR
            Bounds b = targetSmr.localBounds;
            b.Expand(new Vector3(0.6f, 0.8f, 0.6f));
            targetSmr.localBounds = b;
            return true;
        }

        private static bool IsDynamicLeaf(string boneName)
        {
            for (int i = 0; i < LeafPrefixes.Length; i++)
                if (boneName.StartsWith(LeafPrefixes[i])) return true;
            return false;
        }
    }
}
```

---

## 5. Optional RGBA Zone-Mask Chroma-Tint Shader (10 KB Skins, Zero 2K VRAM Duplication!)

Shipping 6 color chromas per hero across a 20-hero roster by duplicating `2048²` `_BaseMap` textures burns `> 400 MiB` of download size and triggers mobile OOM spikes in Hero Select. Instead, author **one `512²` linear RGBA Zone Mask (`T_<Hero>_ChromaMask.png`, `sRGB = OFF`, `ASTC 6×6` = `~170 KB`)** and drive infinite chroma variants via **`10 KB` SRP-Batcher Material instances**!

### 5.1 RGBA Zone Mask Channel Contract

| Channel | Mask Target | Recommended Usage |
| :---: | :--- | :--- |
| **`R`** | **Primary Zone (60%)** | Jacket, bodysuit, main armor chassis |
| **`G`** | **Secondary Zone (30%)** | Pants, trim bands, cape lining, collar |
| **`B`** | **Accent Zone (10%)** | High-chroma hero stripes, emblems, shoe highlights |
| **`A`** | **Protected / Un-Tinted Mask** | **`1.0` = LOCKED** (skin, eyes, natural hair, bare steel) — **NEVER tinted by chroma!** |

### 5.2 Drop-In SRP-Batcher Chroma-Tint HLSL Function

Add these properties to `UnityPerMaterial` (keeping `CBUFFER` identical across `ForwardLit`, `ShadowCaster`, and `DepthOnly`!) and call `ApplyKalyeahChromaTint()` right after sampling `_BaseMap` in `Kalyeah_StylizedHero_URP.shader` (compile behind `#pragma shader_feature_local_fragment _KALYEAH_CHROMA_TINT` so non-chroma heroes pay `0` extra ALU!):

```hlsl
// Inside CBUFFER_START(UnityPerMaterial):
half4 _ChromaZoneR;      // Primary cloth target tint (linear RGB)
half4 _ChromaZoneG;      // Secondary trim target tint (linear RGB)
half4 _ChromaZoneB;      // High-chroma focal accent tint (linear RGB)
half  _ChromaStrength;   // 0.0 = off, 1.0 = full chroma remap

// TEXTURE2D(_ChromaMaskMap); SAMPLER(sampler_ChromaMaskMap); // 512x512 Linear ASTC 6x6

inline half3 ApplyKalyeahChromaTint(half3 baseAlbedo, float2 uv)
{
    half4 m = SAMPLE_TEXTURE2D(_ChromaMaskMap, sampler_ChromaMaskMap, uv);
    half protect = m.a; // 1.0 = skin/eyes/hair untouched!

    // Preserve VALORANT baked shading, vertical gradient & Asaro bevel luminance
    half luma = dot(baseAlbedo, half3(0.2126h, 0.7152h, 0.0722h));
    half3 neutralLift = max(luma * 1.45h, half3(0.08h, 0.08h, 0.08h));

    half3 tinted = baseAlbedo;
    tinted = lerp(tinted, saturate(neutralLift * _ChromaZoneR.rgb), m.r);
    tinted = lerp(tinted, saturate(neutralLift * _ChromaZoneG.rgb), m.g);
    tinted = lerp(tinted, saturate(neutralLift * _ChromaZoneB.rgb), m.b);

    // Enforce VALORANT [38, 235] sRGB dynamic range guard (~[0.019, 0.83] linear)
    tinted = clamp(tinted, half3(0.02h, 0.02h, 0.02h), half3(0.84h, 0.84h, 0.84h));
    return lerp(baseAlbedo, tinted, _ChromaStrength * (1.0h - protect));
}
```

**Why Luminance-Preserving Remap Beats Raw Color Multiply:** Raw `baseAlbedo * _Tint` turns red cloth muddy black when tinted blue (`(0.8, 0.1, 0.1) * (0.1, 0.3, 0.9) = (0.08, 0.03, 0.09)`!). Re-projecting the baked Rec.709 luminance (`luma`) onto the new chroma color keeps every Asaro bevel highlight, Riot vertical gradient, and fold shadow razor-crisp in **any** color scheme — while preserving **`>= 15%` grayscale value separation** across zones!
