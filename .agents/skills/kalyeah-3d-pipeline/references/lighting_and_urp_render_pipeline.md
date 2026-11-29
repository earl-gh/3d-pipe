# Kalyeah Lighting, URP Render Pipeline & Lookdev Reference (`v4.0.0`)

Complete Unity (`2022 LTS` / `Unity 6`) URP Mobile rendering architecture, lighting tier locks, Progressive GPU Lightmapper calibration, aerial flight probe grids, skybox/fog synchronization, and automated Lookdev / Lobby / Portrait baking tools for **Kalyeah v4.0.0**.

---

## 1. Locked URP Asset Matrix (`URP_Low`, `URP_Mid`, `URP_Flagship`, `URP_Lobby`)

Every Kalyeah build ships **four explicit `UniversalRenderPipelineAsset` presets**. Never edit a single shared URP asset ad-hoc across tiers!

| URP Setting | `URP_Low` (`4 GB` Low-End) | `URP_Mid` (`4 GB` Mid-Range) | **`URP_Flagship` (6–8 GB Target)** | **`URP_Lobby` (Hero Select / MVP)** |
| :--- | :---: | :---: | :---: | :---: |
| **Rendering Path** | **`Forward`** | **`Forward`** | **`Forward+`** | **`Forward+`** |
| **Render Scale** | `0.75` | `0.85` | `1.00` | `1.00` |
| **MSAA** | `Disabled` | `2×` | `4×` | `4×` |
| **HDR Output** | `OFF` (LDR) | `OFF` (LDR) | `ON` (`R11G11B10F`) | `ON` (`R11G11B10F`) |
| **`RequireDepthTexture`** | **`OFF`** | **`OFF`** | **`OFF`** | **`OFF`** |
| **`RequireOpaqueTexture`** | **`OFF`** | **`OFF`** | **`OFF`** | **`OFF`** |
| **Native RenderPass (TBDR)** | `ON` | `ON` | `ON` | `ON` |
| **SRP Batcher / Dyn. Batch** | `ON` / `OFF` | `ON` / `OFF` | `ON` / `OFF` | `ON` / `OFF` |
| **Main Light Shadow Atlas** | `1024²` | `1024²` | `2048²` | `2048²` |
| **CSM Cascades & Splits** | `1` (`100%`) | `2` (`35% / 100%`) | `2` (`30% / 100%`) | `2` (`40% / 100%`) |
| **Max Shadow Distance** | `25 m` | `35 m` | `45 m` | **`6.0 m`** (Ultra-crisp close-up) |
| **Soft Shadows** | `OFF` (Hard) | `Low` (4-tap PCF) | `Low` (4-tap PCF) | `Medium` (PCF) |
| **Additional Lights** | `Disabled` (`0`) | `Per Pixel` (`2` max) | **`Forward+ Clustered`** (up to `32`) | **`Forward+ Clustered`** (`4` studio) |
| **Additional Light Shadows** | `OFF` | `OFF` | `OFF` | `OFF` (Key Dir Light casts shadows) |
| **Reflection Probe Blending** | `OFF` | `OFF` | `ON` (Box Projection) | `ON` (Studio IBL) |
| **Gameplay/Lobby ASTC** | `1K ASTC 6×6` (SD) | `1K ASTC 6×6` (SD) | `2K` Body / `1–2K` Gear (`4×4` N, `5×5` B/M) | **`2K ASTC 4×4`** (Unloaded on match) |
| **Mobile Bloom** | `OFF` | `ON` (`3` iters, Fast) | `ON` (`4` iters, Fast) | `ON` (`4` iters, Subtle `0.22`) |
| **Target Frame Rate** | `60 FPS` | `60 FPS` | `60–120 FPS` sustained | `60 FPS` |

> [!CAUTION]
> **Why `RequireDepthTexture = OFF` and `RequireOpaqueTexture = OFF` Are Non-Negotiable:**
> Turning on either flag in a mobile URP Asset forces TBDR GPUs (Apple Silicon, ARM Mali, Qualcomm Adreno) to execute a full-scene `DepthOnly` pass or `CopyColor` resolve pass, flushing on-chip tile memory to external DRAM every frame (`+1.8–3.5 ms` GPU cost and massive thermal drain). Zero Kalyeah gameplay shaders — including Water, Decals, Cloak, and VFX — depend on `_CameraDepthTexture` or `_CameraOpaqueTexture`!

---

## 2. Progressive GPU Lightmapper & Mixed Lighting Contract

Static Ring-1 architecture receives crisp baked bounce GI and long-distance sun shadows via Unity's **Progressive GPU Lightmapper**, keeping dynamic shadow draw calls tightly capped within `25–45 m`.

### 2.1 Mixed Lighting Mode Selection (`Shadowmask` vs. `Subtractive` vs. `Baked Indirect`)

| Lighting Mode | Assigned Tiers | Runtime Cost | Visual Behavior & Kalyeah Verdict |
| :--- | :---: | :---: | :--- |
| **`Shadowmask`** *(Distance Shadowmask)* | **`URP_Flagship`** | `+1` lightmap mask fetch on static meshes | **LOCKED FLAGSHIP.** Full real-time dynamic shadows + specular inside `45 m` CSM range, transitioning seamlessly to baked `Shadowmask` shadows across `45–80 m` Ring-1 architecture (`Kalyeah_Env_TrimSheet_URP`). |
| **`Subtractive`** | **`URP_Low`**, **`URP_Mid`** (`4 GB`) | Lowest (`0` extra mask texture) | **LOCKED 4 GB TIERS.** Bakes direct sun shadows directly into the GI lightmap; dynamic heroes still cast real-time shadows tinted by `Realtime Shadow Color` (`#6A5872` warm-cool *VALORANT* shadow hue). |
| **`Baked Indirect`** | **REJECTED** | Highest (forces real-time shadows to `80 m+`) | **BANNED ON MOBILE.** Eliminates baked shadows beyond CSM cutoff, causing distant buildings to lose sun shadows unless expensive 4-cascade `80 m` CSM is enabled. |

### 2.2 Locked Lightmap `texels/m` Density Table & Bake Settings

| Geometry Zone | Target `texels/m` | `Scale In Lightmap` | `Contribute GI` | Notes |
| :--- | :---: | :---: | :---: | :--- |
| **Hero Cover & Focal Landmarks (`0–25 m`)** | **`24`** | `1.5` | **ON** | Razor-sharp tactical shadow transitions around focal cover & bomb/capture sites. |
| **Ring-1 Combat Floors & Modular Walls (`4 m` Kit)** | **`16`** | `1.0` | **ON** | Preserves calm *VALORANT* Areas of Rest; uses Blender `UV1` (`UVMap_Lightmap`). |
| **Upper Facades, High Roofs (`Z > 6 m`) & Borders** | **`8`** | `0.50` | **ON** | Saves lightmap atlas sheets for aerial rooftops (`1K` Low/Mid, `2K` Flagship). |
| **Small Static Props (`< 0.8 m` bounds)** | `0` (Light Probes) | `0.0` | **OFF** | Light via Light Probes — never waste lightmap texels on trash cans or crates! |
| **Breakable / Destructible Cover (`_Breakable`)** | **`0` (STRICT)** | `0.0` | **OFF** | **NEVER bake lightmaps onto breakables** (leaves permanent black shadow ghosts after shattering!). Light via Light Probes + `VC.A` contact AO. |
| **Foliage, Ring-2 & Ring-3 Vistas** | **`0` (STRICT)** | `0.0` | **OFF** | Ring-2/3 use `Kalyeah_Vista_UnlitFog_URP` (`<= 16` draw calls). |

**Locked Progressive GPU Lightmapper Settings:**
- **Lightmapper:** `Progressive GPU` (OptiX / OpenImageDenoise `OIDN` denoiser for Direct, Indirect, and AO).
- **Direct / Indirect / Env Samples:** `32 / 256 / 128`, **Max Bounces:** `2`, **Ambient Occlusion:** `ON` (`Max Distance = 1.5 m`, `Indirect = 1.0`, `Direct = 0.25` — subtle warm crevice grounding without blackening corners).
- **Max Lightmap Size:** `1024 × 1024` (`URP_Low` / `URP_Mid`) / `2048 × 2048` (`URP_Flagship`), **Lightmap Padding:** `4 texels` (aligned with `kalyeah_env_qa_and_export.py` `UVMap_Lightmap` `>= 3 px` margin), **Budget Cap:** `<= 42 MiB` (`4 GB` SD) / `<= 84 MiB` (Flagship).
- **Directional Mode:** `Non-Directional` on Low/Mid (halves lightmap VRAM); `Directional` optional on Flagship only if RAM headroom allows.

---

## 3. Box-Projected Reflection Probes & `Z = 0..20 m` Aerial Light Probe Volumes

### 3.1 Box-Projected Reflection Probes
Bare metals (`metallic = 1.0` on hero armor/weapons and trim bevels) and `VC.B` wet street puddles (`Smoothness = 0.90`) rely on `GlossyEnvironmentReflection(...)` so they never turn pure black in shadow:
1. **Per-Zone Placement:** Place `1` baked `ReflectionProbe` per distinct lighting zone (Interior Corridor, Market Hall, Sunlit Courtyard, Waterfront Plaza) plus `1` global fallback sky probe covering the entire arena (`Importance = 0`).
2. **Box Projection Lock:** Enable **`Box Projection = ON`** on every enclosed/courtyard probe and fit `Box Size` tightly to the room walls (overlapping doorways by `0.5 m`, `Blend Distance = 1.0 m` on `Forward+`).
3. **Mobile Compression Lock:** `Resolution = 128` (corridors) or `256` (hero plazas / waterfront), `HDR = ON`, `Type = Baked`, `Refresh Mode = On Awake` (**NEVER `Every Frame`!**), compressed to `ASTC 6×6` (`~85 KiB` per `128²` cubemap).

### 3.2 `Z = 0..20 m` Aerial Light Probe Volumes (Mandatory for Vertical 3P Flight)
Traditional flat-arena shooters only place Light Probes near eye level (`Y = 1.5 m`). In Kalyeah's *Marvel Rivals*-inspired vertical combat (double-jumps, wall-climbs, aerial flight up to `20 m`), missing upper-air probes cause flying heroes to inherit shadowed street-level lighting!

Author every arena's `LightProbeGroup` (or Unity 6 APV) in **three stacked vertical strata**:

| Vertical Stratum | Height (`Y`) | XZ Spacing | Gameplay Coverage | Leak-Prevention Rule |
| :--- | :---: | :---: | :--- | :--- |
| **Stratum 1: Ground & Cover** | `0.4 m` & `1.8 m` | `2.5 – 3.0 m` | Running, crouching, peaking doorways, breakable cover | Keep probes `>= 0.35 m` outside solid walls/ceilings; double-ring every shadow/sun threshold (`0.5 m` each side). |
| **Stratum 2: Rooftop & Acrobatic** | `4.5 m` & `8.0 m` | `4.0 – 5.0 m` | Double-jumps, high ledges, `>= 4.5 m` interior ceilings, balconies | Place cleanly above and below floor slabs so balconies never bleed interior dark GI upward. |
| **Stratum 3: Aerial Flight Canopy** | `13.0 m` & `20.0 m` | `8.0 – 10.0 m` | Flying heroes, high-arc projectiles, sky-dive Ultimates | Captures clean sunlit sky hemisphere (`WorldNormal.z` bright bias) up to the `20 m` `AerialBlocker` ceiling. |

- **Unity 6 Adaptive Probe Volumes (APV):** Permitted on `URP_Flagship` (Unity 6.0+) with `Min Brick Size = 1 m` (Stratum 1), `3 m` (Stratum 2), `9 m` (Stratum 3) and **`Virtual Offset = ON`** to eliminate dark wall leaks. Keep classic `LightProbeGroup` tetrahedra baked alongside for `URP_Low` / `URP_Mid` zero-overhead fallback.

---

## 4. Fixed Exposure, Neutral/ACES Tonemapping & Mobile Bloom

Competitive hero-shooters demand **100% deterministic brightness** from frame to frame:

| Post-Processing Parameter | Locked Kalyeah Competitive Value | Engineering Rationale |
| :--- | :--- | :--- |
| **Exposure Mode** | **`Fixed Exposure`** (`Post Exposure = 0.0 EV`) | **AUTO-EXPOSURE IS BANNED.** Walking from a dark hallway into a sunlit plaza must NEVER blind the player or shift calibrated `[45, 165]` arena sRGB values! |
| **Tonemapping** | **`Neutral`** *(Primary Locked Default)* | Preserves exact *VALORANT* pastel hues, skin warmth, and colorblind-safe Team/Enemy rim colors without ACES orange-to-yellow/white desaturation shifts. *(If `ACES` is requested for a moody night map, compensate with `Saturation = +8` and re-run CVD contrast QA!)* |
| **Bloom (`URP_Flagship` / `Mid`)** | `Threshold = 1.15`, `Intensity = 0.28`, `Scatter = 0.55`, `High Quality Filtering = OFF`, `Max Iterations = 4` (`3` Mid, `OFF` Low) | Threshold `> 1.1` guarantees matte walls (`<= 1.0`) NEVER glow; only `[HDR]` Ultimate glows, muzzle flashes, and melee smears bloom softly. |
| **Color Adjustments** | `Contrast = +4`, `Saturation = +4`, `Color Filter = #FFFFFF` | Gentle crispness while respecting calibrated albedo bounds (`[38, 235]` heroes / `[45, 165]` arena). |
| **BANNED Mobile Post-FX** | SSAO, SSR, Motion Blur, Depth of Field (gameplay), Chromatic Aberration, Film Grain, Volumetric Fog | Preserves `60–120 FPS` sustained thermal envelope and razor-sharp competitive readability at `420 px` mobile scale. |

---

## 5. Skyboxes, Stylized Cloud Domes & Unified Global Atmospheric Fog

### 5.1 6-Sided Cubemap vs. Equirectangular Zenith-Pinch Warning
Because players frequently aim straight upward (`+75°..+90°` pitch) to track airborne heroes, **NEVER use an Equirectangular (Panoramic 2:1) Skybox texture!** Equirectangular projection crushes horizontal pixels into a tight singularity directly overhead, causing visible **zenith pinch artifacts and ASTC block swirls** behind flying targets.

Use one of Kalyeah's two approved sky architectures:
1. **Option A — 6-Sided Cubemap Skybox (`512²` or `1024²` per face, `ASTC 5×5`, `Wrap = Clamp`, `Mipmaps = OFF`):** Uniform angular texel density straight overhead with zero pole distortion.
2. **Option B — Procedural 3-Band Stylized Gradient Skybox + Separate Stylized Cloud Dome (`Recommended`, `<= 1,200` tris, `1` draw call):** Zero skybox VRAM, instant per-map horizon color sync with Global Fog, and crisp painted low-elevation clouds (`0°–35°` horizon band) leaving the **upper sky canopy (`35°–90°` zenith) calm, low-frequency, and uncluttered** so flying hero silhouettes pop instantly!

```hlsl
Shader "Kalyeah/Skybox_Gradient_URP"
{
    Properties
    {
        _ZenithColor("Upper Sky Zenith (Calm for Flight)", Color) = (0.20, 0.44, 0.78, 1.0)
        _HorizonColor("Horizon Color (Match RenderSettings.fogColor)", Color) = (0.58, 0.72, 0.86, 1.0)
        _GroundColor("Lower Hemisphere Ground", Color) = (0.36, 0.44, 0.54, 1.0)
        _HorizonPower("Horizon Band Sharpness", Range(0.5, 4.0)) = 1.65
        [HDR] _SunGlowColor("Stylized Sun Halo", Color) = (1.0, 0.90, 0.72, 1.0)
        _SunGlowPower("Sun Halo Tightness", Range(16.0, 256.0)) = 96.0
    }
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _ZenithColor;
                half4 _HorizonColor;
                half4 _GroundColor;
                half  _HorizonPower;
                half4 _SunGlowColor;
                half  _SunGlowPower;
            CBUFFER_END

            struct Attributes { float4 posOS : POSITION; };
            struct Varyings   { float4 posCS : SV_POSITION; float3 dirWS : TEXCOORD0; };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                OUT.posCS = TransformObjectToHClip(IN.posOS.xyz);
                OUT.dirWS = IN.posOS.xyz;
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                half3 d = half3(normalize(IN.dirWS));
                half up = saturate(d.y);
                half down = saturate(-d.y);
                half3 sky = lerp(_HorizonColor.rgb, _ZenithColor.rgb, pow(up, 1.0h / _HorizonPower));
                sky = lerp(sky, _GroundColor.rgb, saturate(down * 3.0h));
                Light mainLight = GetMainLight();
                half sunDisc = pow(saturate(dot(d, half3(mainLight.direction))), _SunGlowPower);
                return half4(sky + _SunGlowColor.rgb * sunDisc * 0.65h, 1.0h);
            }
            ENDHLSL
        }
    }
}
```

### 5.2 Unified Global Atmospheric Fog Contract
Every visible ring in Kalyeah (`Ring-1` → `Ring-2` → `Ring-3` → `Skybox`) MUST share one mathematical horizon color so no hard seam ever cuts across the world:

| Fog Parameter | Locked Arena Value | Synced Shaders |
| :--- | :--- | :--- |
| **Unity Fog Mode** | **`Linear` (`FOG_LINEAR` only)** | `FOG_EXP` & `FOG_EXP2` are stripped by `KalyeahShaderVariantStripper.cs`! |
| **Fog Color (`RenderSettings.fogColor`)** | Exact match to **Skybox Horizon Color** & Vista `_HorizonFogColor` | Synced automatically via `KalyeahLookdevRigBuilder` / Map Lighting Profile. |
| **Fog Start / End Distance** | **`Start = 28 m`**, **`End = 165 m`** | `0%` haze inside close-quarters duels (`< 28 m`); smooth merge into Ring-2 (`80–300 m`) and Ring-3 (`300 m–2 km`). |
| **World Shaders (`100%` Fog)** | Full `MixFog(col, fogFactor)` | `Kalyeah_Env_TrimSheet_URP`, `Kalyeah_Env_TriVertexBlend_URP`, `Kalyeah_Foliage_WindCard_URP`, `Kalyeah_StylizedWater_URP`, `Kalyeah_Decal_Mesh_URP`. |
| **Vista Shader (`Ring-2 / Ring-3`)** | Vertex-Color `VC.G` radial haze + `VC.R` valley height fog → `_HorizonFogColor` | `Kalyeah_Vista_UnlitFog_URP` (`<= 16` draw calls total for Ring 2 + Ring 3). |
| **Hero Fog Clamp (`Competitive Guard`)** | **`_MaxHeroFogFactor = 0.35`** | `Kalyeah_StylizedHero_URP` caps fog washout on heroes so enemy silhouettes stay high-contrast against fogged `45 m` walls! |

---

## 6. In-Engine Lookdev Rig, Lobby Stage & Portrait Baker (`Assets/Editor/KalyeahLookdevRigBuilder.cs`)

Every hero, weapon, and trim sheet MUST pass in-engine inspection inside Unity URP using three standardized lighting rigs, physical Macbeth/grey/chrome calibration spheres, a `6-Hero MVP Podium` (`6 × 24k = 144k` hero tris + `<= 15k` stage = `<= 159k` tris, `URP_Lobby` `0–6 m` shadow frustum, `2K ASTC 4×4` released on match load), and automated UI Portrait baking (`ASTC 4×4`, `ignoreMipmapLimit = true`).

```csharp
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static class KalyeahLookdevRigBuilder
{
    private const string PortraitOutDir = "Assets/Art/UI/Portraits";

    [MenuItem("Kalyeah/Lookdev/1. Build Lookdev Calibration + Lobby Rig")]
    public static void BuildLookdevAndLobbyScene()
    {
        GameObject root = GameObject.Find("Kalyeah_Lookdev_Root");
        if (root != null) Object.DestroyImmediate(root);
        root = new GameObject("Kalyeah_Lookdev_Root");

        // 1. Three Standardized URP Gameplay Lighting Rigs (toggle active to validate lookdev)
        CreateLightRig(root.transform, "Rig_01_DaylightNoon",
            new Vector3(52f, -35f, 0f), new Color(1.00f, 0.96f, 0.89f), 1.35f,
            new Color(0.54f, 0.68f, 0.84f), active: true);

        CreateLightRig(root.transform, "Rig_02_OvercastNeutral",
            new Vector3(68f, -15f, 0f), new Color(0.92f, 0.95f, 1.00f), 0.85f,
            new Color(0.60f, 0.64f, 0.70f), active: false);

        CreateLightRig(root.transform, "Rig_03_GoldenHourRim",
            new Vector3(22f, 140f, 0f), new Color(1.00f, 0.76f, 0.52f), 1.45f,
            new Color(0.42f, 0.48f, 0.66f), active: false);

        // 2. Dedicated Hero Lobby / Showcase 3-Point Rig (0-6m tight shadows, 36deg portrait lens)
        Transform lobby = new GameObject("Rig_04_LobbyShowcase_3Point").transform;
        lobby.SetParent(root.transform);
        CreateDirLight(lobby, "Lobby_Key_45deg",   new Vector3(32f, -42f, 0f), new Color(1.00f, 0.95f, 0.88f), 1.30f, LightShadows.Soft);
        CreateDirLight(lobby, "Lobby_Fill_Cool",   new Vector3(18f,  58f, 0f), new Color(0.62f, 0.78f, 1.00f), 0.45f, LightShadows.None);
        CreateDirLight(lobby, "Lobby_BackRim",     new Vector3(26f, 160f, 0f), new Color(0.88f, 0.94f, 1.00f), 0.95f, LightShadows.None);
        lobby.gameObject.SetActive(false);

        // 3. Macbeth / 18% Middle-Grey / Chrome Calibration Spheres + Calm Ring-1 Wall Backdrop
        Transform cal = new GameObject("Calibration_Chart_And_Spheres").transform;
        cal.SetParent(root.transform);
        cal.position = new Vector3(-2.4f, 1.4f, 1.5f);
        CreateCalibrationSphere(cal, "Cal_18PctGrey_sRGB118", new Vector3(0.0f, 0f, 0f),
            new Color(0.18f, 0.18f, 0.18f), metallic: 0f, smoothness: 0.15f);
        CreateCalibrationSphere(cal, "Cal_Chrome_IBL", new Vector3(0.6f, 0f, 0f),
            Color.white, metallic: 1f, smoothness: 1.0f);
        CreateCalibrationSphere(cal, "Cal_White_sRGB235", new Vector3(1.2f, 0f, 0f),
            new Color(0.82f, 0.82f, 0.82f), metallic: 0f, smoothness: 0.15f);
        CreateMacbethStrip(cal, new Vector3(0.0f, -0.55f, 0f));

        GameObject wall = GameObject.CreatePrimitive(PrimitiveType.Cube);
        wall.name = "Ring1_CalmBackdrop_sRGB115";
        wall.transform.SetParent(root.transform);
        wall.transform.position = new Vector3(0f, 2.5f, 4.0f);
        wall.transform.localScale = new Vector3(14f, 5f, 0.25f);
        SetSimplePbr(wall, new Color(0.17f, 0.18f, 0.20f), 0f, 0.15f); // Calm sRGB ~115

        // 4. 6-Hero MVP Podium & Roster Scale Lineup Pedestals (1.5m spacing; Kid 1.50m / Agile 1.75m / Heavy 2.02m)
        Transform podium = new GameObject("MVP_6Hero_Podium_Anchors").transform;
        podium.SetParent(root.transform);
        float[] xOffsets = { -3.75f, -2.25f, -0.75f, 0.75f, 2.25f, 3.75f };
        float[] zOffsets = { 0.85f, 0.35f, 0.0f, 0.0f, 0.35f, 0.85f };
        for (int i = 0; i < 6; i++)
        {
            GameObject slot = new GameObject($"MVP_Hero_Slot_{i + 1:00}");
            slot.transform.SetParent(podium);
            slot.transform.position = new Vector3(xOffsets[i], 0f, zOffsets[i]);
        }

        // 5. Calibrated 36deg Vertical-FOV Lobby / Portrait Camera
        GameObject camGo = new GameObject("Kalyeah_PortraitBake_Camera");
        camGo.transform.SetParent(root.transform);
        camGo.transform.position = new Vector3(0f, 1.48f, -2.35f);
        camGo.transform.LookAt(new Vector3(0f, 1.45f, 0f));
        Camera cam = camGo.AddComponent<Camera>();
        cam.fieldOfView = 36f; // Telephoto portrait lens (zero wide-angle nose distortion!)
        cam.clearFlags = CameraClearFlags.SolidColor;
        cam.backgroundColor = new Color(0f, 0f, 0f, 0f);
        cam.allowHDR = true;
        cam.allowMSAA = true;

        // Lock Global Linear Fog to calm daylight horizon
        RenderSettings.fog = true;
        RenderSettings.fogMode = FogMode.Linear;
        RenderSettings.fogColor = new Color(0.58f, 0.72f, 0.86f, 1f);
        RenderSettings.fogStartDistance = 28f;
        RenderSettings.fogEndDistance = 165f;

        Debug.Log("[KalyeahLookdev] Built 3 Gameplay Rigs, Lobby 3-Point Rig, Calibration Spheres, 6-Hero MVP Podium, and 36deg Portrait Camera.");
    }

    [MenuItem("Kalyeah/Lookdev/2. Bake Selected Hero UI Portraits (512 + 256 ASTC 4x4)")]
    public static void BakeSelectedHeroPortraits()
    {
        GameObject hero = Selection.activeGameObject;
        Camera cam = GameObject.Find("Kalyeah_PortraitBake_Camera")?.GetComponent<Camera>();
        if (hero == null || cam == null)
        {
            Debug.LogError("[KalyeahLookdev] Select a Hero GameObject and run 'Build Lookdev Calibration + Lobby Rig' first.");
            return;
        }

        Directory.CreateDirectory(PortraitOutDir);
        string safeHero = hero.name.Replace(" ", "_");
        BakePortraitPng(cam, $"{PortraitOutDir}/UI_Portrait_{safeHero}_512.png", 512);
        BakePortraitPng(cam, $"{PortraitOutDir}/UI_Icon_{safeHero}_256.png", 256);
        AssetDatabase.Refresh();
        Debug.Log($"[KalyeahLookdev] Baked 512px & 256px transparent portraits for '{safeHero}' with ASTC 4x4 + ignoreMipmapLimit=true.");
    }

    private static void BakePortraitPng(Camera cam, string outAssetPath, int size)
    {
        var rt = new RenderTexture(size, size, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4 };
        var prevTarget = cam.targetTexture;
        var prevActive = RenderTexture.active;
        try
        {
            cam.targetTexture = rt;
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false, false);
            tex.ReadPixels(new Rect(0, 0, size, size), 0, 0);
            tex.Apply();
            File.WriteAllBytes(outAssetPath, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
        }
        finally
        {
            cam.targetTexture = prevTarget;
            RenderTexture.active = prevActive;
            rt.Release();
            Object.DestroyImmediate(rt);
        }

        AssetDatabase.ImportAsset(outAssetPath, ImportAssetOptions.ForceUpdate);
        if (AssetImporter.GetAtPath(outAssetPath) is TextureImporter ti)
        {
            ti.textureType = TextureImporterType.Sprite;
            ti.sRGBTexture = true;
            ti.alphaIsTransparency = true;
            ti.mipmapEnabled = false;
            ti.ignoreMipmapLimit = true; // Crisp HUD icons even on Low/Mid 4GB SD tiers!
            ti.isReadable = false;
            foreach (string plat in new[] { "Android", "iPhone" })
            {
                ti.SetPlatformTextureSettings(new TextureImporterPlatformSettings
                {
                    name = plat, overridden = true, maxTextureSize = size,
                    format = TextureImporterFormat.ASTC_4x4, compressionQuality = 80
                });
            }
            ti.SaveAndReimport();
        }
    }

    private static void CreateLightRig(Transform parent, string name, Vector3 euler, Color sunCol, float sunInt, Color skyAmb, bool active)
    {
        Transform rig = new GameObject(name).transform;
        rig.SetParent(parent);
        CreateDirLight(rig, "Sun_MainLight", euler, sunCol, sunInt, LightShadows.Soft);
        rig.gameObject.SetActive(active);
        if (active) RenderSettings.ambientLight = skyAmb;
    }

    private static void CreateDirLight(Transform parent, string name, Vector3 euler, Color col, float intensity, LightShadows shadows)
    {
        GameObject go = new GameObject(name);
        go.transform.SetParent(parent);
        go.transform.eulerAngles = euler;
        Light l = go.AddComponent<Light>();
        l.type = LightType.Directional;
        l.color = col;
        l.intensity = intensity;
        l.shadows = shadows;
    }

    private static void CreateCalibrationSphere(Transform parent, string name, Vector3 localPos, Color col, float metallic, float smoothness)
    {
        GameObject s = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        s.name = name;
        s.transform.SetParent(parent);
        s.transform.localPosition = localPos;
        s.transform.localScale = Vector3.one * 0.42f;
        SetSimplePbr(s, col, metallic, smoothness);
    }

    private static void CreateMacbethStrip(Transform parent, Vector3 localOrigin)
    {
        // Key ColorChecker calibration swatches (Dark Skin, Light Skin, Blue Sky, Foliage, Red, Yellow, Neutral 5)
        Color[] swatches =
        {
            new Color(0.45f, 0.32f, 0.27f), new Color(0.76f, 0.58f, 0.51f),
            new Color(0.36f, 0.48f, 0.62f), new Color(0.35f, 0.43f, 0.26f),
            new Color(0.69f, 0.21f, 0.24f), new Color(0.91f, 0.78f, 0.12f),
            new Color(0.48f, 0.48f, 0.48f)
        };
        for (int i = 0; i < swatches.Length; i++)
        {
            GameObject q = GameObject.CreatePrimitive(PrimitiveType.Cube);
            q.name = $"Macbeth_Patch_{i:00}";
            q.transform.SetParent(parent);
            q.transform.localPosition = localOrigin + new Vector3(i * 0.22f, 0f, 0f);
            q.transform.localScale = new Vector3(0.19f, 0.19f, 0.02f);
            SetSimplePbr(q, swatches[i], 0f, 0.12f);
        }
    }

    private static void SetSimplePbr(GameObject go, Color col, float metallic, float smoothness)
    {
        Shader sh = Shader.Find("Universal Render Pipeline/Lit");
        if (sh == null) return;
        Material m = new Material(sh) { color = col };
        m.SetFloat("_Metallic", metallic);
        m.SetFloat("_Smoothness", smoothness);
        go.GetComponent<Renderer>().sharedMaterial = m;
    }
}
```
