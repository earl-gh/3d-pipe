# Unity Performance: 6v6 Memory Budget, Shader Variant Stripping & PSO Warmup

Part of the Unity URP reference set; index: [`unity_urp_integration.md`](./unity_urp_integration.md). Values: [`resources/kalyeah_spec.json`](../resources/kalyeah_spec.json).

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
