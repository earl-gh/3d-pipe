# Unity URP Shaders: Environment (Trim Sheet, Decal, Vista, Ground, Foliage, Water)

Part of the Unity URP reference set; index: [`unity_urp_integration.md`](./unity_urp_integration.md). Values: [`resources/kalyeah_spec.json`](../resources/kalyeah_spec.json).

## 3. Complete SRP-Batcher `half`-Precision URP Shader Library (8 Production Shaders)

**Golden SRP-Batcher Law:** Every multi-pass shader below declares `CBUFFER_START(UnityPerMaterial) ... CBUFFER_END` inside a SubShader-level `HLSLINCLUDE` block and provides custom `ShadowCaster` and `DepthOnly` passes. **NEVER use `UsePass "Universal Render Pipeline/Lit/ShadowCaster"`** — URP Lit has a different `UnityPerMaterial` CBUFFER layout and silently breaks SRP Batcher on every single hero and wall!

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
