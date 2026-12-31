// Star-delta starter: controller, contactors and motor, without any graphics.
// The steps keep the names of my PC Worx program (img/sps-stern-dreieck.webp). Added since then: star closes before the
// motor gets voltage, a pause between star and delta, a check of the star contactor, and a stop that works in every step.

export const SCAN = 0.01            // s, one cycle of the controller
export const PAUSE = 0.05           // s, both contactors off between star and delta
const PULL_IN = 0.02, DROP_OUT = 0.03 // s, a contactor needs time, and its arc needs time to go out
const FEEDBACK = 0.3                // s, after this the star contactor counts as stuck

// data sheet of a usual 4 kW motor (Siemens 1LE1003-1BB2): starting current 7.1, starting torque 2.4, breakdown torque 3.7 times the rated value
export const RATED = { amps: 7.9, rpm: 1460, torque: 26, start: 7.1 }
const SYNC = 1500, START_TORQUE = 2.4, PEAK_TORQUE = 3.7, INERTIA = 0.33   // the inertia is mostly the fan
const RATED_SLIP = 1 - RATED.rpm / SYNC, PEAK_SLIP = RATED_SLIP * (PEAK_TORQUE + Math.sqrt(PEAK_TORQUE ** 2 - 1))
// The remaining field of the motor meets the mains when delta closes. Siemens measured 0.8 times the starting current with
// the better wiring and 1.37 times with the other one. One delta contactor can only be wired well for one direction: right.
const SURGE = { right: .8, left: 1.37 }, SURGE_TIME = 0.02

/** Torque in Nm and current in A at full voltage. Kloss' formula up to the breakdown torque, then a line to the starting torque. */
export function motor(slip) {
  const s = Math.min(1, Math.abs(slip)), k = s / PEAK_SLIP
  const torque = s <= PEAK_SLIP ? (s ? 2 * PEAK_TORQUE / (k + 1 / k) : 0) : PEAK_TORQUE - (PEAK_TORQUE - START_TORQUE) * (s - PEAK_SLIP) / (1 - PEAK_SLIP)
  return { torque: Math.sign(slip) * torque * RATED.torque, amps: RATED.amps * Math.hypot(.46, 7.248 * s / Math.hypot(s, .216)) }
}

/** The program. `x` are the inputs of this scan; stop, emergency stop and overload are closed contacts, so false means pressed. */
export class Controller {
  constructor(timer = 3) { this.timer = timer; this.line = false; this.go('S040') }
  go(step) { this.step = step; this.t = 0 }

  scan(x, dt = SCAN) {
    this.t += dt
    const ok = x.S0 && x.NOT_Aus && x.F4
    switch (this.step) {
      case 'S040': // ready
        this.left = this.right = this.line = false
        if (ok && !x.K4_closed && x.Linkslauf !== x.Rechtslauf) this.go(x.Linkslauf ? 'S026' : 'S027')
        break
      case 'S026': this.left = true; this.go('Stern'); break
      case 'S027': this.right = true; this.go('Stern'); break
      case 'Stern':
        if (x.K4_closed) this.line = true // star first, then the voltage
        if (!this.line && this.t > FEEDBACK) { this.fault = 'K4'; this.go('S034') }
        else if (this.t >= this.timer - 1e-9) this.go('Pause')
        break
      case 'Pause':
        if (this.t >= PAUSE - 1e-9 && !x.K4_closed) this.go('dreieck')
        else if (this.t > FEEDBACK) { this.fault = 'K4'; this.go('S034') }
        break
      case 'S034': // everything off
        this.left = this.right = false
        if (x.NOT_Aus && x.F4 && !this.fault) this.go('S040')
        break
    }
    if (!ok && this.running) { if (!x.F4) this.fault = 'F4'; this.go('S034'); this.left = this.right = false }
    if (x.Reset && x.NOT_Aus && x.F4 && !x.K4_closed) this.fault = null
    const line = this.line && this.running
    return { K1: this.left && line, K2: this.right && line, K3: this.step === 'dreieck', K4: this.step === 'Stern' }
  }
  get running() { return !['S040', 'S034'].includes(this.step) }
}

/** The same program with one mistake each. The tests have to notice all of them. */
export const MISTAKES = [
  { en: 'No pause between star and delta', de: 'Keine Pause zwischen Stern und Dreieck',
    Program: class extends Controller { scan(x, dt) { const out = super.scan(x, dt); if (this.step === 'Pause') this.go('dreieck'); return { ...out, K3: this.step === 'dreieck' } } } },
  { en: 'Star contactor is not checked', de: 'Sternschütz wird nicht geprüft',
    Program: class extends Controller { scan(x, dt) { return super.scan(this.step === 'Pause' ? { ...x, K4_closed: false } : x, dt) } } },
  { en: 'Emergency stop is ignored', de: 'Not-Halt wird ignoriert',
    Program: class extends Controller { scan(x, dt) { return super.scan({ ...x, NOT_Aus: true }, dt) } } },
  { en: 'Overload is ignored', de: 'Überlast wird ignoriert',
    Program: class extends Controller { scan(x, dt) { return super.scan({ ...x, F4: true }, dt) } } },
  { en: 'Left and right are not locked', de: 'Links und Rechts sind nicht verriegelt',
    Program: class extends Controller { scan(x, dt) { const out = super.scan(x, dt); return { ...out, K2: out.K2 || (this.running && this.line && x.Rechtslauf) } } } },
]

/** Contactors, motor and the hands of the operator. */
export class Plant {
  constructor(timer = 3, Program = Controller) {
    this.plc = new Program(timer)
    this.time = 0; this.rpm = 0; this.amps = 0; this.angle = 0; this.heat = 0; this.surge = 0
    this.press = { left: false, right: false, stop: false, estop: false, reset: false }
    this.stuck = false                       // the star contactor is welded shut
    this.jam = false                         // something blocks the motor
    this.mains = true                        // the motor protection switch Q1
    this.wired = true                        // interlocks, emergency stop and overload also act on the coils directly
    this.coil = { K1: false, K2: false, K3: false, K4: false }
    this.contact = { K1: 0, K2: 0, K3: 0, K4: 0 } // 0 open to 1 closed
  }
  closed(k) { return this.contact[k] > (this.coil[k] ? .99 : .01) }

  step(dt = SCAN) {
    const p = this.press
    this.inputs = { Linkslauf: p.left, Rechtslauf: p.right, S0: !p.stop, NOT_Aus: !p.estop, F4: this.heat < 1, K4_closed: this.closed('K4'), Reset: p.reset }
    const busy = { K1: this.closed('K2'), K2: this.closed('K1'), K3: this.closed('K4'), K4: this.closed('K3') }, safe = !p.estop && this.heat < 1
    this.coil = this.plc.scan(this.inputs, dt)
    if (this.wired) for (const k in this.coil) this.coil[k] &&= safe && !busy[k]
    const before3 = this.closed('K3')
    for (const k in this.contact) {
      const on = this.coil[k] || (k === 'K4' && this.stuck && this.contact.K4 === 1)
      this.contact[k] = Math.min(1, Math.max(0, this.contact[k] + (on ? dt / PULL_IN : -dt / DROP_OUT)))
    }
    this.short = (this.closed('K3') && this.closed('K4')) || (this.closed('K1') && this.closed('K2'))
    if (this.short) this.mains = false
    if (p.reset && !this.short) this.mains = true

    const turn = (this.closed('K1') ? -1 : 0) + (this.closed('K2') ? 1 : 0)
    const share = !this.mains ? 0 : this.closed('K3') ? 1 : this.closed('K4') ? 1 / 3 : 0   // star: a third of the current and torque
    let torque = 0, amps = 0
    if (turn && share) {
      const now = motor((SYNC * turn - this.rpm) / (SYNC * turn))
      torque = turn * share * now.torque
      if (share === 1 && !before3) this.surge = SURGE[turn > 0 ? 'right' : 'left'] * RATED.start * RATED.amps * Math.min(1, Math.abs(this.rpm) / SYNC)
      amps = Math.max(share * now.amps, share === 1 ? this.surge : 0)
    }
    this.surge *= Math.exp(-dt / SURGE_TIME)
    const speed = this.rpm / SYNC                                        // a fan: the load grows with the square
    const load = Math.sign(this.rpm) * (.8 + 22 * speed * speed) * Math.min(1, Math.abs(this.rpm) / 5)
    const before = this.rpm
    this.rpm += (torque - load) / INERTIA * dt * 30 / Math.PI
    if (!torque && before * this.rpm <= 0) this.rpm = 0
    if (this.jam) this.rpm = 0
    this.angle += this.rpm * 2 * Math.PI / 60 * dt
    this.amps = amps
    // F4 sits in the wires of the windings and is set to 0.58 times the rated current. Class 10: trips after 4 to 10 s at 7.2 times
    const winding = share === 1 ? amps / Math.sqrt(3) : amps
    this.heat = Math.max(0, this.heat + ((winding / (.58 * RATED.amps)) ** 2 - 1.2 ** 2) * dt / 320 * (amps ? 1 : 4))
    if (p.reset && this.plc.step !== 'dreieck' && amps === 0) this.heat = Math.min(this.heat, .5)
    this.time += dt
    return this
  }

  /** Lets time pass and calls `watch` after every scan. */
  run(seconds, watch) { for (let i = Math.round(seconds / SCAN); i > 0; i--) { this.step(); watch?.(this) } return this }
  tap(button, seconds = .1, watch) { this.press[button] = true; this.run(seconds, watch); this.press[button] = false; return this }
}

// ---------------------------------------------------------------- the tests the button on the page runs
const allOff = p => !Object.values(p.coil).some(Boolean)

export const TESTS = [
  { en: 'Left button: K1 and K4 pull in, the motor turns left', de: 'Taste Links: K1 und K4 ziehen an, der Motor dreht links',
    run(make) { const p = make().tap('left').run(.5); return p.coil.K1 && p.coil.K4 && !p.coil.K2 && !p.coil.K3 && p.rpm < 0 } },
  { en: 'Right button: K2 and K4 pull in, the motor turns right', de: 'Taste Rechts: K2 und K4 ziehen an, der Motor dreht rechts',
    run(make) { const p = make().tap('right').run(.5); return p.coil.K2 && p.coil.K4 && !p.coil.K1 && !p.coil.K3 && p.rpm > 0 } },
  { en: 'Star changes to delta after the set time', de: 'Stern schaltet nach der eingestellten Zeit auf Dreieck',
    run(make) { const p = make(2); let at; p.tap('left', .1, q => { at ??= q.coil.K4 ? q.time : undefined }); const from = at; at = undefined; p.run(4, q => { at ??= q.coil.K3 ? q.time : undefined }); return Math.abs(at - from - 2 - PAUSE) < .05 && p.coil.K1 && !p.coil.K4 } },
  { en: 'Star closes before the motor gets voltage', de: 'Stern schließt, bevor der Motor Spannung bekommt',
    run(make) { let early = 0; const p = make(1).tap('right', .5, q => { early += q.contact.K2 > 0 && !q.closed('K4') }); return !early && p.closed('K2') } },
  { en: 'Star and delta are never closed together', de: 'Stern und Dreieck sind nie gleichzeitig geschlossen',
    run(make) { let bad = 0, seen = 0; make(1).tap('right').run(4, p => { bad += p.closed('K3') && p.closed('K4'); seen += p.closed('K3') }); return !bad && seen > 0 } },
  { en: 'Both buttons at once start nothing', de: 'Beide Tasten zugleich starten nichts',
    run(make) { const p = make(); p.press.left = p.press.right = true; let on = 0; p.run(1, q => { on += !allOff(q) }); return !on } },
  { en: 'Right is locked while the motor runs left', de: 'Rechts ist gesperrt, solange der Motor links läuft',
    run(make) { let bad = 0; const p = make(1).tap('left').run(3); p.tap('right', .5, q => { bad += q.coil.K2 }); return !bad && p.coil.K1 } },
  { en: 'Emergency stop switches everything off in every step', de: 'Not-Halt schaltet in jedem Schritt alles ab',
    run(make) {
      return [.02, .03, .5, 1.02, 1.04, 1.07, 2].every(t => { const p = make(1); p.press.left = true; p.run(t); const was = !allOff(p) || p.plc.running; p.press.estop = true; p.step(); const off = allOff(p); p.run(1); return was && off && allOff(p) }) } },
  { en: 'Releasing the emergency stop does not start the motor', de: 'Entriegeln des Not-Halts startet den Motor nicht',
    run(make) { const p = make(1).tap('left').run(2); p.press.estop = true; p.run(.5); p.press.estop = false; p.run(1); return allOff(p) && p.plc.step === 'S040' } },
  { en: 'A stuck star contactor stops the start before delta', de: 'Ein klebendes Sternschütz stoppt den Anlauf vor Dreieck',
    run(make) { const p = make(1); p.stuck = true; let delta = 0; p.tap('left').run(3, q => { delta += q.coil.K3 }); return !delta && allOff(p) && p.plc.fault === 'K4' } },
  { en: 'A blocked motor trips the overload relay', de: 'Ein blockierter Motor löst das Überlastrelais aus',
    run(make) { const p = make(1); p.jam = true; p.tap('left').run(12); return allOff(p) && p.plc.fault === 'F4' } },
  { en: '60,000 random scans without a short circuit', de: '60 000 zufällige Zyklen ohne Kurzschluss',
    run(make) {
      let seed = 7, bad = 0, ran = 0
      const p = make(1), random = () => (seed = seed * 16807 % 2147483647) / 2147483647, keys = Object.keys(p.press)
      for (let i = 0; i < 60000; i++) {
        if (random() < .04) { const k = keys[Math.floor(random() * keys.length)]; p.press[k] = k === 'left' || k === 'right' ? random() < .7 : random() < .25 }
        p.step(); bad += p.short; ran += p.coil.K3
      }
      return !bad && ran > 1000 } },
]


export function runTest(test, Program = Controller) {
  // without the hard wiring, otherwise it would hide the mistakes of the program
  try { return Boolean(test.run((timer = 1) => Object.assign(new Plant(timer, Program), { wired: false }))) } catch { return false }
}
