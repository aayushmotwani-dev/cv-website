using System;
using System.Globalization;
using System.IO;
using NUnit.Framework;

public class StarDeltaTests
{
    static Plant Run(Plant p, double seconds, Action<Plant> watch = null)
    {
        for (int i = (int)Math.Round(seconds / Controller.Scan); i > 0; i--) { p.Tick(); watch?.Invoke(p); }
        return p;
    }

    static Plant Start(double timer, bool left = true)
    {
        var p = new Plant(timer) { Left = left, Right = !left };
        Run(p, .1);
        p.Left = p.Right = false;
        return p;
    }

    [Test]
    public void SameNumbersAsTheWebPage() // trace.csv comes from cabinet/logic.js
    {
        var lines = File.ReadAllLines("Assets/Tests/trace.csv");
        var p = new Plant(1.5);
        Assert.Greater(lines.Length, 1000);
        for (int i = 1; i < lines.Length; i++)
        {
            var c = lines[i].Split(',');
            p.Left = c[0] == "1"; p.Right = c[1] == "1"; p.Stop = c[2] == "1"; p.EmergencyStop = c[3] == "1"; p.Reset = c[4] == "1"; p.Stuck = c[5] == "1"; p.Jam = c[6] == "1";
            p.Tick();
            Assert.AreEqual(c[7], p.Plc.Step.ToString().ToLowerInvariant(), $"step in line {i}");
            Assert.AreEqual(double.Parse(c[8], CultureInfo.InvariantCulture), p.Rpm, .01, $"rpm in line {i}");
            Assert.AreEqual(double.Parse(c[9], CultureInfo.InvariantCulture), p.Amps, .001, $"amps in line {i}");
        }
    }

    [Test]
    public void StarAndDeltaAreNeverClosedTogether()
    {
        bool delta = false;
        Run(Start(1), 4, p => { Assert.IsFalse(p.Closed(3) && p.Closed(4)); delta |= p.Closed(3); });
        Assert.IsTrue(delta);
    }

    [TestCase(.02), TestCase(.5), TestCase(1.02), TestCase(1.05), TestCase(2)]
    public void EmergencyStopSwitchesEverythingOff(double after)
    {
        var p = new Plant(1) { Left = true };
        Run(p, after);
        p.EmergencyStop = true;
        p.Tick();
        Assert.IsTrue(p.AllOff);
    }

    [Test]
    public void StarClosesBeforeTheMotorGetsVoltage()
    {
        var p = new Plant(1) { Left = true };
        Run(p, .5, q => Assert.IsFalse(q.Contact(1) > 0 && !q.Closed(4)));
        Assert.IsTrue(p.Closed(1));
    }

    [Test]
    public void MotorMatchesItsDataSheet()
    {
        Assert.AreEqual(7.1, Plant.Motor(1).amps / Plant.RatedAmps, .05);
        Assert.AreEqual(2.4, Plant.Motor(1).torque / Plant.RatedTorque, .01);
        Assert.AreEqual(Plant.RatedAmps, Plant.Motor(40 / 1500.0).amps, .1);
        Assert.AreEqual(Plant.RatedTorque, Plant.Motor(40 / 1500.0).torque, .1);
    }

    [Test]
    public void StuckStarContactorPreventsDelta()
    {
        var p = Start(1);
        p.Stuck = true;
        Run(p, 3, q => Assert.IsFalse(q.Coil(3)));
        Assert.AreEqual("K4", p.Plc.Fault);
    }

    [Test]
    public void BlockedMotorTripsTheOverloadRelay()
    {
        var p = Start(1);
        p.Jam = true;
        Run(p, 12);
        Assert.IsTrue(p.AllOff);
        Assert.AreEqual("F4", p.Plc.Fault);
    }
}
