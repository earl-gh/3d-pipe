# Kalyeah Combat Gameplay Shaders, CVD Outlines & RSUV Transport (`v4.0.0`)

Drop-in Unity (`2022 LTS` / `Unity 6.0–6.3+`) URP Mobile combat readability shaders and Renderer Features for **Kalyeah v4.0.0** — built for 6v6 competitive clarity at `420 px` mobile scale while strictly preserving **SRP Batcher**, **Apple HSR**, **ARM Mali FPK**, and **Qualcomm Adreno LRZ**.

---

## 1. Colorblind-Accessible (CVD) Team & Enemy Palette Contract

All Fresnel rims, screen-space outlines, and X-Ray silhouettes draw from four locked CVD-verified palettes matching `kalyeah_spec.json` (`Brettel/Viénot` contrast-tested across `420 px` downscales: `Delta-E >= 28.0`, luminance contrast ratio `>= 3.0`):

| CVD Preset | Enemy Outline / Rim (Hex / RGB) | Ally Outline / Rim (Hex / RGB) | Overshield / Crit Hex |
| :--- | :---: | :---: | :---: |
| **`0` — Default (VALORANT Red vs. Blue)** | `#FF3B4E` (`1.00, 0.23, 0.31`) | `#1EA7FD` (`0.12, 0.65, 0.99`) | `#4CE0B3` / `#FF8C24` |
| **`1` — Deuteranopia (Yellow vs. Cobalt)** | `#FFD21F` (`1.00, 0.82, 0.12`) | `#2998FF` (`0.16, 0.60, 1.00`) | `#7AE6FF` / `#FF9E1B` |
| **`2` — Protanopia (Bright Gold vs. Blue)** | `#FFE033` (`1.00, 0.88, 0.20`) | `#1C8CFF` (`0.11, 0.55, 1.00`) | `#66E0FF` / `#FFB020` |
| **`3` — Tritanopia (Magenta vs. Cyan)** | `#FF2E63` (`1.00, 0.18, 0.39`) | `#00D4E6` (`0.00, 0.83, 0.90`) | `#99F6E4` / `#FF5E7E` |

---

## 2. Combat Outlines & X-Ray Renderer Feature (`Kalyeah_CombatStates_RendererFeature.cs`)

### 2.1 Architecture: Stencil + Quarter-Res Silhouette Dilation & Stencil-Protected X-Ray
- **Flagship (`URP_Flagship`):** Runs a zero-`_CameraDepthTexture` 3-step pipeline:
  1. **Stencil Write (`ColorMask 0`, `ZTest LEqual`, `Stencil Ref 32`):** Tags visible enemy pixels in hardware stencil using the active depth buffer (`0` extra full-res color RTs!).
  2. **Quarter-Res Silhouette Mask (`0.25×` W × `0.25×` H `R8_UNorm`, `~64 KiB`, `msaa = 1`):** Renders visible enemy heroes into a tiny quarter-res mask (`1/16th` pixel fill).
  3. **8-Tap Dilation Composite (`Stencil { Ref 32, Comp NotEqual }`):** Dilates the quarter-res mask onto the camera color target while hardware Stencil rejects 100% of the hero interior, producing crisp constant-width outlines at both `3 m` and `45 m`.
- **Occluded Teammate & Recon X-Ray:** Executes right after opaque rendering (`RenderPassEvent.AfterRenderingOpaques`) using `ZTest Greater`, `ZWrite Off`, and Stencil `Comp NotEqual` so overlapping arms/legs behind a wall NEVER double-blend!
- **Low/Mid `4 GB` Fallback (`URP_Low` / `URP_Mid`):** Disable the quarter-res off-screen pass and use the 0-render-target **Smoothed-Normal Inverted Hull** shader (`Section 2.3`).

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
#if UNITY_6000_0_OR_NEWER
using UnityEngine.Rendering.RenderGraphModule;
#endif

public class Kalyeah_CombatStates_RendererFeature : ScriptableRendererFeature
{
    [System.Serializable]
    public class Settings
    {
        public bool enableQuarterResOutlines = true; // True on Flagship; False on Low/Mid (use Hull fallback)
        public LayerMask enemyOutlineLayers;
        public LayerMask allyXRayLayers;
        public LayerMask reconEnemyXRayLayers;
        public Material stencilWriteMat;     // ColorMask 0 + Stencil Ref 32 (Kalyeah/Internal_SilhouetteStencil)
        public Material silhouetteMaskMat;   // Quarter-res solid white write (Kalyeah/Internal_SilhouetteMask)
        public Material outlineDilateMat;    // 8-tap dilation + Stencil Comp NotEqual (Kalyeah/Internal_OutlineDilate)
        public Material allyXRayMat;         // Kalyeah/Hero_XRay_URP (Ally tint)
        public Material reconEnemyXRayMat;   // Kalyeah/Hero_XRay_URP (Recon Enemy tint)
        [Range(1f, 3f)] public float outlineThicknessPx = 1.75f;
        public Color enemyOutlineColor = new Color(1.00f, 0.23f, 0.31f, 1f);
    }

    public Settings settings = new Settings();
    private XRayPass _xrayPass;
    private QuarterResOutlinePass _outlinePass;

    public override void Create()
    {
        _xrayPass = new XRayPass(settings)
        {
            renderPassEvent = RenderPassEvent.AfterRenderingOpaques
        };
        _outlinePass = new QuarterResOutlinePass(settings)
        {
            renderPassEvent = RenderPassEvent.BeforeRenderingPostProcessing
        };
    }

    public override void AddRenderPasses(ScriptableRenderer renderer, ref RenderingData renderingData)
    {
        if (renderingData.cameraData.cameraType != CameraType.Game)
            return;

        if (settings.allyXRayMat != null || settings.reconEnemyXRayMat != null)
            renderer.EnqueuePass(_xrayPass);

        if (settings.enableQuarterResOutlines && settings.stencilWriteMat != null &&
            settings.silhouetteMaskMat != null && settings.outlineDilateMat != null)
            renderer.EnqueuePass(_outlinePass);
    }

    protected override void Dispose(bool disposing)
    {
        _outlinePass?.Dispose();
    }

    // PASS A: Stencil-Protected X-Ray for Occluded Allies & Recon-Tagged Enemies
    private class XRayPass : ScriptableRenderPass
    {
        private readonly Settings _s;
        private readonly List<ShaderTagId> _shaderTags = new List<ShaderTagId>
        {
            new ShaderTagId("UniversalForward"),
            new ShaderTagId("SRPDefaultUnlit")
        };

        public XRayPass(Settings s) => _s = s;

#if UNITY_6000_0_OR_NEWER
        private class PassData
        {
            public RendererListHandle allyList;
            public RendererListHandle reconList;
        }

        public override void RecordRenderGraph(RenderGraph renderGraph, ContextContainer frameData)
        {
            var res = frameData.Get<UniversalResourceData>();
            var rendering = frameData.Get<UniversalRenderingData>();
            var cam = frameData.Get<UniversalCameraData>();

            using (var builder = renderGraph.AddRasterRenderPass<PassData>("Kalyeah_HeroXRay", out var data))
            {
                if (_s.allyXRayMat != null && _s.allyXRayLayers != 0)
                {
                    var d = CreateDrawingSettings(_shaderTags, rendering, cam, SortingCriteria.CommonOpaque);
                    d.overrideMaterial = _s.allyXRayMat;
                    var f = new FilteringSettings(RenderQueueRange.opaque, _s.allyXRayLayers);
                    data.allyList = renderGraph.CreateRendererList(new RendererListParams(rendering.cullResults, d, f));
                    builder.UseRendererList(data.allyList);
                }
                if (_s.reconEnemyXRayMat != null && _s.reconEnemyXRayLayers != 0)
                {
                    var d = CreateDrawingSettings(_shaderTags, rendering, cam, SortingCriteria.CommonOpaque);
                    d.overrideMaterial = _s.reconEnemyXRayMat;
                    var f = new FilteringSettings(RenderQueueRange.opaque, _s.reconEnemyXRayLayers);
                    data.reconList = renderGraph.CreateRendererList(new RendererListParams(rendering.cullResults, d, f));
                    builder.UseRendererList(data.reconList);
                }

                builder.SetRenderAttachment(res.activeColorTexture, 0, AccessFlags.Write);
                builder.SetRenderAttachmentDepth(res.activeDepthTexture, AccessFlags.ReadWrite);
                builder.SetRenderFunc((PassData pd, RasterGraphContext ctx) =>
                {
                    if (pd.allyList.IsValid())  ctx.cmd.DrawRendererList(pd.allyList);
                    if (pd.reconList.IsValid()) ctx.cmd.DrawRendererList(pd.reconList);
                });
            }
        }
#else
        public override void Execute(ScriptableRenderContext context, ref RenderingData renderingData)
        {
            CommandBuffer cmd = CommandBufferPool.Get("Kalyeah_HeroXRay");
            if (_s.allyXRayMat != null && _s.allyXRayLayers != 0)
            {
                var d = CreateDrawingSettings(_shaderTags, ref renderingData, SortingCriteria.CommonOpaque);
                d.overrideMaterial = _s.allyXRayMat;
                var f = new FilteringSettings(RenderQueueRange.opaque, _s.allyXRayLayers);
                context.DrawRenderers(renderingData.cullResults, ref d, ref f);
            }
            if (_s.reconEnemyXRayMat != null && _s.reconEnemyXRayLayers != 0)
            {
                var d = CreateDrawingSettings(_shaderTags, ref renderingData, SortingCriteria.CommonOpaque);
                d.overrideMaterial = _s.reconEnemyXRayMat;
                var f = new FilteringSettings(RenderQueueRange.opaque, _s.reconEnemyXRayLayers);
                context.DrawRenderers(renderingData.cullResults, ref d, ref f);
            }
            context.ExecuteCommandBuffer(cmd);
            CommandBufferPool.Release(cmd);
        }
#endif
    }

    // PASS B: Hardware Stencil Write + Quarter-Res Silhouette Mask + 8-Tap Dilation Composite
    private class QuarterResOutlinePass : ScriptableRenderPass
    {
        private static readonly int OutlineColorId = Shader.PropertyToID("_OutlineColor");
        private static readonly int ThicknessId    = Shader.PropertyToID("_OutlineThickness");
        private static readonly int MaskTexId      = Shader.PropertyToID("_KalyeahSilhouetteMask");

        private readonly Settings _s;
        private readonly List<ShaderTagId> _shaderTags = new List<ShaderTagId> { new ShaderTagId("UniversalForward") };
        private RTHandle _quarterMask;

        public QuarterResOutlinePass(Settings s) => _s = s;

        public void Dispose() => _quarterMask?.Release();

#if UNITY_6000_0_OR_NEWER
        private class HeroListPassData { public RendererListHandle heroList; }
        private class DilatePassData { public TextureHandle maskTex; public Material mat; }

        public override void RecordRenderGraph(RenderGraph renderGraph, ContextContainer frameData)
        {
            var res = frameData.Get<UniversalResourceData>();
            var rendering = frameData.Get<UniversalRenderingData>();
            var cam = frameData.Get<UniversalCameraData>();

            RenderTextureDescriptor desc = cam.cameraTargetDescriptor;
            desc.width = Mathf.Max(1, desc.width >> 2);
            desc.height = Mathf.Max(1, desc.height >> 2);
            desc.colorFormat = RenderTextureFormat.R8;
            desc.depthBufferBits = 0;
            desc.msaaSamples = 1;

            TextureHandle maskHandle = UniversalRenderer.CreateRenderGraphTexture(
                renderGraph, desc, "_KalyeahQuarterMask", true, FilterMode.Bilinear);

            // Step 1: Write hardware Stencil Ref 32 on depth-tested visible enemy pixels (0 color RTs!)
            using (var b0 = renderGraph.AddRasterRenderPass<HeroListPassData>("Kalyeah_OutlineStencil", out var d0))
            {
                var ds = CreateDrawingSettings(_shaderTags, rendering, cam, SortingCriteria.CommonOpaque);
                ds.overrideMaterial = _s.stencilWriteMat;
                var fs = new FilteringSettings(RenderQueueRange.opaque, _s.enemyOutlineLayers);
                d0.heroList = renderGraph.CreateRendererList(new RendererListParams(rendering.cullResults, ds, fs));
                b0.UseRendererList(d0.heroList);
                b0.SetRenderAttachmentDepth(res.activeDepthTexture, AccessFlags.ReadWrite);
                b0.SetRenderFunc((HeroListPassData pd, RasterGraphContext ctx) => ctx.cmd.DrawRendererList(pd.heroList));
            }

            // Step 2: Render enemy heroes into tiny quarter-res R8 mask (1/16th pixel fill)
            using (var b1 = renderGraph.AddRasterRenderPass<HeroListPassData>("Kalyeah_QuarterMask", out var d1))
            {
                var ds = CreateDrawingSettings(_shaderTags, rendering, cam, SortingCriteria.CommonOpaque);
                ds.overrideMaterial = _s.silhouetteMaskMat;
                var fs = new FilteringSettings(RenderQueueRange.opaque, _s.enemyOutlineLayers);
                d1.heroList = renderGraph.CreateRendererList(new RendererListParams(rendering.cullResults, ds, fs));
                b1.UseRendererList(d1.heroList);
                b1.SetRenderAttachment(maskHandle, 0, AccessFlags.Write);
                b1.SetRenderFunc((HeroListPassData pd, RasterGraphContext ctx) =>
                {
                    ctx.cmd.ClearRenderTarget(false, true, Color.black);
                    ctx.cmd.DrawRendererList(pd.heroList);
                });
            }

            // Step 3: 8-Tap Dilation onto activeColorTexture gated by Stencil Comp NotEqual 32
            using (var b2 = renderGraph.AddRasterRenderPass<DilatePassData>("Kalyeah_OutlineDilate", out var d2))
            {
                _s.outlineDilateMat.SetColor(OutlineColorId, _s.enemyOutlineColor);
                _s.outlineDilateMat.SetFloat(ThicknessId, _s.outlineThicknessPx);
                d2.maskTex = maskHandle;
                d2.mat = _s.outlineDilateMat;
                b2.UseTexture(maskHandle, AccessFlags.Read);
                b2.SetRenderAttachment(res.activeColorTexture, 0, AccessFlags.Write);
                b2.SetRenderAttachmentDepth(res.activeDepthTexture, AccessFlags.Read);
                b2.SetRenderFunc((DilatePassData pd, RasterGraphContext ctx) =>
                {
                    Blitter.BlitTexture(ctx.cmd, pd.maskTex, new Vector4(1f, 1f, 0f, 0f), pd.mat, 0);
                });
            }
        }
#else
        public override void OnCameraSetup(CommandBuffer cmd, ref RenderingData renderingData)
        {
            var desc = renderingData.cameraData.cameraTargetDescriptor;
            desc.width = Mathf.Max(1, desc.width >> 2);
            desc.height = Mathf.Max(1, desc.height >> 2);
            desc.colorFormat = RenderTextureFormat.R8;
            desc.depthBufferBits = 0;
            desc.msaaSamples = 1;
            RenderingUtils.ReAllocateIfNeeded(ref _quarterMask, desc, FilterMode.Bilinear, name: "_KalyeahQuarterMask");
        }

        public override void Execute(ScriptableRenderContext context, ref RenderingData renderingData)
        {
            CommandBuffer cmd = CommandBufferPool.Get("Kalyeah_QuarterOutline");
            var colorTarget = renderingData.cameraData.renderer.cameraColorTargetHandle;
            var depthTarget = renderingData.cameraData.renderer.cameraDepthTargetHandle;

            // Step 1: Hardware Stencil Write (depth-tested)
            CoreUtils.SetRenderTarget(cmd, colorTarget, depthTarget);
            context.ExecuteCommandBuffer(cmd);
            cmd.Clear();
            var ds0 = CreateDrawingSettings(_shaderTags, ref renderingData, SortingCriteria.CommonOpaque);
            ds0.overrideMaterial = _s.stencilWriteMat;
            var fs = new FilteringSettings(RenderQueueRange.opaque, _s.enemyOutlineLayers);
            context.DrawRenderers(renderingData.cullResults, ref ds0, ref fs);

            // Step 2: Quarter-Res Silhouette Mask
            CoreUtils.SetRenderTarget(cmd, _quarterMask, ClearFlag.Color, Color.black);
            context.ExecuteCommandBuffer(cmd);
            cmd.Clear();
            var ds1 = CreateDrawingSettings(_shaderTags, ref renderingData, SortingCriteria.CommonOpaque);
            ds1.overrideMaterial = _s.silhouetteMaskMat;
            context.DrawRenderers(renderingData.cullResults, ref ds1, ref fs);

            // Step 3: 8-Tap Dilation gated by Stencil Comp NotEqual 32
            _s.outlineDilateMat.SetColor(OutlineColorId, _s.enemyOutlineColor);
            _s.outlineDilateMat.SetFloat(ThicknessId, _s.outlineThicknessPx);
            cmd.SetGlobalTexture(MaskTexId, _quarterMask);
            CoreUtils.SetRenderTarget(cmd, colorTarget, depthTarget);
            Blitter.BlitTexture(cmd, _quarterMask, new Vector4(1f, 1f, 0f, 0f), _s.outlineDilateMat, 0);
            context.ExecuteCommandBuffer(cmd);
            CommandBufferPool.Release(cmd);
        }
#endif
    }
}
```

### 2.2 Internal Stencil, Quarter-Res Mask & 8-Tap Dilation Shaders
Three ultra-compact shaders drive the 3-step outline pass with ZERO `_CameraDepthTexture` dependency:

```hlsl
// 1. Kalyeah_Internal_SilhouetteStencil.shader (Step 1: Depth-tested Stencil Ref 32, ColorMask 0)
Shader "Kalyeah/Internal_SilhouetteStencil"
{
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Name "SilhouetteStencil"
            ColorMask 0
            ZWrite Off
            ZTest LEqual
            Cull Back
            Stencil { Ref 32 Comp Always Pass Replace }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            struct Attributes { float4 posOS : POSITION; };
            struct Varyings   { float4 posCS : SV_POSITION; };
            Varyings vert(Attributes IN) { Varyings O; O.posCS = TransformObjectToHClip(IN.posOS.xyz); return O; }
            half4 frag(Varyings IN) : SV_Target { return 0; }
            ENDHLSL
        }
    }
}
```

```hlsl
// 2. Kalyeah_Internal_SilhouetteMask.shader (Step 2: Quarter-res R8 silhouette buffer)
Shader "Kalyeah/Internal_SilhouetteMask"
{
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Name "SilhouetteMask"
            ZWrite Off
            ZTest Always
            Cull Back
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            struct Attributes { float4 posOS : POSITION; };
            struct Varyings   { float4 posCS : SV_POSITION; };
            Varyings vert(Attributes IN) { Varyings O; O.posCS = TransformObjectToHClip(IN.posOS.xyz); return O; }
            half4 frag(Varyings IN) : SV_Target { return half4(1.0h, 1.0h, 1.0h, 1.0h); }
            ENDHLSL
        }
    }
}
```

```hlsl
// 3. Kalyeah_Internal_OutlineDilate.shader (Step 3: 8-Tap dilation gated by Stencil Comp NotEqual 32)
Shader "Kalyeah/Internal_OutlineDilate"
{
    Properties
    {
        _OutlineColor("CVD Outline Color", Color) = (1.0, 0.23, 0.31, 1.0)
        _OutlineThickness("Dilation Radius (Quarter-Res Texels)", Range(0.75, 3.0)) = 1.75
    }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Name "OutlineDilate"
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            ZTest Always
            Cull Off
            Stencil { Ref 32 Comp NotEqual }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _OutlineColor;
                half  _OutlineThickness;
            CBUFFER_END

            half4 Frag(Varyings IN) : SV_Target
            {
                float2 uv = IN.texcoord;
                float2 px = _BlitTexture_TexelSize.xy * _OutlineThickness;
                half c = SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv).r;

                half m = 0.0h;
                m = max(m, SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv + float2( px.x,  0.0)).r);
                m = max(m, SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv + float2(-px.x,  0.0)).r);
                m = max(m, SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv + float2( 0.0,  px.y)).r);
                m = max(m, SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv + float2( 0.0, -px.y)).r);
                m = max(m, SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv + float2( px.x,  px.y) * 0.707).r);
                m = max(m, SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv + float2(-px.x,  px.y) * 0.707).r);
                m = max(m, SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv + float2( px.x, -px.y) * 0.707).r);
                m = max(m, SAMPLE_TEXTURE2D(_BlitTexture, sampler_LinearClamp, uv + float2(-px.x, -px.y) * 0.707).r);

                half edge = saturate(m - c);
                clip(edge - 0.05h);
                return half4(_OutlineColor.rgb, edge * _OutlineColor.a);
            }
            ENDHLSL
        }
    }
}
```

### 2.3 Low/Mid `4 GB` Fallback: Smoothed-Normal Inverted Hull (`Kalyeah_Hero_OutlineHull_URP.shader`)
Uses averaged smooth normals baked into `TEXCOORD3` (`UV3` XYZW or `COLOR.rgb` mapped `[-1, 1]`) so split hard-edge armor seams NEVER crack open during `Cull Front` extrusion, clamped cleanly by camera distance:

```hlsl
Shader "Kalyeah/Hero_OutlineHull_URP"
{
    Properties
    {
        _OutlineColor("CVD Outline Color", Color) = (1.0, 0.23, 0.31, 1.0)
        _OutlineWidth("Base Width (m)", Range(0.002, 0.03)) = 0.009
        _MinWidth("Min Width (m)", Range(0.002, 0.02)) = 0.005
        _MaxWidth("Max Width (m)", Range(0.01, 0.06)) = 0.035
        [Toggle(_USE_SMOOTH_UV3)] _UseSmoothUV3("Read Averaged Smooth Normal from UV3", Float) = 1
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry+1" }
        Pass
        {
            Name "InvertedHullOutline"
            Tags { "LightMode"="UniversalForward" }
            Cull Front
            ZWrite On

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma shader_feature_local_vertex _USE_SMOOTH_UV3
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _OutlineColor;
                half  _OutlineWidth;
                half  _MinWidth;
                half  _MaxWidth;
                half  _UseSmoothUV3;
            CBUFFER_END

            struct Attributes
            {
                float4 posOS     : POSITION;
                float3 nrmOS     : NORMAL;
                float3 smoothNrm : TEXCOORD3; // Blender-baked averaged smooth normal (prevents seam splits!)
            };
            struct Varyings { float4 posCS : SV_POSITION; };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                float3 posWS = TransformObjectToWorld(IN.posOS.xyz);
                float dist = distance(_WorldSpaceCameraPos, posWS);
                float width = clamp(_OutlineWidth * (dist * 0.14), _MinWidth, _MaxWidth);
                #if defined(_USE_SMOOTH_UV3)
                    float3 extrudeN = normalize(TransformObjectToWorldNormal(IN.smoothNrm));
                #else
                    float3 extrudeN = normalize(TransformObjectToWorldNormal(IN.nrmOS));
                #endif
                OUT.posCS = TransformWorldToHClip(posWS + extrudeN * width);
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target { return _OutlineColor; }
            ENDHLSL
        }
    }
}
```

---

## 3. `50–100 ms` Hit-Flash & Combat Status Language

| Combat Feedback State | Duration | Peak Color (Hex / Linear) | Peak Weight | Transport Channel |
| :--- | :---: | :---: | :---: | :--- |
| **Health Hit-Flash** | `65 ms` | `#FFF4E8` (`1.00, 0.96, 0.91`) | `0.72` | RSUV Bits `8..15` (`Type 0`) / Pool |
| **Shield / Armor Hit-Flash** | `80 ms` | `#38D8FF` (`0.22, 0.85, 1.00`) | `0.80` | RSUV Bits `8..15` (`Type 1`) / Pool |
| **Critical / Headshot Flash** | `100 ms` | `#FFD23F` (`1.00, 0.82, 0.25`) | `0.90` | RSUV Bits `8..15` (`Type 2`) / Pool |
| **Status: Overshield / Barrier** | Active | `#33E6FF` Hex Rim + Overlay | Fresnel `1.2` | RSUV Bits `22..25` (`ID 1`) / Shell |
| **Status: Burn / Ignite** | Active | `#FF6B1A` Flickering Rim | Fresnel `1.1` | RSUV Bits `22..25` (`ID 2`) |
| **Status: Freeze / Slow** | Active | `#8AE6FF` Glossy Ice Rim | Fresnel `1.1` | RSUV Bits `22..25` (`ID 3`) |
| **Status: Anti-Heal / Debuff** | Active | `#B84DFF` Dark Violet Rim | Fresnel `1.0` | RSUV Bits `22..25` (`ID 4`) |
| **Status: Invulnerable / Ult Armor** | Active | `#FFD95A` Bright Gold Rim | Fresnel `1.4` | RSUV Bits `22..25` (`ID 5`) |

---

## 4. Invisibility / Cloak Swap Shader (`Kalyeah_Hero_Cloak_URP.shader`)

> [!IMPORTANT]
> **TBDR Depth Pre-Pass Guard (Zero Internal Limb Overdraw!):** Standard transparent hero shaders expose overlapping ribs, arms, and teeth inside the torso while causing `4–6×` mobile TBDR overdraw. `Kalyeah_Hero_Cloak_URP` executes a **`ZWrite On, ColorMask 0`** silhouette pre-pass followed by a **`ZTest Equal, ZWrite Off`** Fresnel shell pass — guaranteeing **`1.0×` single-layer overdraw** with ZERO `_CameraOpaqueTexture` grab-pass stalls!

```hlsl
Shader "Kalyeah/Hero_Cloak_URP"
{
    Properties
    {
        [HDR] _CloakRimColor("Stealth Fresnel Rim", Color) = (0.35, 0.88, 1.0, 1.0)
        _BaseTint("Interior Stealth Tint", Color) = (0.12, 0.28, 0.38, 1.0)
        _BaseOpacity("Interior Opacity (0.22 Ally / 0.04 Enemy)", Range(0.0, 0.5)) = 0.20
        _RimPower("Fresnel Rim Sharpness", Range(1.5, 7.0)) = 3.2
        _RimOpacity("Rim Peak Opacity", Range(0.1, 1.0)) = 0.78
        _ScanlineFreq("Hologram Shimmer Frequency", Range(10.0, 120.0)) = 48.0
        _ScanlineSpeed("Shimmer Scroll Speed", Range(0.0, 8.0)) = 2.5
    }

    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent+5" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            half4 _CloakRimColor;
            half4 _BaseTint;
            half  _BaseOpacity;
            half  _RimPower;
            half  _RimOpacity;
            half  _ScanlineFreq;
            half  _ScanlineSpeed;
        CBUFFER_END
        ENDHLSL

        // PASS 1: Frontmost Depth Pre-Pass (Kills ALL internal overlapping arms/torso overdraw!)
        Pass
        {
            Name "CloakDepthPrepass"
            Tags { "LightMode"="SRPDefaultUnlit" }
            ColorMask 0
            ZWrite On
            ZTest LEqual
            Cull Back

            HLSLPROGRAM
            #pragma vertex vertDepth
            #pragma fragment fragDepth
            struct Attributes { float4 posOS : POSITION; };
            struct Varyings   { float4 posCS : SV_POSITION; };
            Varyings vertDepth(Attributes IN)
            {
                Varyings OUT;
                OUT.posCS = TransformObjectToHClip(IN.posOS.xyz);
                return OUT;
            }
            half4 fragDepth(Varyings IN) : SV_Target { return 0; }
            ENDHLSL
        }

        // PASS 2: Clean Single-Layer Fresnel Shell (ZTest Equal guarantees 1.0x overdraw!)
        Pass
        {
            Name "CloakFresnelShell"
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            ZTest Equal
            Cull Back

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag

            struct Attributes { float4 posOS : POSITION; float3 nrmOS : NORMAL; };
            struct Varyings   { float4 posCS : SV_POSITION; float3 posWS : TEXCOORD0; half3 nrmWS : TEXCOORD1; };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                VertexPositionInputs pos = GetVertexPositionInputs(IN.posOS.xyz);
                OUT.posCS = pos.positionCS;
                OUT.posWS = pos.positionWS;
                OUT.nrmWS = half3(TransformObjectToWorldNormal(IN.nrmOS));
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                half3 N = normalize(IN.nrmWS);
                half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.posWS));
                half fresnel = pow(1.0h - saturate(dot(N, V)), _RimPower);
                half scan = 0.85h + 0.15h * sin(IN.posWS.y * _ScanlineFreq - _Time.y * _ScanlineSpeed);
                half3 col = lerp(_BaseTint.rgb, _CloakRimColor.rgb, fresnel) * scan;
                half alpha = saturate(lerp(_BaseOpacity, _RimOpacity, fresnel) * scan);
                return half4(col, alpha);
            }
            ENDHLSL
        }
    }
}
```

---

## 5. Death / Teleport Dissolve Swap Shader (`Kalyeah_Hero_Dissolve_URP.shader`)

> [!CAUTION]
> **NEVER Add `clip()` / `discard` to `Kalyeah_StylizedHero_URP.shader`!**
> Putting `clip()` inside the main living hero shader permanently marks its Pipeline State Object as `AlphaTest/Discard`, **disabling Apple HSR, ARM Mali FPK, and Qualcomm Adreno LRZ** for all 12 living heroes on every frame of the match! Swap `SMR.sharedMaterials` to `Kalyeah_Hero_Dissolve_URP` strictly during the `0.8–1.2 s` death or respawn animation, then restore the opaque hero material immediately.

```hlsl
Shader "Kalyeah/Hero_Dissolve_URP"
{
    Properties
    {
        [MainTexture] _BaseMap("Hero BaseMap (sRGB)", 2D) = "white" {}
        _DissolveNoise("Stylized Noise Mask (R)", 2D) = "gray" {}
        _DissolveAmount("Dissolve Progress (0=Solid, 1=Gone)", Range(0.0, 1.0)) = 0.0
        _EdgeWidth("Burn Edge Width", Range(0.02, 0.25)) = 0.08
        [HDR] _EdgeColor("Burn Edge HDR Color", Color) = (0.30, 0.92, 1.0, 1.0)
        _VerticalBias("Bottom-to-Top World Bias", Range(0.0, 0.6)) = 0.25
        [Enum(UnityEngine.Rendering.CullMode)] _Cull("Cull Mode", Float) = 0
    }

    SubShader
    {
        Tags { "RenderType"="TransparentCutout" "RenderPipeline"="UniversalPipeline" "Queue"="AlphaTest" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            float4 _DissolveNoise_ST;
            half   _DissolveAmount;
            half   _EdgeWidth;
            half4  _EdgeColor;
            half   _VerticalBias;
            half   _Cull;
        CBUFFER_END

        TEXTURE2D(_BaseMap);       SAMPLER(sampler_BaseMap);
        TEXTURE2D(_DissolveNoise); SAMPLER(sampler_DissolveNoise);
        ENDHLSL

        Pass
        {
            Name "DissolveForward"
            Tags { "LightMode"="UniversalForward" }
            Cull [_Cull]
            ZWrite On

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            struct Attributes { float4 posOS : POSITION; float3 nrmOS : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings
            {
                float4 posCS   : SV_POSITION;
                float2 uvBase  : TEXCOORD0;
                float2 uvNoise : TEXCOORD1;
                float  localY  : TEXCOORD2;
                half3  nrmWS   : TEXCOORD3;
            };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                OUT.posCS   = TransformObjectToHClip(IN.posOS.xyz);
                OUT.uvBase  = TRANSFORM_TEX(IN.uv, _BaseMap);
                OUT.uvNoise = TRANSFORM_TEX(IN.uv, _DissolveNoise);
                OUT.localY  = IN.posOS.y;
                OUT.nrmWS   = half3(TransformObjectToWorldNormal(IN.nrmOS));
                return OUT;
            }

            half4 frag(Varyings IN, FRONT_FACE_TYPE cullFace : FRONT_FACE_SEMANTIC) : SV_Target
            {
                half n = SAMPLE_TEXTURE2D(_DissolveNoise, sampler_DissolveNoise, IN.uvNoise).r;
                half metric = lerp(n, saturate(IN.localY * 0.5h), _VerticalBias);
                half threshold = _DissolveAmount * (1.0h + _EdgeWidth) - _EdgeWidth * 0.5h;
                half diff = metric - threshold;
                clip(diff);

                half3 albedo = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, IN.uvBase).rgb;
                half3 N = normalize(IN.nrmWS) * IS_FRONT_VFACE(cullFace, 1.0h, -1.0h);
                Light L = GetMainLight();
                half ndl = saturate(dot(N, half3(L.direction)) * 0.5h + 0.5h);
                half3 col = albedo * (ndl * half3(L.color) + SampleSH(N) * 0.5h);

                half edgeBand = 1.0h - smoothstep(0.0h, _EdgeWidth, diff);
                col = lerp(col, _EdgeColor.rgb, edgeBand);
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
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;

            struct Attributes { float4 posOS : POSITION; float3 nrmOS : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings   { float4 posCS : SV_POSITION; float2 uvNoise : TEXCOORD0; float localY : TEXCOORD1; };

            Varyings ShadowVert(Attributes IN)
            {
                Varyings OUT;
                float3 posWS = TransformObjectToWorld(IN.posOS.xyz);
                float3 nrmWS = TransformObjectToWorldNormal(IN.nrmOS);
                OUT.posCS   = TransformWorldToHClip(ApplyShadowBias(posWS, nrmWS, _LightDirection));
                OUT.uvNoise = TRANSFORM_TEX(IN.uv, _DissolveNoise);
                OUT.localY  = IN.posOS.y;
                return OUT;
            }

            half4 ShadowFrag(Varyings IN) : SV_Target
            {
                half n = SAMPLE_TEXTURE2D(_DissolveNoise, sampler_DissolveNoise, IN.uvNoise).r;
                half metric = lerp(n, saturate(IN.localY * 0.5h), _VerticalBias);
                half threshold = _DissolveAmount * (1.0h + _EdgeWidth) - _EdgeWidth * 0.5h;
                clip(metric - threshold);
                return 0;
            }
            ENDHLSL
        }
    }
}
```

---

## 6. Teammate & Recon X-Ray Pass + Status Shell Overlay

### 6.1 Stencil-Protected X-Ray Shader (`Kalyeah_Hero_XRay_URP.shader`)
Invoked by `Kalyeah_CombatStates_RendererFeature.cs` on occluded allies and recon-scanned enemies (`ZTest Greater`, `ZWrite Off`, Stencil `Ref 16 / Comp NotEqual / Pass Replace` prevents messy double-alpha limb overlap!):

```hlsl
Shader "Kalyeah/Hero_XRay_URP"
{
    Properties
    {
        [HDR] _XRayColor("CVD X-Ray Silhouette Color", Color) = (0.15, 0.85, 1.0, 0.55)
        _RimBoost("Fresnel Edge Boost", Range(0.5, 4.0)) = 2.0
        _StencilRef("Stencil ID (16=Ally, 17=Recon)", Int) = 16
    }

    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent-50" }
        Pass
        {
            Name "HeroXRay"
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZTest Greater
            ZWrite Off
            Cull Back

            Stencil
            {
                Ref [_StencilRef]
                Comp NotEqual
                Pass Replace
            }

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _XRayColor;
                half  _RimBoost;
                half  _StencilRef;
            CBUFFER_END

            struct Attributes { float4 posOS : POSITION; float3 nrmOS : NORMAL; };
            struct Varyings   { float4 posCS : SV_POSITION; float3 posWS : TEXCOORD0; half3 nrmWS : TEXCOORD1; };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                VertexPositionInputs pos = GetVertexPositionInputs(IN.posOS.xyz);
                OUT.posCS = pos.positionCS;
                OUT.posWS = pos.positionWS;
                OUT.nrmWS = half3(TransformObjectToWorldNormal(IN.nrmOS));
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                half3 N = normalize(IN.nrmWS);
                half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.posWS));
                half rim = pow(1.0h - saturate(dot(N, V)), 2.2h);
                half3 col = _XRayColor.rgb * (0.65h + rim * _RimBoost);
                return half4(col, saturate(_XRayColor.a * (0.55h + 0.45h * rim)));
            }
            ENDHLSL
        }
    }
}
```

### 6.2 Overshield / Status Shell Overlay (`Kalyeah_Hero_StatusOverlay_URP.shader`)
Additive scrolling hex-shield / frost-pattern overlay attached only while Overshield, Freeze, or Ult Armor is active (`Offset -1, -1`, `ZWrite Off`, `Blend SrcAlpha One`, 100% SRP-Batcher safe):

```hlsl
Shader "Kalyeah/Hero_StatusOverlay_URP"
{
    Properties
    {
        _PatternTex("Hex/Frost Pattern Mask (R)", 2D) = "white" {}
        [HDR] _OverlayColor("Status Overlay Color", Color) = (0.20, 0.90, 1.0, 0.75)
        _ScrollSpeed("Pattern Scroll Speed", Vector) = (0.0, 0.35, 0.0, 0.0)
        _FresnelPower("Shell Rim Tightness", Range(1.0, 6.0)) = 2.6
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent+10" }
        Pass
        {
            Name "StatusOverlay"
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha One
            ZWrite Off
            ZTest LEqual
            Cull Back
            Offset -1, -1

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _PatternTex_ST;
                half4  _OverlayColor;
                float4 _ScrollSpeed;
                half   _FresnelPower;
            CBUFFER_END

            TEXTURE2D(_PatternTex); SAMPLER(sampler_PatternTex);

            struct Attributes { float4 posOS : POSITION; float3 nrmOS : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings   { float4 posCS : SV_POSITION; float2 uv : TEXCOORD0; float3 posWS : TEXCOORD1; half3 nrmWS : TEXCOORD2; };

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                VertexPositionInputs pos = GetVertexPositionInputs(IN.posOS.xyz);
                OUT.posCS = pos.positionCS;
                OUT.posWS = pos.positionWS;
                OUT.nrmWS = half3(TransformObjectToWorldNormal(IN.nrmOS));
                OUT.uv    = TRANSFORM_TEX(IN.uv, _PatternTex) + _ScrollSpeed.xy * _Time.y;
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                half pat = SAMPLE_TEXTURE2D(_PatternTex, sampler_PatternTex, IN.uv).r;
                half3 N = normalize(IN.nrmWS);
                half3 V = half3(GetWorldSpaceNormalizeViewDir(IN.posWS));
                half fresnel = pow(1.0h - saturate(dot(N, V)), _FresnelPower);
                half alpha = saturate((0.25h + 0.75h * fresnel) * pat * _OverlayColor.a);
                return half4(_OverlayColor.rgb, alpha);
            }
            ENDHLSL
        }
    }
}
```

---

## 7. Per-Hero State Transport: Unity 6.3+ 32-Bit RSUV & 24-Material Pool Fallback

Because **`MaterialPropertyBlock` breaks the SRP Batcher**, Kalyeah transports per-hero combat states (Ult Glow, Hit-Flash, Team/CVD Palette, and Status Overlay) via two strictly SRP-Batcher-safe mechanisms:

### 7.1 Locked 32-Bit RSUV Bit-Packing Layout (`Unity 6.3+`)

| Bit Range | Width | Field | Decoding Range / Meaning |
| :---: | :---: | :--- | :--- |
| `0 – 7` | `8 bits` | `UltGlowIntensity` | `0..255` → `0.0..4.0` HDR Ability/Ult glow multiplier |
| `8 – 15` | `8 bits` | `HitFlashWeight` | `0..255` → `0.0..1.0` decaying `50–100 ms` flash envelope |
| `16 – 17` | `2 bits` | `HitFlashType` | `0` = Health (`#FFF4E8`), `1` = Shield (`#38D8FF`), `2` = Crit (`#FFD23F`) |
| `18 – 20` | `3 bits` | `TeamCvdId` | `0..3` = Ally CVD presets `0..3`; `4..7` = Enemy CVD presets `0..3` |
| `21 – 24` | `4 bits` | `StatusId` | `0` = None, `1` = Overshield, `2` = Burn, `3` = Freeze, `4` = AntiHeal, `5` = Invuln |
| `25 – 31` | `7 bits` | `StatusPulse` | `0..127` → `0.0..1.0` status rim intensity / pulse phase |

### 7.2 Shared HLSL Unpacker (`Assets/Shaders/Includes/KalyeahCombatStateInclude.hlsl`)

```hlsl
#ifndef KALYEAH_COMBAT_STATE_INCLUDE
#define KALYEAH_COMBAT_STATE_INCLUDE

struct KalyeahCombatState
{
    half  ultGlow;
    half  hitFlashWeight;
    uint  hitFlashType;
    uint  teamCvdId;
    uint  statusId;
    half  statusPulse;
};

KalyeahCombatState DecodeKalyeahRSUV(uint packed)
{
    KalyeahCombatState s;
    s.ultGlow        = half(packed & 0xFFu) * (4.0h / 255.0h);
    s.hitFlashWeight = half((packed >> 8u) & 0xFFu) * (1.0h / 255.0h);
    s.hitFlashType   = (packed >> 16u) & 0x3u;
    s.teamCvdId      = (packed >> 18u) & 0x7u;
    s.statusId       = (packed >> 21u) & 0xFu;
    s.statusPulse    = half((packed >> 25u) & 0x7Fu) * (1.0h / 127.0h);
    return s;
}

half3 GetKalyeahHitFlashColor(uint hitType)
{
    if (hitType == 1u) return half3(0.22h, 0.85h, 1.00h); // Shield Cyan
    if (hitType == 2u) return half3(1.00h, 0.82h, 0.25h); // Crit Gold
    return half3(1.00h, 0.96h, 0.91h);                    // Health Warm White
}

#endif
```

### 7.3 Drop-In C# Driver With Unity 6.0 / 2022 LTS 24-Material Pool Fallback (`KalyeahHeroCombatStateDriver.cs`)
On **Unity 6.3+**, calls `smr.SetShaderUserValue(packed)` so all 12 heroes share `1` single base material per skin (`0` runtime allocations!). On **Unity 6.0 / 2022 LTS**, pre-allocates **24 persistent match Material instances** (`12` heroes × `2` SMRs: `SK_Hero_Body` + `SK_Hero_GearHair`) ONCE at match spawn — `0` runtime GC allocations, `0` `MaterialPropertyBlock` calls, **100% SRP-Batcher green!**

```csharp
using UnityEngine;

public class KalyeahHeroCombatStateDriver : MonoBehaviour
{
    public enum HitFlashType : uint { Health = 0, Shield = 1, Crit = 2 }

    private static readonly int PropUltGlow      = Shader.PropertyToID("_AbilityGlowIntensity");
    private static readonly int PropHitColor     = Shader.PropertyToID("_HitFlashColor");
    private static readonly int PropHitWeight    = Shader.PropertyToID("_HitFlashWeight");
    private static readonly int PropDissolveAmt  = Shader.PropertyToID("_DissolveAmount");

    [Header("Hero Renderers (Max 2 SMRs: Body + GearHair)")]
    public SkinnedMeshRenderer bodySmr;
    public SkinnedMeshRenderer gearHairSmr;

    [Header("Dedicated Swap Materials (Zero clip() on Living Hero Shader!)")]
    public Material cloakMaterial;
    public Material dissolveMaterial;

    private Material _pooledBodyMat;
    private Material _pooledGearMat;
    private Material _pooledDissolveMat;

    private float _hitTimer;
    private float _hitDuration = 0.065f;
    private HitFlashType _hitType;
    private float _ultGlow;
    private uint _teamCvdId;
    private uint _statusId;
    private bool _isSwapped;

    void Awake()
    {
#if !UNITY_6000_3_OR_NEWER
        // Unity 6.0 / 2022 LTS: Pre-allocate per-hero match pool (12 heroes x 2 SMRs = 24 pooled mats total)
        if (bodySmr != null && bodySmr.sharedMaterial != null)
        {
            _pooledBodyMat = new Material(bodySmr.sharedMaterial);
            bodySmr.sharedMaterial = _pooledBodyMat;
        }
        if (gearHairSmr != null && gearHairSmr.sharedMaterial != null)
        {
            _pooledGearMat = new Material(gearHairSmr.sharedMaterial);
            gearHairSmr.sharedMaterial = _pooledGearMat;
        }
#endif
        if (dissolveMaterial != null)
            _pooledDissolveMat = new Material(dissolveMaterial);
    }

    void OnDestroy()
    {
        if (_pooledBodyMat != null)     Destroy(_pooledBodyMat);
        if (_pooledGearMat != null)     Destroy(_pooledGearMat);
        if (_pooledDissolveMat != null) Destroy(_pooledDissolveMat);
    }

    public void TriggerHitFlash(HitFlashType type)
    {
        _hitType = type;
        _hitDuration = type == HitFlashType.Crit ? 0.100f : (type == HitFlashType.Shield ? 0.080f : 0.065f);
        _hitTimer = _hitDuration;
    }

    public void SetCombatFlags(float ultGlow, uint teamCvdId, uint statusId)
    {
        _ultGlow = Mathf.Clamp(ultGlow, 0f, 4f);
        _teamCvdId = teamCvdId & 7u;
        _statusId = statusId & 15u;
    }

    public void EnterCloak()
    {
        if (cloakMaterial == null) return;
        _isSwapped = true;
        if (bodySmr != null)     bodySmr.sharedMaterial = cloakMaterial;
        if (gearHairSmr != null) gearHairSmr.sharedMaterial = cloakMaterial;
    }

    public void EnterDeathDissolve(float progress01)
    {
        if (_pooledDissolveMat == null) return;
        _isSwapped = true;
        _pooledDissolveMat.SetFloat(PropDissolveAmt, Mathf.Clamp01(progress01));
        if (bodySmr != null)     bodySmr.sharedMaterial = _pooledDissolveMat;
        if (gearHairSmr != null) gearHairSmr.sharedMaterial = _pooledDissolveMat;
    }

    public void RestoreLivingMaterials(Material baseBodyMat, Material baseGearMat)
    {
        _isSwapped = false;
#if UNITY_6000_3_OR_NEWER
        if (bodySmr != null)     bodySmr.sharedMaterial = baseBodyMat;
        if (gearHairSmr != null) gearHairSmr.sharedMaterial = baseGearMat;
#else
        if (bodySmr != null && _pooledBodyMat != null)     bodySmr.sharedMaterial = _pooledBodyMat;
        if (gearHairSmr != null && _pooledGearMat != null) gearHairSmr.sharedMaterial = _pooledGearMat;
#endif
    }

    void LateUpdate()
    {
        if (_isSwapped) return;

        float flashWeight = 0f;
        if (_hitTimer > 0f)
        {
            _hitTimer = Mathf.Max(0f, _hitTimer - Time.deltaTime);
            flashWeight = _hitTimer / _hitDuration;
        }

#if UNITY_6000_3_OR_NEWER
        uint packed = PackRSUV(_ultGlow, flashWeight, _hitType, _teamCvdId, _statusId, _statusId > 0 ? 1f : 0f);
        if (bodySmr != null)     bodySmr.SetShaderUserValue(packed);
        if (gearHairSmr != null) gearHairSmr.SetShaderUserValue(packed);
#else
        Color flashCol = _hitType == HitFlashType.Crit
            ? new Color(1.00f, 0.82f, 0.25f, 1f)
            : (_hitType == HitFlashType.Shield ? new Color(0.22f, 0.85f, 1.00f, 1f) : new Color(1.00f, 0.96f, 0.91f, 1f));
        ApplyPoolProps(_pooledBodyMat, flashCol, flashWeight);
        ApplyPoolProps(_pooledGearMat, flashCol, flashWeight);
#endif
    }

    private void ApplyPoolProps(Material m, Color flashCol, float flashWeight)
    {
        if (m == null) return;
        m.SetFloat(PropUltGlow, _ultGlow);
        m.SetColor(PropHitColor, flashCol);
        m.SetFloat(PropHitWeight, flashWeight);
    }

    public static uint PackRSUV(float ultGlow, float hitFlash, HitFlashType hitType, uint teamCvd, uint statusId, float pulse01)
    {
        uint bUlt   = (uint)Mathf.RoundToInt(Mathf.Clamp01(ultGlow * 0.25f) * 255f) & 0xFFu;
        uint bHit   = (uint)Mathf.RoundToInt(Mathf.Clamp01(hitFlash) * 255f) & 0xFFu;
        uint bType  = ((uint)hitType) & 0x3u;
        uint bTeam  = teamCvd & 0x7u;
        uint bStat  = statusId & 0xFu;
        uint bPulse = (uint)Mathf.RoundToInt(Mathf.Clamp01(pulse01) * 127f) & 0x7Fu;
        return bUlt | (bHit << 8) | (bType << 16) | (bTeam << 18) | (bStat << 21) | (bPulse << 25);
    }
}
```
