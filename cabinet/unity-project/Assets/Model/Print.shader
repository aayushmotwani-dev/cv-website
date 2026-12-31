// The printed labels: only the ink and the paper are visible, just above the surface
Shader "Cabinet/Print"
{
    Properties { _MainTex ("Labels", 2D) = "white" {} }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" }
        Offset -1, -2
        CGPROGRAM
        #pragma surface surf Standard alpha:fade noforwardadd nolightmap nodynlightmap nodirlightmap
        #pragma target 3.0
        struct Input { float4 color : COLOR; float2 uv_MainTex; };
        sampler2D _MainTex;
        void surf (Input IN, inout SurfaceOutputStandard o)
        {
            fixed4 c = tex2D(_MainTex, IN.uv_MainTex);
            o.Albedo = c.rgb * IN.color.r; o.Alpha = c.a; o.Smoothness = .45;
        }
        ENDCG
    }
}
