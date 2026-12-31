// node cabinet/test.mjs: the tests of the page, proof that they notice a broken program, and the motor against its data sheet
import assert from 'node:assert/strict'
import { Controller, MISTAKES, Plant, RATED, TESTS, motor, runTest } from './logic.js'

const failed = Program => TESTS.filter(t => !runTest(t, Program)).map(t => t.en)
assert.deepEqual(failed(Controller), [])

for (const { en: name, Program } of MISTAKES) {
  const found = failed(Program)
  assert.ok(found.length, `no test noticed: ${name}`)
  console.log(`noticed "${name}":`, found.join(' | '))
  // on the page the hard wiring is on: no mistake in the program may cause a short circuit then
  const p = new Plant(1, Program); let short = 0
  p.tap('left').run(1.5, q => { short += q.short }); p.tap('right', 1, q => { short += q.short })
  assert.equal(short, 0, `${name}: short circuit in spite of the interlock`)
}

const near = (a, b, by, what) => assert.ok(Math.abs(a - b) <= by, `${what}: ${a} instead of ${b}`)
// data sheet: 7.1 times the current and 2.4 times the torque at the start, rated values at 1460 rpm, 6.4 A at 3/4 load and 5.0 A at half load
near(motor(1).amps / RATED.amps, 7.1, .05, 'starting current'); near(motor(1).torque / RATED.torque, 2.4, .01, 'starting torque')
near(motor(40 / 1500).amps, RATED.amps, .1, 'rated current'); near(motor(40 / 1500).torque, RATED.torque, .1, 'rated torque')
near(motor(30 / 1500).amps, 6.4, .15, '3/4 load'); near(motor(20 / 1500).amps, 5, .15, 'half load')

const start = (timer, button) => {
  const p = new Plant(timer).tap(button), out = { star: 0, delta: 0, high: 0 }
  p.run(timer + 5, q => { if (q.closed('K4')) out.star = Math.max(out.star, q.amps); if (q.closed('K3')) { out.delta = Math.max(out.delta, q.amps); out.high += (q.amps > 2 * RATED.amps) * .01 } })
  return { ...out, rpm: Math.abs(p.rpm), amps: p.amps }
}
const good = start(4, 'right'), other = start(4, 'left'), early = start(1, 'right')
near(good.star, 7.1 * RATED.amps / 3, .5, 'star draws a third')
assert.ok(other.delta > 1.5 * good.delta, 'the remaining field costs more when turning left')
assert.ok(early.high > .3 && good.high < .1, `current stays high for ${early.high} s after 1 s in star, ${good.high} s after 4 s`)
assert.ok(good.rpm > 1455 && good.amps < RATED.amps, `${good.rpm} rpm, ${good.amps} A`)

const p = new Plant(1); p.jam = true; p.tap('right'); let at = 0
p.run(20, q => { if (q.closed('K3')) at += .01 })
assert.ok(at > 4 && at < 10, `class 10 relay tripped after ${at} s in delta`)
console.log(`${TESTS.length} tests passed. Star ${good.star.toFixed(0)} A, changeover ${good.delta.toFixed(0)} A right and ${other.delta.toFixed(0)} A left, too early: ${early.high.toFixed(1)} s of high current, then ${good.rpm.toFixed(0)} rpm at ${good.amps.toFixed(1)} A. Blocked: relay trips ${at.toFixed(1)} s after delta`)
