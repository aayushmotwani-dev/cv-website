// node cabinet/trace.mjs: writes the numbers that the Unity test compares itself with
import { writeFileSync } from 'node:fs'
import { Plant } from './logic.js'

const p = new Plant(1.5), rows = ['left,right,stop,estop,reset,stuck,jam,step,rpm,amps'], b = x => +x
const DO = { 10: ['left', 1], 20: ['left', 0], 600: ['right', 1], 620: ['right', 0], 700: ['stop', 1], 710: ['stop', 0], 800: ['right', 1], 815: ['right', 0], 860: ['estop', 1], 900: ['estop', 0],
  1000: ['stuck', 1], 1010: ['left', 1], 1020: ['left', 0], 1300: ['stuck', 0], 1320: ['reset', 1], 1330: ['reset', 0], 1400: ['jam', 1], 1410: ['right', 1], 1420: ['right', 0], 2600: ['jam', 0], 2700: ['reset', 1], 2710: ['reset', 0], 2800: ['left', 1], 2810: ['left', 0] }
for (let i = 0; i < 3300; i++) {
  if (DO[i]) { const [k, on] = DO[i]; if (k in p.press) p.press[k] = !!on; else p[k] = !!on }
  p.step()
  rows.push([b(p.press.left), b(p.press.right), b(p.press.stop), b(p.press.estop), b(p.press.reset), b(p.stuck), b(p.jam), p.plc.step.toLowerCase(), p.rpm.toFixed(4), p.amps.toFixed(5)].join())
}
writeFileSync(new URL('unity-project/Assets/Tests/trace.csv', import.meta.url), rows.join('\n') + '\n')
console.log([...new Set(rows.slice(1).map(r => r.split(',')[7]))].join(' '))
