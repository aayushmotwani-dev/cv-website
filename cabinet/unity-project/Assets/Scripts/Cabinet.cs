using System.Collections.Generic;
using System.Runtime.InteropServices;
using UnityEngine;

/// <summary>Shows the plant on the Blender model. The web page presses the buttons through SendMessage.</summary>
public class Cabinet : MonoBehaviour
{
    public Camera view;
    public Light sun, inside;
    public Material lampOff, lampGreen, lampAmber, flagRed, flagGreen;
    public TextMesh screen;

    public Plant Plant = new Plant();
    readonly Dictionary<string, Transform> parts = new Dictionary<string, Transform>();
    readonly Dictionary<string, Vector3> home = new Dictionary<string, Vector3>();
    readonly Dictionary<string, float> held = new Dictionary<string, float>();
    float clock, yaw = 6, pitch = 11, distance = 2.6f, report;
    Vector3 middle = new Vector3(.13f, .43f, 0), wantMiddle = new Vector3(.13f, .43f, 0);
    float wantDistance = 2.6f, wantYaw = 6, wantPitch = 11;
    Vector3 mouse;
    bool dragging;

#if UNITY_WEBGL && !UNITY_EDITOR
    [DllImport("__Internal")] static extern void CabinetReport(string step, string fault, float amps, float rpm);
#else
    static void CabinetReport(string step, string fault, float amps, float rpm) { }
#endif

    void Awake()
    {
        foreach (var t in GetComponentsInChildren<Transform>()) { parts[t.name] = t; home[t.name] = t.localPosition; }
#if UNITY_WEBGL && !UNITY_EDITOR
        WebGLInput.captureAllKeyboardInput = false;
#endif
    }

    // called by the page: "left", "right", "stop", "estop", "reset", "stuck", "jam"
    public void Press(string button)
    {
        switch (button)
        {
            case "estop": Plant.EmergencyStop = !Plant.EmergencyStop; break;
            case "stuck": Plant.Stuck = !Plant.Stuck; break;
            case "jam": Plant.Jam = !Plant.Jam; break;
            default: held[button] = .14f; break;
        }
    }

    public void Timer(float seconds) => Plant.Plc.Timer = seconds;

    public void Look(string where)
    {
        (wantMiddle, wantDistance, wantYaw, wantPitch) = where switch
        {
            "contactors" => (new Vector3(.355f, .565f, 0), 1.15f, 7f, 5f),
            "motor" => (new Vector3(-.31f, .16f, .1f), 1.35f, 27f, 20f),
            _ => (new Vector3(.13f, .43f, 0), 2.6f, 6f, 11f),
        };
        if (view.aspect < 1.3f) wantDistance *= where == "all" || where == "" ? 1.3f / view.aspect : 1.1f;
    }

    public void Night(int on)
    {
        bool dark = on == 1;
        view.backgroundColor = dark ? new Color32(30, 32, 30, 255) : new Color32(250, 248, 243, 255);
        sun.intensity = dark ? .45f : 1.15f;
        sun.color = dark ? new Color(.75f, .82f, .95f) : new Color(1, .96f, .9f);
        inside.intensity = dark ? 1.1f : 0;
        RenderSettings.ambientIntensity = dark ? .35f : 1;
        RenderSettings.ambientSkyColor = dark ? new Color(.2f, .21f, .24f) : new Color(.86f, .87f, .9f);
        RenderSettings.ambientEquatorColor = dark ? new Color(.13f, .13f, .14f) : new Color(.74f, .73f, .71f);
        RenderSettings.ambientGroundColor = dark ? new Color(.07f, .07f, .07f) : new Color(.52f, .5f, .47f);
    }

    void Update()
    {
        clock += Mathf.Min(Time.deltaTime, .1f);
        while (clock >= .01f)
        {
            clock -= .01f;
            Plant.Left = Hold("left"); Plant.Right = Hold("right"); Plant.Stop = Hold("stop"); Plant.Reset = Hold("reset");
            Plant.Tick();
        }
        Draw();
        Orbit();
        if ((report += Time.deltaTime) > .1f)
        {
            report = 0;
            string fault = !Plant.Mains ? "Q1" : Plant.EmergencyStop ? "ESTOP" : Plant.Plc.Fault ?? "";
            CabinetReport(Plant.Plc.Step.ToString(), fault, (float)Plant.Amps, (float)Plant.Rpm);
            screen.text = $"{(fault == "" ? Plant.Plc.Step.ToString() : fault)}\n{Mathf.Abs((float)Plant.Rpm):0} 1/min\n{Plant.Amps:0.0} A";
        }
    }

    bool Hold(string button)
    {
        if (!held.TryGetValue(button, out float left) || left <= 0) return false;
        held[button] = left - .01f;
        return true;
    }

    void Draw()
    {
        for (int k = 1; k <= 4; k++)
        {
            string name = $"K{k}_plunger";
            parts[name].localPosition = home[name] + Vector3.back * (.0015f * (float)Plant.Contact(k));
            parts[name].GetComponent<Renderer>().sharedMaterial = Plant.Contact(k) == 1 ? flagGreen : flagRed;
            Lamp($"LED_Q{k - 1}", Plant.Coil(k), lampAmber);
        }
        var x = Plant.Seen;
        Lamp("LED_I0", x.Left); Lamp("LED_I1", x.Right); Lamp("LED_I2", x.Stop); Lamp("LED_I3", x.EmergencyStop); Lamp("LED_I4", x.Overload); Lamp("LED_I5", x.StarClosed);
        Lamp("LED_run", Plant.Plc.Fault == null);
        Push("left", Plant.Left, .0035f); Push("right", Plant.Right, .0035f); Push("stop", Plant.Stop, .0035f); Push("estop", Plant.EmergencyStop, .006f);
        // more than 24 degrees a picture would look like flicker
        float turn = Mathf.Clamp((float)Plant.Rpm * 6 * Time.deltaTime, -24, 24);
        parts["Rotor"].Rotate(turn, 0, 0, Space.Self);
    }

    void Lamp(string name, bool on, Material lit = null) => parts[name].GetComponent<Renderer>().sharedMaterial = on ? lit ?? lampGreen : lampOff;
    void Push(string name, bool on, float depth) => parts["Button_" + name].localPosition = home["Button_" + name] + Vector3.down * (on ? depth : 0);

    void Orbit()
    {
        if (Input.GetMouseButtonDown(0)) { mouse = Input.mousePosition; dragging = false; }
        if (Input.GetMouseButton(0))
        {
            Vector3 way = Input.mousePosition - mouse;
            if (dragging || way.magnitude > 6)
            {
                dragging = true; mouse = Input.mousePosition;
                wantYaw = yaw = Mathf.Clamp(yaw + way.x * .3f, -70, 70);
                wantPitch = pitch = Mathf.Clamp(pitch - way.y * .3f, -4, 60);
            }
        }
        if (Input.GetMouseButtonUp(0) && !dragging && Physics.Raycast(view.ScreenPointToRay(Input.mousePosition), out var hit) && hit.transform.name.StartsWith("Button_"))
            Press(hit.transform.name.Substring(7));
        float ease = 1 - Mathf.Exp(-5 * Time.deltaTime);
        middle = Vector3.Lerp(middle, wantMiddle, ease); distance = Mathf.Lerp(distance, wantDistance, ease);
        yaw = Mathf.Lerp(yaw, wantYaw, ease); pitch = Mathf.Lerp(pitch, wantPitch, ease);
        view.transform.position = middle + Quaternion.Euler(-pitch, -yaw, 0) * Vector3.forward * distance;
        view.transform.LookAt(middle);
    }
}
