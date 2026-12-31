// Standard lighting, multiplied with the soft shadows that Blender stored in the vertices
Shader "Cabinet/Painted"
{
    Properties { _Color ("Colour", Color) = (1,1,1,1) _Glossiness ("Smoothness", Range(0,1)) = .5 _Metallic ("Metal", Range(0,1)) = 0 _Glow ("Glow", Color) = (0,0,0,0) }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows noforwardadd nolightmap nodynlightmap nodirlightmap
        #pragma target 3.0
        struct Input { float4 color : COLOR; };
        fixed4 _Color, _Glow; half _Glossiness, _Metallic;
        void surf (Input IN, inout SurfaceOutputStandard o)
        {
            o.Albedo = _Color.rgb * IN.color.r;
            o.Metallic = _Metallic; o.Smoothness = _Glossiness; o.Emission = _Glow.rgb;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
