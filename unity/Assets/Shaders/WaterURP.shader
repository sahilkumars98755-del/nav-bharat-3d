// Coastal / river water for Nav-Bharat 3D (URP 17, mobile-safe, single pass).
// Fresnel mix between shallow and deep colour, two scrolling normal layers for surface motion,
// and a sun specular lobe. Depth fog is applied by the URP pipeline, not here.
Shader "NavBharat/WaterURP"
{
    Properties
    {
        _ShallowColor ("Shallow colour", Color) = (0.16, 0.42, 0.44, 1)
        _DeepColor    ("Deep colour",    Color) = (0.03, 0.10, 0.18, 1)
        _SpecColor    ("Specular",       Color) = (1.0, 0.95, 0.85, 1)
        _ScrollA      ("Scroll A (xy)",  Vector) = (0.012, 0.018, 0, 0)
        _ScrollB      ("Scroll B (xy)",  Vector) = (-0.009, 0.011, 0, 0)
        _WaveStrength ("Wave strength",  Float) = 0.35
        _Gloss        ("Gloss",          Float) = 64
        _FresnelPower ("Fresnel power",  Float) = 4.0
    }

    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent" "RenderPipeline" = "UniversalPipeline" }
        LOD 200

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Back

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                float3 normalWS : TEXCOORD0;
                float3 positionWS : TEXCOORD1;
                float2 uv : TEXCOORD2;
            };

            CBUFFER_START(UnityPerMaterial)
                float4 _ShallowColor;
                float4 _DeepColor;
                float4 _SpecColor;
                float4 _ScrollA;
                float4 _ScrollB;
                float  _WaveStrength;
                float  _Gloss;
                float  _FresnelPower;
            CBUFFER_END

            // cheap value noise, no texture fetch
            float hash21(float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float wave(float2 uv, float2 scroll, float t)
            {
                float2 p = uv * 26.0 + scroll * t;
                return hash21(floor(p)) * 0.5 + hash21(floor(p * 2.0)) * 0.25;
            }

            Varyings vert(Attributes input)
            {
                Varyings o;
                VertexPositionInputs p = GetVertexPositionInputs(input.positionOS.xyz);
                o.positionHCS = p.positionCS;
                o.positionWS = p.positionWS;
                o.normalWS = TransformObjectToWorldNormal(input.normalOS);
                o.uv = input.uv;
                return o;
            }

            half4 frag(Varyings input) : SV_Target
            {
                float t = _Time.y;
                float h = wave(input.uv, _ScrollA.xy, t) + wave(input.uv, _ScrollB.xy, t);
                float2 grad = float2(
                    wave(input.uv + float2(0.01, 0), _ScrollA.xy, t) - h,
                    wave(input.uv + float2(0, 0.01), _ScrollB.xy, t) - h);

                float3 n = normalize(input.normalWS + float3(grad.x, 0, grad.y) * _WaveStrength);
                float3 viewDir = normalize(GetWorldSpaceViewDir(input.positionWS));

                float fresnel = pow(1.0 - saturate(dot(n, viewDir)), _FresnelPower);
                half3 water = lerp(_DeepColor.rgb, _ShallowColor.rgb, saturate(h * 1.4));

                Light mainLight = GetMainLight();
                float3 halfDir = normalize(mainLight.direction + viewDir);
                float spec = pow(saturate(dot(n, halfDir)), _Gloss) * 0.6;

                half3 col = lerp(water, _SpecColor.rgb * 0.55, fresnel) + spec * mainLight.color.rgb;
                return half4(col, lerp(0.72, 0.96, fresnel));
            }
            ENDHLSL
        }
    }
    FallBack "Universal Render Pipeline/Lit"
}
