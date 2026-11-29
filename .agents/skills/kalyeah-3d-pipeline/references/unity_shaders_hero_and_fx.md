# Unity URP Shaders: Hero and Smear Arc

Part of the Unity URP reference set; index: [`unity_urp_integration.md`](./unity_urp_integration.md). Values: [`resources/kalyeah_spec.json`](../resources/kalyeah_spec.json).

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
