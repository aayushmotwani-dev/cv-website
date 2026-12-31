using System;

/// <summary>Contactors and motor, the same formulas as cabinet/logic.js.</summary>
public class Plant
{
    const double PullIn = 0.02, DropOut = 0.03;
    // data sheet of a usual 4 kW motor, see cabinet/README.md
    public const double RatedAmps = 7.9, RatedRpm = 1460, RatedTorque = 26, StartCurrent = 7.1;
    const double Sync = 1500, StartTorque = 2.4, PeakTorque = 3.7, Inertia = 0.33, SurgeRight = .8, SurgeLeft = 1.37, SurgeTime = 0.02;
    static readonly double PeakSlip = (1 - RatedRpm / Sync) * (PeakTorque + Math.Sqrt(PeakTorque * PeakTorque - 1));

    public readonly Controller Plc;
    public bool Left, Right, Stop, EmergencyStop, Reset;   // the hands of the operator
    public bool Stuck, Jam, Mains = true, Wired = true;    // Wired: interlocks, emergency stop and overload also act on the coils directly
    public double Time, Rpm, Amps, Heat;
    double surge;
    public Inputs Seen;
    readonly bool[] coil = new bool[4];
    readonly double[] contact = new double[4];             // K1 to K4, 0 open to 1 closed

    public Plant(double timer = 3) => Plc = new Controller(timer);
    public bool Coil(int k) => coil[k - 1];
    public double Contact(int k) => contact[k - 1];
    public bool Closed(int k) => contact[k - 1] > (coil[k - 1] ? .99 : .01);
    public bool AllOff => !(coil[0] || coil[1] || coil[2] || coil[3]);
    public bool Short => (Closed(3) && Closed(4)) || (Closed(1) && Closed(2));

    /// <summary>Torque in Nm and current in A at full voltage.</summary>
    public static (double torque, double amps) Motor(double slip)
    {
        double s = Math.Min(1, Math.Abs(slip)), k = s / PeakSlip;
        double torque = s <= PeakSlip ? (s > 0 ? 2 * PeakTorque / (k + 1 / k) : 0) : PeakTorque - (PeakTorque - StartTorque) * (s - PeakSlip) / (1 - PeakSlip);
        double rotor = 7.248 * s / Math.Sqrt(s * s + .216 * .216);
        return (Math.Sign(slip) * torque * RatedTorque, RatedAmps * Math.Sqrt(.46 * .46 + rotor * rotor));
    }

    public void Tick(double dt = Controller.Scan)
    {
        Seen = new Inputs { Left = Left, Right = Right, Stop = !Stop, EmergencyStop = !EmergencyStop, Overload = Heat < 1, StarClosed = Closed(4), Reset = Reset };
        bool[] busy = { Closed(2), Closed(1), Closed(4), Closed(3) };
        bool safe = !EmergencyStop && Heat < 1;
        Plc.Run(Seen, dt);
        coil[0] = Plc.K1; coil[1] = Plc.K2; coil[2] = Plc.K3; coil[3] = Plc.K4;
        if (Wired) for (int i = 0; i < 4; i++) coil[i] &= safe && !busy[i];
        bool deltaBefore = Closed(3);
        for (int i = 0; i < 4; i++)
        {
            bool on = coil[i] || (i == 3 && Stuck && contact[3] == 1);
            contact[i] = Math.Min(1, Math.Max(0, contact[i] + (on ? dt / PullIn : -dt / DropOut)));
        }
        if (Short) Mains = false;
        if (Reset && !Short) Mains = true;

        int turn = (Closed(1) ? -1 : 0) + (Closed(2) ? 1 : 0);
        double share = !Mains ? 0 : Closed(3) ? 1 : Closed(4) ? 1 / 3.0 : 0; // star: a third of the current and torque
        double torque = 0, amps = 0;
        if (turn != 0 && share > 0)
        {
            var now = Motor((Sync * turn - Rpm) / (Sync * turn));
            torque = turn * share * now.torque;
            if (share == 1 && !deltaBefore) surge = (turn > 0 ? SurgeRight : SurgeLeft) * StartCurrent * RatedAmps * Math.Min(1, Math.Abs(Rpm) / Sync);
            amps = Math.Max(share * now.amps, share == 1 ? surge : 0);
        }
        surge *= Math.Exp(-dt / SurgeTime);
        double speed = Rpm / Sync;
        double load = Math.Sign(Rpm) * (.8 + 22 * speed * speed) * Math.Min(1, Math.Abs(Rpm) / 5);
        double before = Rpm;
        Rpm += (torque - load) / Inertia * dt * 30 / Math.PI;
        if (torque == 0 && before * Rpm <= 0) Rpm = 0;
        if (Jam) Rpm = 0;
        Amps = amps;
        double winding = (share == 1 ? amps / Math.Sqrt(3) : amps) / (.58 * RatedAmps); // F4 sits in the wires of the windings
        Heat = Math.Max(0, Heat + (winding * winding - 1.2 * 1.2) * dt / 320 * (amps > 0 ? 1 : 4));
        if (Reset && Plc.Step != Step.Dreieck && amps == 0) Heat = Math.Min(Heat, .5);
        Time += dt;
    }
}
