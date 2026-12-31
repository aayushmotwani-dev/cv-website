using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>Sets up the materials and the scene, then builds the web version: -executeMethod Build.Web</summary>
public static class Build
{
    const string Scene = "Assets/Cabinet.unity", Fbx = "Assets/Model/cabinet.fbx", Folder = "Assets/Model/Materials";

    [System.Serializable] class Paint { public string name, colour, skin; public float rough, metal; }
    [System.Serializable] class Paints { public Paint[] all; }

    static Material Make(string name, Color colour, float smooth, float metal, Color glow = default)
    {
        string path = $"{Folder}/{name}.mat";
        var m = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (!m) AssetDatabase.CreateAsset(m = new Material(Shader.Find("Cabinet/Painted")), path);
        m.SetColor("_Color", colour); m.SetFloat("_Glossiness", smooth); m.SetFloat("_Metallic", metal); m.SetColor("_Glow", glow);
        EditorUtility.SetDirty(m);
        return m;
    }

    /// <summary>The same surfaces and depths as in view.js.</summary>
    static void Dress(Material m, string skin)
    {
        if (string.IsNullOrEmpty(skin)) return;
        m.SetTexture("_Worn", Picture("wear")); m.SetTextureScale("_Worn", Vector2.one * .45f);
        var (relief, deep, repeat) = skin switch
        {
            "plastic" => ("plastic", .5f, 4f), "coat" => ("coat", .22f, 2.6f), "cast" => ("cast", .55f, 2.2f),
            "brushed" => ("brushed", .4f, 1.7f), "zinc" => ("brushed", .12f, 1.2f), _ => (null, 0, 0),
        };
        if (relief != null) { m.SetTexture("_Relief", Picture(relief)); m.SetFloat("_Deep", deep); m.SetTextureScale("_Relief", Vector2.one * repeat); }
        if (skin == "zinc") { m.SetTexture("_MainTex", Picture("zinc")); m.SetTexture("_Worn", Picture("zinc")); m.SetTextureScale("_Worn", Vector2.one); }
        if (skin == "wood") { m.SetTexture("_MainTex", Picture("wood")); m.SetTextureScale("_MainTex", new Vector2(.2f, .4f)); }
        if (skin == "labels") { m.shader = Shader.Find("Cabinet/Print"); m.SetTexture("_MainTex", Picture("labels")); }
    }

    static Texture2D Picture(string name)
    {
        string path = $"Assets/Model/Textures/{name}.png";
        var i = (TextureImporter)AssetImporter.GetAtPath(path);
        bool relief = name is "plastic" or "coat" or "cast" or "brushed", sheet = name == "labels";
        i.textureType = relief ? TextureImporterType.NormalMap : TextureImporterType.Default;
        i.sRGBTexture = !relief && name != "wear"; i.alphaIsTransparency = sheet; i.wrapMode = sheet ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
        i.anisoLevel = 8; i.maxTextureSize = sheet ? 2048 : name == "wood" ? 1024 : 256;
        i.SaveAndReimport();
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    [MenuItem("Cabinet/Create scene")]
    public static void CreateScene()
    {
        PlayerSettings.colorSpace = ColorSpace.Linear;
        if (!AssetDatabase.IsValidFolder(Folder)) AssetDatabase.CreateFolder("Assets/Model", "Materials");
        var importer = (ModelImporter)AssetImporter.GetAtPath(Fbx);
        importer.importAnimation = importer.importCameras = importer.importLights = false;
        importer.animationType = ModelImporterAnimationType.None;
        importer.importNormals = ModelImporterNormals.Import; importer.importTangents = ModelImporterTangents.CalculateMikk;
        importer.meshCompression = ModelImporterMeshCompression.Medium;
        foreach (var p in JsonUtility.FromJson<Paints>(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Model/materials.json").text).all)
        {
            ColorUtility.TryParseHtmlString(p.colour, out var colour);
            var m = Make(p.name, colour, 1 - p.rough, p.metal);
            Dress(m, p.skin);
            importer.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), p.name), m);
        }
        importer.SaveAndReimport();

        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
        var model = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Fbx));
        model.name = "Cabinet_root";
        var all = model.GetComponentsInChildren<Transform>().ToDictionary(t => t.name, t => t);
        all["Open"].gameObject.SetActive(false); all["Wind"].gameObject.SetActive(false);
        foreach (var b in new[] { "left", "right", "stop", "estop" }) all["Button_" + b].gameObject.AddComponent<MeshCollider>();

        var holder = new GameObject("Cabinet3D");
        model.transform.SetParent(holder.transform);
        var c = holder.AddComponent<Cabinet>();
        c.view = new GameObject("Camera").AddComponent<Camera>();
        c.view.clearFlags = CameraClearFlags.SolidColor; c.view.fieldOfView = 28; c.view.nearClipPlane = .05f; c.view.farClipPlane = 12; c.view.allowHDR = false;
        c.sun = new GameObject("Sun").AddComponent<Light>();
        c.sun.type = LightType.Directional; c.sun.shadows = LightShadows.Soft; c.sun.shadowStrength = .5f; c.sun.shadowBias = .01f; c.sun.shadowNormalBias = .2f;
        c.sun.transform.rotation = Quaternion.LookRotation(new Vector3(1.1f, -2.7f, -2.6f));
        c.inside = new GameObject("Lamp in the cabinet").AddComponent<Light>();
        c.inside.type = LightType.Point; c.inside.range = 1.1f; c.inside.color = new Color(1, .87f, .66f); c.inside.renderMode = LightRenderMode.ForceVertex;
        c.inside.transform.position = new Vector3(.33f, .8f, .14f);
        c.lampOff = Make("lamp_off", new Color(.12f, .16f, .14f), .7f, 0);
        c.lampGreen = Make("lamp_green", new Color(.2f, .8f, .4f), .7f, 0, new Color(.2f, .85f, .42f));
        c.lampAmber = Make("lamp_amber", new Color(1, .66f, .2f), .7f, 0, new Color(1, .6f, .15f));
        c.flagRed = Make("accent", new Color32(168, 67, 47, 255), .55f, 0);
        c.flagGreen = Make("flag_green", new Color(.2f, .75f, .4f), .55f, 0, new Color(.05f, .3f, .14f));
        var text = new GameObject("Screen text").AddComponent<TextMesh>();
        text.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf"); text.GetComponent<MeshRenderer>().sharedMaterial = text.font.material;
        text.fontSize = 48; text.characterSize = .0015f; text.lineSpacing = .9f; text.anchor = TextAnchor.UpperLeft; text.color = new Color(.62f, .96f, .75f);
        text.transform.SetPositionAndRotation(all["Screen"].position + new Vector3(.026f, .0115f, .001f), Quaternion.Euler(0, 180, 0));
        text.transform.SetParent(all["Screen"], true);
        c.screen = text;

        RenderSettings.ambientMode = AmbientMode.Trilight;
        RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
        RenderSettings.customReflectionTexture = Studio();
        c.Night(0);
        EditorSceneManager.SaveScene(scene, Scene);
        AssetDatabase.SaveAssets();
    }

    /// <summary>A soft studio: bright above and at the sides, warm below. Metal needs something to reflect.</summary>
    static Cubemap Studio()
    {
        const string path = "Assets/Model/Studio.cubemap";
        var map = AssetDatabase.LoadAssetAtPath<Cubemap>(path);
        if (map) return map;
        map = new Cubemap(64, TextureFormat.RGBA32, true);
        foreach (var face in new[] { CubemapFace.PositiveX, CubemapFace.NegativeX, CubemapFace.PositiveY, CubemapFace.NegativeY, CubemapFace.PositiveZ, CubemapFace.NegativeZ })
            for (int y = 0; y < 64; y++)
                for (int x = 0; x < 64; x++)
                {
                    float v = 1 - y / 63f, box = Mathf.SmoothStep(0, 1, 1 - Mathf.Abs(x / 63f - .5f) * 2.4f) * Mathf.SmoothStep(0, 1, 1 - Mathf.Abs(v - .62f) * 3);
                    float level = face == CubemapFace.PositiveY ? .85f : face == CubemapFace.NegativeY ? .34f : Mathf.Lerp(.36f, .62f, v) + box * .5f;
                    map.SetPixel(face, x, y, new Color(level, level * .985f, level * .95f));
                }
        map.Apply(true);
        AssetDatabase.CreateAsset(map, path);
        return map;
    }

    public static void Web()
    {
        CreateScene();
        PlayerSettings.productName = "Star-delta starter"; PlayerSettings.companyName = "Aayush Motwani";
        PlayerSettings.stripEngineCode = true;
        PlayerSettings.SetManagedStrippingLevel(UnityEditor.Build.NamedBuildTarget.WebGL, ManagedStrippingLevel.High);
        PlayerSettings.SetIl2CppCodeGeneration(UnityEditor.Build.NamedBuildTarget.WebGL, UnityEditor.Build.Il2CppCodeGeneration.OptimizeSize);
        PlayerSettings.SplashScreen.show = false;
        PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Brotli;
        PlayerSettings.WebGL.decompressionFallback = false;
        PlayerSettings.WebGL.exceptionSupport = WebGLExceptionSupport.None;
        PlayerSettings.WebGL.dataCaching = true;
        for (int i = 0; i < QualitySettings.names.Length; i++)
        {
            QualitySettings.SetQualityLevel(i);
            QualitySettings.antiAliasing = 4; QualitySettings.shadows = ShadowQuality.All; QualitySettings.shadowResolution = ShadowResolution.VeryHigh; QualitySettings.shadowDistance = 5; QualitySettings.shadowCascades = 1;
        }
        var report = BuildPipeline.BuildPlayer(new[] { Scene }, "Build/web", BuildTarget.WebGL, BuildOptions.None);
        Debug.Log($"BUILD {report.summary.result} {report.summary.totalSize / 1024} KB in {report.summary.totalTime.TotalSeconds:0} s");
        EditorApplication.Exit(report.summary.result == UnityEditor.Build.Reporting.BuildResult.Succeeded ? 0 : 1);
    }
}
