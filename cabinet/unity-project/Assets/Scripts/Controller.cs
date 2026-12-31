/// <summary>What the controller sees in one scan. Stop, emergency stop and overload are closed contacts: false means pressed.</summary>
public struct Inputs
{
    public bool Left, Right, Stop, EmergencyStop, Overload, StarClosed, Reset;
}

public enum Step { S040, S026, S027, Stern, Pause, Dreieck, S034 }

/// <summary>The star-delta program, step by step as in cabinet/logic.js.</summary>
public class Controller
{
    public const double Scan = 0.01, PauseTime = 0.05, FeedbackTime = 0.3;

    public double Timer;
    public Step Step { get; private set; } = Step.S040;
    public double Elapsed { get; private set; }
    public string Fault { get; private set; }
    public bool K1 => left && line && Running;
    public bool K2 => right && line && Running;
    public bool K3 => Step == Step.Dreieck;
    public bool K4 => Step == Step.Stern;
    public bool Running => Step != Step.S040 && Step != Step.S034;
    bool left, right, line;

    public Controller(double timer) => Timer = timer;

    void Go(Step next) { Step = next; Elapsed = 0; }

    public void Run(in Inputs x, double dt = Scan)
    {
        Elapsed += dt;
        bool ok = x.Stop && x.EmergencyStop && x.Overload;
        switch (Step)
        {
            case Step.S040: // ready
                left = right = line = false;
                if (ok && !x.StarClosed && x.Left != x.Right) Go(x.Left ? Step.S026 : Step.S027);
                break;
            case Step.S026: left = true; Go(Step.Stern); break;
            case Step.S027: right = true; Go(Step.Stern); break;
            case Step.Stern:
                if (x.StarClosed) line = true; // star first, then the voltage
                if (!line && Elapsed > FeedbackTime) { Fault = "K4"; Go(Step.S034); }
                else if (Elapsed >= Timer - 1e-9) Go(Step.Pause);
                break;
            case Step.Pause:
                if (Elapsed >= PauseTime - 1e-9 && !x.StarClosed) Go(Step.Dreieck);
                else if (Elapsed > FeedbackTime) { Fault = "K4"; Go(Step.S034); }
                break;
            case Step.S034: // everything off
                left = right = false;
                if (x.EmergencyStop && x.Overload && Fault == null) Go(Step.S040);
                break;
        }
        if (!ok && Running)
        {
            if (!x.Overload) Fault = "F4";
            Go(Step.S034);
            left = right = false;
        }
        if (x.Reset && x.EmergencyStop && x.Overload && !x.StarClosed) Fault = null;
    }
}
