# Kalyeah 3D Ability VFX Mesh & Mobile Uber-Shader Pipeline (`v4.0.0`)

End-to-end **Blender 5.2.2 LTS → Unity URP Mobile** specification for 3D ability meshes, vertex-color/UV2 flow packing, Shuriken Custom Vertex Streams, flipbook atlases, the unified SRP-Batcher `Kalyeah_VFX_Uber_URP.shader`, 6v6 Ultimate-clash overdraw budgets, GPU-instanced ballistic pools, and ambient weather emitters.

---

## 1. 3D VFX Ability Mesh Archetype Contract (Blender 5.2 → Unity)

Stylized *VALORANT* × *Marvel Rivals* abilities read cleanly at `420 px` mobile scale because **heroic 3D sculpted VFX meshes replace blurry billboard soup**. Author all VFX meshes in Blender 5.2 (`1 BU = 1 m`, forward `-Y`, up `+Z`, `apply_scale_options = "FBX_SCALE_ALL"`, `bake_space_transform = True`, `colors_type = "LINEAR"` so vertex masks are never gamma-warped!):

| VFX Archetype | Tri Budget | Topology & Pivot Rule | `UV0` Mapping Contract | `VC` Fade / Special Behavior |
| :--- | :---: | :--- | :--- | :--- |
| **Melee Smear Arc** | `40 – 80` | Curved swept ribbon; pivot at grip (`socket_hand_R`); active `2–4f` | `U`: slash length (`0→1`), `V`: blade width (`0→1`) | `VC.R` trail erosion; `VC.A` tips `0.0` |
| **Beam / Tether** | `32 – 96` | Crossed 2-plane X-card OR 6–8-sided open cylinder (`0` caps); pivot at weapon `socket_muzzle` | `U`: wrap (`0→1`), `V`: beam scroll (`0→1`) | `VC.A` fades `0.0` at both open ends (no hard clip!) |
| **Energy Shield / Dome** | `180 – 420` | Quad-sphere hemisphere or hex dome (`0` bottom cap, smooth outward normals); pivot at ground center | `UV0`: scrolling hex/noise band; `UV1`: height `0→1` | Fresnel rim + world-space **Impact Ripple** ring |
| **Shockwave & Ground AoE Telegraph** | `48 – 128` | Flat radial disc/ring raised **`+0.025 m`** above ground (`Offset -1, -1`); pivot at center | **Polar Radial UV:** `U = angle (0→1)`, `V = radius (0→1)` | **`V = 0.94–1.00` crisp solid CVD hitbox ring!** |
| **Projectile / Orb / Wave** | `60 – 220` | Clean core sphere + 3-fin cone tail; pivot at projectile center | `U`: radial, `V`: nose (`0`) → tail (`1`) | `VC.R` core `1.0` → tail `0.0`; `VC.B` per-fin phase |

> [!IMPORTANT]
> **Competitive Ground AoE Telegraph Law:** Every damaging or CC ground AoE (grenade blast radius, orbital strike, healing zone) MUST use **Polar Radial UVs (`U = angle, V = radius`)** and render a razor-sharp outer perimeter ring at **`V = 0.94..1.00`** colored by the active CVD Ally/Enemy palette (`combat_gameplay_shaders_urp.md`), while radial fill progress (`_TelegraphFill 0→1`) sweeps cleanly from center to edge so players read exact detonation timing and hitbox boundary in `< 50 ms`!

---

## 2. VFX Vertex-Color Packing, UV2 Flow-Maps & Shuriken Custom Vertex Streams

### 2.1 Canonical 4-Channel Vertex-Color Contract (`COLOR`, Linear Export!)

| Channel | Name | Authoring Range | Runtime Function in `Kalyeah_VFX_Uber_URP` |
| :---: | :--- | :---: | :--- |
| **`VC.R`** | `ErosionBias` | `1.0` core → `0.0` trail tip | Offsets noise dissolve so tails erode cleanly before hot cores |
| **`VC.G`** | `EdgeSoftness` | `0.0` razor crisp → `1.0` misty | Scales smoothstep erosion feathering per-vertex |
| **`VC.B`** | `PhaseOffset` | `0.0 – 1.0` random per card/fin | Shifts UV scroll & noise phase to kill duplicate-fin symmetry |
| **`VC.A`** | `MasterFade` | `0.0` edges/caps → `1.0` body | Replaces `_CameraDepthTexture` soft-edge fades at **zero GPU cost** |

### 2.2 `UV2` Flow-Maps & Shuriken Custom Vertex Streams
- **`UV2` Flow-Map Texture:** Author `128²–256²` RG directional flow textures (`sRGB = OFF`, `ASTC 5×5`, `isReadable = false`) where `RG = (0.5, 0.5)` means zero distortion. Distorts primary `UV0` noise cleanly for plasma trails, shockwaves, and magic flames.
- **Shuriken `ParticleSystemRenderer` Custom Vertex Streams (Exact Order):** Configure these streams in the Inspector so 100 particles animate erosion, flow, HDR boost, and flipbook crossfade in **1 batched draw call**:
  1. `Position` → `POSITION`
  2. `Normal` → `NORMAL`
  3. `Color` → `COLOR` (multiplies mesh `VC` or drives particle Color-over-Lifetime)
  4. `UV` → `TEXCOORD0.xy` (Main UV / Flipbook Frame A)
  5. `UV2` → `TEXCOORD0.zw` (Flipbook Frame B when Texture Sheet Animation is enabled)
  6. `AnimBlend` → `TEXCOORD1.x` (Flipbook Frame A→B smooth interpolation factor `0..1`)
  7. `Custom1.xyzw` → `TEXCOORD2.xyzw`:
     - **`Custom1.x`** = Erosion Progress (`0.0` solid → `1.0` fully dissolved)
     - **`Custom1.y`** = Flow Distortion Multiplier (`0.0..1.0`)
     - **`Custom1.z`** = HDR Emissive Boost (`1.0..4.0`)
     - **`Custom1.w`** = Radial / Beam UV Scroll Offset

---

## 3. Flipbook Atlas Packing Standard (`4×4` & `8×8`, `ASTC 5×5`)

| Atlas Layout | Resolution | Cell Size | Format (`sRGB`) | Primary Use Cases |
| :---: | :---: | :---: | :---: | :--- |
| **`4×4` (`16` frames)** | `512²` (SD) / `1024²` (HD) | `128²` / `256²` | **`ASTC 5×5`** (`sRGB = OFF`) | Sparks, smoke puffs, muzzle flashes, small hit bursts |
| **`8×8` (`64` frames)** | `1024²` (Max Cap) | `128²` | **`ASTC 5×5`** (`sRGB = OFF`) | Hero Ultimates, swirling fireballs, lightning arcs, shock plumes |

**Channel-Packed Greyscale Rule (`4×` VRAM Efficiency):** Never bake final RGB fire/cyan hues into flipbook textures! Pack **four reusable linear greyscale masks** into one `ASTC 5×5` (`sRGB = OFF`) atlas (`R = Primary Core/Streak`, `G = Secondary Wispy Smoke`, `B = Erosion Noise`, `A = Tight Alpha Silhouette` with `< 15%` dead margin) and tint cleanly at runtime via `_CoreColor` + `_EdgeColor` in `Kalyeah_VFX_Uber_URP`! Always pair `4×4` flipbooks with Shuriken `AnimBlend` crossfade so `16` frames stay silky smooth at `60–120 FPS`.

---

## 4. Drop-In SRP-Batcher Uber Shader (`Kalyeah_VFX_Uber_URP.shader`)

Unified `half`-precision mobile VFX shader supporting **Beams, Energy Shields/Domes (Fresnel + Impact Ripple), Polar AoE Telegraphs (sharp hitbox perimeter), Projectiles, and Shuriken Flipbook Particles** — **100% SRP-Batcher safe** and **ZERO `_CameraDepthTexture` dependency**:

```hlsl
Shader "Kalyeah/VFX_Uber_URP"
{
    Properties
    {
        [Enum(UnityEngine.Rendering.BlendMode)] _SrcBlend("Src Blend (SrcAlpha=5, One=1)", Float) = 5
        [Enum(UnityEngine.Rendering.BlendMode)] _DstBlend("Dst Blend (OneMinusSrc=10, One=1)", Float) = 1
        [Enum(UnityEngine.Rendering.CullMode)]  _Cull("Cull (0=Off, 2=Back)", Float) = 0
        _ZOffset("Depth Bias Offset (-1 for Ground AoE)", Float) = 0

        [MainTexture] _MainTex("VFX Atlas / Mask (R:Core G:Noise A:Alpha)", 2D) = "white" {}
        _FlowMap("UV2 Flow Distortion Map (RG Linear)", 2D) = "bump" {}
        [HDR] _CoreColor("Hot Core HDR Color", Color) = (0.85, 0.98, 1.0, 1.0)
        [HDR] _EdgeColor("Outer Edge / CVD Team Color", Color) = (0.15, 0.78, 1.0, 1.0)
        _ScrollSpeed("UV Scroll (XY:Main ZW:Flow)", Vector) = (0.0, -1.2, 0.0, -0.5)
        _FlowStrength("Flow Distortion Strength", Range(0.0, 0.35)) = 0.08
        _Erosion("Base Erosion Progress", Range(0.0, 1.0)) = 0.15
        _ErosionSoftness("Erosion Softness", Range(0.02, 0.5)) = 0.14
        _NearFadeStart("Camera Near-Fade Start (m)", Range(0.2, 3.0)) = 0.8
        _NearFadeRange("Camera Near-Fade Range (m)", Range(0.2, 3.0)) = 1.0

        [Toggle(_VFX_FLOWMAP)]       _UseFlowMap("Enable UV2 Flow Distortion", Float) = 0
        [Toggle(_VFX_FLIPBOOK_BLEND)]_UseFlipbook("Enable Shuriken Flipbook Crossfade", Float) = 0
        [Toggle(_VFX_FRESNEL_SHIELD)]_UseShield("Enable Energy Shield Fresnel + Impact Ripple", Float) = 0
        [Toggle(_VFX_AOE_TELEGRAPH)] _UseAoE("Enable Polar AoE Telegraph Ring", Float) = 0

        // Energy Shield / Dome Fresnel + Impact Ripple
        _ShieldFresnelPower("Shield Fresnel Tightness", Range(1.0, 6.0)) = 2.8
        _ImpactPosWS("Impact Hit World Pos (XYZ) + Radius (W)", Vector) = (0, 0, 0, 1.5)
        _ImpactParams("Impact Ring (X:Progress 0-1, Y:Width, Z:Intensity)", Vector) = (0, 0.22, 0, 0)

        // Polar AoE Ground Telegraph (U=Angle, V=Radius)
        _TelegraphFill("AoE Charge Fill Radius (0-1)", Range(0.0, 1.0)) = 0.5
        _TelegraphRingWidth("Sharp Hitbox Perimeter Width", Range(0.02, 0.14)) = 0.06
    }

    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent+15" "IgnoreProjector"="True" }

        Pass
        {
            Name "KalyeahVFXUber"
            Tags { "LightMode"="UniversalForward" }
            Blend [_SrcBlend] [_DstBlend]
            Cull [_Cull]
            ZWrite Off
            ZTest LEqual
            Offset [_ZOffset], [_ZOffset]

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma shader_feature_local_fragment _VFX_FLOWMAP
            #pragma shader_feature_local_fragment _VFX_FLIPBOOK_BLEND
            #pragma shader_feature_local_fragment _VFX_FRESNEL_SHIELD
            #pragma shader_feature_local_fragment _VFX_AOE_TELEGRAPH

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                float4 _FlowMap_ST;
                half4  _CoreColor;
                half4  _EdgeColor;
                float4 _ScrollSpeed;
                half   _FlowStrength;
                half   _Erosion;
                half   _ErosionSoftness;
                half   _NearFadeStart;
                half   _NearFadeRange;
                half   _ShieldFresnelPower;
                float4 _ImpactPosWS;
                half4  _ImpactParams;
                half   _TelegraphFill;
                half   _TelegraphRingWidth;
                half   _SrcBlend;
                half   _DstBlend;
                half   _Cull;
                half   _ZOffset;
                half   _UseFlowMap;
                half   _UseFlipbook;
                half   _UseShield;
                half   _UseAoE;
            CBUFFER_END

            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
            TEXTURE2D(_FlowMap); SAMPLER(sampler_FlowMap);

            struct Attributes
            {
                float4 posOS    : POSITION;
                float3 nrmOS    : NORMAL;
                half4  color    : COLOR;     // R:ErosionBias, G:Softness, B:Phase, A:MasterFade
                float4 uv0AndB  : TEXCOORD0; // xy = UV0 (Frame A), zw = Flipbook Frame B
                float2 uv1Blend : TEXCOORD1; // x = AnimBlend, y = Flow/Secondary
                float4 custom1  : TEXCOORD2; // x=Erosion, y=FlowMult, z=HDRBoost, w=ScrollOffset
            };

            struct Varyings
            {
                float4 posCS    : SV_POSITION;
                float4 uv0AndB  : TEXCOORD0;
                float2 uvFlow   : TEXCOORD1;
                float4 custom1  : TEXCOORD2;
                float3 posWS    : TEXCOORD3;
                half3  nrmWS    : TEXCOORD4;
                half2  meta     : TEXCOORD5; // x = AnimBlend, y = CameraNearFade
                half4  color    : COLOR;
            };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                VertexPositionInputs pos = GetVertexPositionInputs(IN.posOS.xyz);
                OUT.posCS = pos.positionCS;
                OUT.posWS = pos.positionWS;
                OUT.nrmWS = half3(TransformObjectToWorldNormal(IN.nrmOS));

                float phase = IN.color.b;
                float2 scroll = _ScrollSpeed.xy * _Time.y + float2(0.0, IN.custom1.w + phase);
                OUT.uv0AndB.xy = TRANSFORM_TEX(IN.uv0AndB.xy, _MainTex) + scroll;
                OUT.uv0AndB.zw = TRANSFORM_TEX(IN.uv0AndB.zw, _MainTex) + scroll;
                OUT.uvFlow     = TRANSFORM_TEX(IN.uv0AndB.xy, _FlowMap) + _ScrollSpeed.zw * _Time.y;
                OUT.custom1    = IN.custom1;
                OUT.color      = IN.color;

                // Zero-cost vertex camera-near fade (keeps VFX out of right-shoulder aim lane!)
                float camDist = distance(_WorldSpaceCameraPos, pos.positionWS);
                half nearFade = saturate(half((camDist - _NearFadeStart) / max(_NearFadeRange, 0.01h)));
                OUT.meta = half2(half(IN.uv1Blend.x), nearFade);
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                float2 uvA = IN.uv0AndB.xy;
                #if defined(_VFX_FLOWMAP)
                    half2 flow = SAMPLE_TEXTURE2D(_FlowMap, sampler_FlowMap, IN.uvFlow).rg * 2.0h - 1.0h;
                    half flowAmt = _FlowStrength * max(half(IN.custom1.y), 1.0h);
                    uvA += flow * flowAmt;
                #endif

                half4 tex = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uvA);
                #if defined(_VFX_FLIPBOOK_BLEND)
                    half4 texB = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, IN.uv0AndB.zw);
                    tex = lerp(tex, texB, IN.meta.x);
                #endif

                // Erosion driven by material _Erosion + Shuriken Custom1.x + Vertex Color R/G
                half erosion = saturate(_Erosion + half(IN.custom1.x));
                half soft = max(_ErosionSoftness * lerp(0.5h, 1.5h, IN.color.g), 0.02h);
                half maskSignal = tex.r * lerp(0.5h, 1.2h, IN.color.r);
                half alpha = smoothstep(erosion - soft, erosion + soft, maskSignal) * tex.a * IN.color.a;
                half3 col = lerp(_EdgeColor.rgb, _CoreColor.rgb, saturate(tex.r * 1.4h - erosion));

                // Energy Shield / Dome Fresnel + Expanding Impact Ripple Ring
                #if defined(_VFX_FRESNEL_SHIELD)
                    half3 N = normalize(IN.nrmWS);
                    half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.posWS));
                    half fresnel = pow(1.0h - saturate(abs(dot(N, V))), _ShieldFresnelPower);
                    float distHit = distance(IN.posWS, _ImpactPosWS.xyz);
                    float ringDist = abs(distHit - _ImpactParams.x * _ImpactPosWS.w);
                    half ripple = (1.0h - smoothstep(0.0h, _ImpactParams.y, half(ringDist))) * _ImpactParams.z;
                    col = lerp(_EdgeColor.rgb, _CoreColor.rgb, saturate(fresnel + ripple));
                    alpha = saturate((0.18h * tex.r + fresnel * 0.78h + ripple) * IN.color.a);
                #endif

                // Polar Radial Ground AoE Telegraph (U=Angle, V=Radius 0->1 + Crisp Hitbox Border)
                #if defined(_VFX_AOE_TELEGRAPH)
                    half radius = saturate(half(IN.uv0AndB.y));
                    half outerRing = smoothstep(1.0h - _TelegraphRingWidth, 1.0h - _TelegraphRingWidth * 0.35h, radius);
                    half chargeDisc = step(radius, _TelegraphFill) * (0.28h + 0.25h * tex.r);
                    half baseFill = 0.14h * (1.0h - radius * 0.35h);
                    col = lerp(_EdgeColor.rgb, _CoreColor.rgb, saturate(outerRing + step(abs(radius - _TelegraphFill), 0.025h)));
                    alpha = saturate((baseFill + chargeDisc + outerRing * 0.95h) * IN.color.a);
                #endif

                half hdrBoost = max(half(IN.custom1.z), 1.0h);
                return half4(col * hdrBoost, saturate(alpha * IN.meta.y));
            }
            ENDHLSL
        }
    }
}
```

---

## 5. 6v6 Ultimate-Clash Mobile Overdraw Caps & Soft-Particle Ban

Mobile TBDR GPUs collapse thermally when 4–6 heroes simultaneously trigger layered translucent Ultimates. Enforce these hard caps in RenderDoc / Unity Frame Debugger:

| VFX Performance Metric | `URP_Low` (`4 GB`) | `URP_Mid` (`4 GB`) | **`URP_Flagship` (6–8 GB)** |
| :--- | :---: | :---: | :---: |
| **Avg Screen Transparent Overdraw (6v6 Ult Clash)** | **`<= 1.8×`** | **`<= 2.2×`** | **`<= 2.8×`** *(localized peak `<= 4.0×`)* |
| **`_CameraDepthTexture` Soft Particles** | **BANNED (`OFF`)** | **BANNED (`OFF`)** | **BANNED (`OFF`)** *(use `VC.A` + near-fade)* |
| **Max Active Particles (Per Hero / Total 6v6)** | `25` / `160` | `45` / `280` | `80` / `480` |
| **Max Simultaneous VFX Draw Calls (6v6 Clash)** | `<= 18` | `<= 28` | `<= 42` |
| **Sprite Empty Alpha Margin Cap** | `<= 15%` | `<= 15%` | `<= 15%` (tight-cut polygon particles!) |
| **VFX Secondary Detail Cull Distance** | `28 m` | `38 m` | `50 m` *(keep AoE telegraphs visible to `80 m`!)* |

**Mandatory Overdraw Reduction Rules:**
1. **Tight-Cut Particle Meshes:** Replace square billboard quads with 6–8-sided trimmed polygon sprites for clouds/explosions — eliminates `30–45%` wasted empty-alpha fragment shading.
2. **Swap Additive Flames to Alpha-Premultiply in Bright Daylight:** Additive (`SrcAlpha One`) overbrightens to unreadable white soup in sunlit *VALORANT* arenas; reserve Additive for laser cores and sparks, and use Premultiplied Alpha (`One OneMinusSrcAlpha`) for stylized smoke and colored magic!
3. **Never Emit Full-Screen Smoke Over 3P Camera:** Clamp particle emission fade within `1.8 m` of `Camera.main` via `_NearFadeStart` / `_NearFadeRange` in `Kalyeah_VFX_Uber_URP` so explosions never blind the right-shoulder aim lane!

---

## 6. Pooled GPU-Instanced Ballistic Shell-Eject & 3P Camera-to-Muzzle Tracer VFX

Never instantiate `GameObject`s or `Rigidbody`s per bullet in a 6v6 rapid-fire fight! Use a single pre-allocated ring-buffer pool rendering up to **48 ejected casings (`<= 40` tris each)** and **32 active tracers** in **2 total `Graphics.DrawMeshInstanced` calls** (`0` runtime GC allocations, `0` physics bodies!):

### 6.1 3P Camera-to-Muzzle Tracer Convergence (`0.12–0.15 s`)
In 3P over-the-shoulder gameplay (`2.45 m` arm), hitscan rays originate from the **Crosshair Camera**, whereas visual bullets leave the weapon's **`socket_muzzle`**. Smoothly lerp each visual tracer's origin from `muzzlePos` onto the true camera hit-line over `0.12 s` (clamped at `>= 3.0 m` minimum convergence distance) so shots visibly originate from the gun barrel AND converge dead-center on the crosshair!

```csharp
using UnityEngine;

public class KalyeahBallisticVFXPool : MonoBehaviour
{
    private const int MaxShells  = 48;
    private const int MaxTracers = 32;

    [Header("Instanced Assets (Enable GPU Instancing ON)")]
    public Mesh shellMesh;          // <= 40 tris brass/energy casing
    public Material shellMaterial;  // Instanced opaque metallic shader
    public Mesh tracerMesh;         // 8-tri stretched capsule/quad along +Z
    public Material tracerMaterial; // Instanced additive HDR streak
    public LayerMask worldSolidMask; // Layer 6 (WorldSolid) for single-bounce shell floor

    private struct ShellState
    {
        public Vector3 pos, vel, rotEuler, rotVel;
        public float life, floorY;
        public bool bounced;
    }

    private struct TracerState
    {
        public Vector3 muzzleStart, camStart, hitEnd;
        public float elapsed, duration;
    }

    private readonly ShellState[] _shells = new ShellState[MaxShells];
    private readonly Matrix4x4[] _shellMatrices = new Matrix4x4[MaxShells];
    private int _shellCursor;

    private readonly TracerState[] _tracers = new TracerState[MaxTracers];
    private readonly Matrix4x4[] _tracerMatrices = new Matrix4x4[MaxTracers];
    private int _tracerCursor;

    public void SpawnShell(Vector3 ejectPos, Vector3 ejectDir)
    {
        ref ShellState s = ref _shells[_shellCursor];
        _shellCursor = (_shellCursor + 1) % MaxShells;
        s.pos = ejectPos;
        s.vel = ejectDir.normalized * Random.Range(2.4f, 3.6f) + Vector3.up * Random.Range(1.2f, 2.0f);
        s.rotEuler = Random.insideUnitSphere * 180f;
        s.rotVel = Random.insideUnitSphere * 540f;
        s.life = 1.6f;
        s.bounced = false;
        s.floorY = Physics.Raycast(ejectPos, Vector3.down, out RaycastHit hit, 12f, worldSolidMask)
            ? hit.point.y + 0.015f
            : ejectPos.y - 1.4f;
    }

    public void SpawnTracer(Vector3 muzzlePos, Vector3 camOrigin, Vector3 worldHitPoint, float speed = 140f)
    {
        ref TracerState t = ref _tracers[_tracerCursor];
        _tracerCursor = (_tracerCursor + 1) % MaxTracers;
        t.muzzleStart = muzzlePos;
        t.camStart = camOrigin;
        t.hitEnd = worldHitPoint;
        t.elapsed = 0f;
        t.duration = Mathf.Clamp(Vector3.Distance(muzzlePos, worldHitPoint) / Mathf.Max(speed, 10f), 0.04f, 0.25f);
    }

    void LateUpdate()
    {
        float dt = Time.deltaTime;

        // 1. Update & Draw Pooled Shells in 1 GPU-Instanced Call
        int activeShells = 0;
        for (int i = 0; i < MaxShells; i++)
        {
            ref ShellState s = ref _shells[i];
            if (s.life <= 0f) continue;
            s.life -= dt;
            s.vel.y -= 9.81f * dt;
            s.pos += s.vel * dt;
            s.rotEuler += s.rotVel * dt;
            if (s.pos.y <= s.floorY)
            {
                s.pos.y = s.floorY;
                if (!s.bounced)
                {
                    s.vel = new Vector3(s.vel.x * 0.35f, -s.vel.y * 0.28f, s.vel.z * 0.35f);
                    s.rotVel *= 0.35f;
                    s.bounced = true;
                }
                else
                {
                    s.vel = Vector3.zero;
                    s.rotVel = Vector3.zero;
                }
            }
            _shellMatrices[activeShells++] = Matrix4x4.TRS(s.pos, Quaternion.Euler(s.rotEuler), Vector3.one);
        }
        if (activeShells > 0 && shellMesh != null && shellMaterial != null)
            Graphics.DrawMeshInstanced(shellMesh, 0, shellMaterial, _shellMatrices, activeShells);

        // 2. Update & Draw 3P Camera-to-Muzzle Converging Tracers in 1 GPU-Instanced Call
        int activeTracers = 0;
        for (int i = 0; i < MaxTracers; i++)
        {
            ref TracerState t = ref _tracers[i];
            if (t.elapsed >= t.duration || t.duration <= 0f) continue;
            t.elapsed += dt;
            float u = Mathf.Clamp01(t.elapsed / t.duration);
            // Smooth 0.12s parallax convergence from weapon muzzle onto true camera ray
            float converge = Mathf.Clamp01(t.elapsed / 0.12f);
            Vector3 pMuzzle = Vector3.Lerp(t.muzzleStart, t.hitEnd, u);
            Vector3 pCam    = Vector3.Lerp(t.camStart,    t.hitEnd, u);
            Vector3 pos     = Vector3.Lerp(pMuzzle, pCam, converge);
            Vector3 dir     = (t.hitEnd - pos).sqrMagnitude > 0.001f ? (t.hitEnd - pos).normalized : Vector3.forward;
            _tracerMatrices[activeTracers++] = Matrix4x4.TRS(pos, Quaternion.LookRotation(dir), new Vector3(0.03f, 0.03f, 1.8f));
        }
        if (activeTracers > 0 && tracerMesh != null && tracerMaterial != null)
            Graphics.DrawMeshInstanced(tracerMesh, 0, tracerMaterial, _tracerMatrices, activeTracers);
    }
}
```

---

## 7. Ambient Weather & World FX Mobile Budget (Camera-Box Emitters)

Never spawn world-wide arena weather emitters! Attach **one local Camera-Box emitter (`14 m × 10 m × 14 m`, offset `+6 m` ahead of `Camera.main`)** that travels silently with the local camera:

| Weather Layer | `URP_Low` (`4 GB`) | `URP_Mid` (`4 GB`) | **`URP_Flagship`** | Readability & Overdraw Guard |
| :--- | :---: | :---: | :---: | :--- |
| **Rain Streaks** | `0` *(wet ground only)* | `<= 60` active (`1` DC) | `<= 120` active (`1` DC) | Thin `2–3 px` stretched quads; opacity `<= 0.22`; near-culled `<= 1.8 m` |
| **Falling Leaves / Petals / Ash** | `<= 10` active | `<= 20` active | `<= 45` active | Tight-cut `<= 24`-tri mesh or polygon card; zero sky zenith clutter |
| **Sunlit Dust Motes / Mist** | `0` | `<= 15` active | `<= 30` active | Opacity `<= 0.16`; NEVER overlap hero Fresnel rims or right-shoulder aim lane |
| **Total Ambient Weather Cost** | **`<= 1` draw call** | **`<= 2` draw calls** | **`<= 3` draw calls** | Strict `< 0.25 ms` GPU budget across all mobile silicon |
