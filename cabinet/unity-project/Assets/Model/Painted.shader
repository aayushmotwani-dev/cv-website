// Standard lighting with the surfaces from textures.py, multiplied with the soft shadows that Blender stored in the vertices
Shader "Cabinet/Painted"
{
    Properties
    {
        _Color ("Colour", Color) = (1,1,1,1) _Glossiness ("Smoothness", Range(0,1)) = .5 _Metallic ("Metal", Range(0,1)) = 0 _Glow ("Glow", Color) = (0,0,0,0)
        _MainTex ("Picture", 2D) = "white" {} _Worn ("Roughness", 2D) = "white" {} [Normal] _Relief ("Relief", 2D) = "bump" {}
        _Deep ("Depth of the relief", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows noforwardadd nolightmap nodynlightmap nodirlightmap
        #pragma target 3.0
        struct Input { float4 color : COLOR; float2 uv_MainTex; float2 uv_Worn; float2 uv_Relief; };
        sampler2D _MainTex, _Worn, _Relief;
        fixed4 _Color, _Glow; half _Glossiness, _Metallic, _Deep;
        void surf (Input IN, inout SurfaceOutputStandard o)
        {
            o.Albedo = _Color.rgb * tex2D(_MainTex, IN.uv_MainTex).rgb * IN.color.r;
            o.Metallic = _Metallic; o.Smoothness = 1 - (1 - _Glossiness) * tex2D(_Worn, IN.uv_Worn).g; o.Emission = _Glow.rgb;
            o.Normal = UnpackScaleNormal(tex2D(_Relief, IN.uv_Relief), _Deep);
        }
        ENDCG
    }
    FallBack "Diffuse"
}
