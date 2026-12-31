// The 3D cabinet on the page: draws what logic.js calculates. Loaded by index.html when the section comes near.
import {
  BackSide, Box3, BoxGeometry, CanvasTexture, Color, DirectionalLight, GLTFLoader, Mesh, MeshBasicMaterial, MeshStandardMaterial, MeshoptDecoder,
  NeutralToneMapping, OrbitControls, PCFShadowMap, PMREMGenerator, PerspectiveCamera, PlaneGeometry, PointLight, Raycaster, RepeatWrapping, RingGeometry,
  SRGBColorSpace, Scene, TextureLoader, Vector2, Vector3, WebGLRenderer,
} from './three.js'
import { Controller, MISTAKES, Plant, RATED, SCAN, TESTS, runTest } from './logic.js'

const root = document.querySelector('#cabinet'), stage = root.querySelector('.cab-stage'), canvas = stage.querySelector('canvas')
const $ = name => root.querySelector(`[data-cab="${name}"]`), $$ = name => [...root.querySelectorAll(`[data-cab="${name}"]`)]
const both = (en, de) => `<span lang="en">${en}</span><span lang="de">${de}</span>`
const html = document.documentElement, calm = matchMedia('(prefers-reduced-motion: reduce)')
const number = (n, digits = 0) => n.toLocaleString(html.lang, { minimumFractionDigits: digits, maximumFractionDigits: digits })

// ---------------------------------------------------------------- scene
// no graphics card (office computers over remote desktop, for example): the processor has to draw, so it gets less to do
const probe = document.createElement('canvas').getContext('webgl2')
const weak = /swiftshader|basic render|llvmpipe|software/i.test(probe?.getParameter(probe.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL ?? probe.RENDERER))
probe?.getExtension('WEBGL_lose_context')?.loseContext()
let fine = weak ? .5 : 1, slow = 0, still = false, moving = true // share of the full resolution while something moves; a still picture is always sharp
const renderer = new WebGLRenderer({ canvas, antialias: !weak, alpha: true })
renderer.toneMapping = NeutralToneMapping
renderer.shadowMap.enabled = !weak
renderer.shadowMap.type = PCFShadowMap
renderer.shadowMap.autoUpdate = false
const scene = new Scene(), camera = new PerspectiveCamera(28, 1, .05, 20)
// a photo studio around it, only seen in reflections: a big soft light above, two strips at the sides, a bright wall behind the camera
const studio = new Scene(), panel = (level, w, h, d, x, y, z) => { const m = new Mesh(new BoxGeometry(w, h, d), new MeshBasicMaterial({ color: new Color(level, level, level) })); m.position.set(x, y, z); studio.add(m) }
studio.add(new Mesh(new BoxGeometry(20, 12, 20), new MeshBasicMaterial({ color: 0xb4b3ae, side: BackSide })))
panel(9, 7, .1, 5, 0, 5.8, 2); panel(7, .1, 6, 1.6, -9.6, 1.5, 3); panel(5, .1, 6, 1.2, 9.6, 1.5, 4); panel(2.4, 12, 3.4, .1, 0, 1, 9.8); panel(.6, 20, .1, 20, 0, -5.8, 0)
scene.environment = new PMREMGenerator(renderer).fromScene(studio, .02).texture
const sun = new DirectionalLight(0xfff3e2, 1.9)
sun.position.set(1.1, 2.7, 2.6); sun.target.position.set(0, .35, 0); sun.castShadow = true
Object.assign(sun.shadow.camera, { left: -1.1, right: 1.1, top: 1, bottom: -1, near: .5, far: 6 })
sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 3; sun.shadow.normalBias = .004
const inside = new PointLight(0xffe2b0, 0, 1.6, 1.6)
inside.position.set(-.33, .82, .16)
scene.add(sun, sun.target, inside)

const surface = {}, loader = new TextureLoader(), sharp = Math.min(8, renderer.capabilities.getMaxAnisotropy())
const plain = weak || Math.min(window.screen.width, window.screen.height) < 700, reliefs = plain ? [] : ['plastic', 'coat', 'cast', 'brushed'] // too fine to see on a phone, and slow there
const [gltf] = await Promise.all([new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(new URL('cabinet.glb', import.meta.url).href),
  ...[...reliefs, 'wear', 'zinc', 'wood', 'labels'].map(async name => {
    const t = surface[name] = await loader.loadAsync(new URL(`textures/${name}.webp`, import.meta.url).href)
    t.anisotropy = sharp; t.flipY = false; if (name !== 'labels') t.wrapS = t.wrapT = RepeatWrapping
  })])
const model = gltf.scene, part = name => model.getObjectByName(name), meshes = o => { const all = []; o.traverse(m => m.isMesh && all.push(m)); return all }
let triangles = 0
// what lies on which surface: [relief, how deep, pictures per 100 mm]
const RELIEF = { plastic: ['plastic', .5, 4], coat: ['coat', .22, 2.6], cast: ['cast', .55, 2.2], brushed: ['brushed', .4, 1.7], zinc: ['brushed', .12, 1.2] }
const again = (t, k) => { t = t.clone(); t.repeat.set(k, k); return t }, worn = again(surface.wear, .45)
for (const m of new Set(meshes(model).map(m => m.material))) {
  const skin = m.userData.skin, relief = RELIEF[skin]
  if (skin && skin !== 'labels') m.roughnessMap = worn
  if (relief && !plain) { m.normalMap = again(surface[relief[0]], relief[2]); m.normalScale = new Vector2(relief[1], relief[1]) }
  if (skin === 'zinc') { m.map = again(surface.zinc, 1); m.map.colorSpace = SRGBColorSpace; m.roughnessMap = m.map }
  if (skin === 'wood') { m.map = again(surface.wood, .2); m.map.repeat.y = .4; m.map.colorSpace = SRGBColorSpace }
  if (skin === 'labels') { surface.labels.colorSpace = SRGBColorSpace; Object.assign(m, { map: surface.labels, side: 0, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }) }
}
for (const m of meshes(model)) { m.receiveShadow = true; m.castShadow = m.material.name !== 'print'; triangles += (m.geometry.index ?? m.geometry.attributes.position).count / 3 }
scene.add(model)
$('triangles').textContent = triangles.toLocaleString('en'); $('triangles-de').textContent = triangles.toLocaleString('de')

const lamp = (name, colour) => {
  const m = meshes(part(name))[0]; m.castShadow = false
  m.material = new MeshStandardMaterial({ color: 0x26302a, roughness: .3, emissive: colour, emissiveIntensity: 0 })
  return on => { m.material.emissiveIntensity = on ? 3 : 0; m.material.color.setHex(on ? colour : 0x26302a) }
}
const GREEN = 0x43e07a, lamps = { run: lamp('LED_run', GREEN), i: [0, 1, 2, 3, 4, 5].map(i => lamp(`LED_I${i}`, GREEN)), q: [0, 1, 2, 3, 4, 5].map(i => lamp(`LED_Q${i}`, 0xffb13d)) }
const KEYS = ['K1', 'K2', 'K3', 'K4'], plungers = KEYS.map(k => part(`${k}_plunger`)), plungerAt = plungers.map(p => p.position.z)
const flags = plungers.map(p => { const m = meshes(p)[0]; return m.material = m.material.clone() }), RED = flags[0].color.clone()
const caps = Object.fromEntries(['left', 'stop', 'right', 'estop'].map(k => [k, part(`Button_${k}`)])), capAt = caps.left.position.y
for (const k of ['left', 'right']) for (const m of meshes(caps[k])) if (m.material.name === 'white') { m.material = m.material.clone(); m.material.emissive = new Color(0x6fe39a); m.material.emissiveIntensity = 0; caps[k].cap = m.material }
const rotor = part('Rotor')

// a turning wheel would flicker at 60 pictures a second, so it blurs into a disc
const blur = new Mesh(new RingGeometry(.03, .094, 64), new MeshBasicMaterial({ color: 0xb9bdbf, transparent: true, opacity: 0, side: 2, depthWrite: false }))
blur.rotation.y = Math.PI / 2; blur.position.x = .046
rotor.parent.add(blur); blur.position.add(rotor.position)

// screen of the controller
const screen = document.createElement('canvas'); screen.width = 448; screen.height = 200
const ink = screen.getContext('2d'), picture = new CanvasTexture(screen); picture.colorSpace = SRGBColorSpace; picture.anisotropy = 8
const glass = new Mesh(new PlaneGeometry(.056, .025), new MeshBasicMaterial({ map: picture, toneMapped: false }))
glass.position.copy(part('Screen').position); glass.position.z += .0006; part('Screen').parent.add(glass)

// soft shadow of the board on the page
const soft = document.createElement('canvas'); soft.width = soft.height = 128
{ const c = soft.getContext('2d'), g = c.createRadialGradient(64, 64, 20, 64, 64, 64); g.addColorStop(0, 'rgba(0,0,0,.34)'); g.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = g; c.fillRect(0, 0, 128, 128) }
const ground = new Mesh(new PlaneGeometry(1.95, 1.05), new MeshBasicMaterial({ map: new CanvasTexture(soft), transparent: true, depthWrite: false }))
ground.rotation.x = -Math.PI / 2; ground.position.set(0, -.056, .13); scene.add(ground)

// ---------------------------------------------------------------- the contactor that comes apart
const open = part('Open'), pieces = ['X_base', 'X_core', 'X_coil', 'X_spring', 'X_armature', 'X_fixed', 'X_carrier', 'X_bridge', 'X_cover']
const APART = [-.082, -.054, -.022, .006, .036, .078, .062, .1, .15], MOVES = ['X_armature', 'X_carrier', 'X_bridge']
open.position.set(0, .1, 0)
const bodies = ['Cabinet', 'Motor', 'Station', 'Base'].map(part)
let apart = 1, pull = 0, pullTo = 0

// ---------------------------------------------------------------- the three windings: every coil swings around its own terminal
const wind = part('Wind'), board = part('W_board'), node = part('W_node'), needle = part('W_needle'), lead = meshes(part('W_lead'))[0]
wind.position.set(0, .12, 0); part('W_lead').visible = false
const MIDDLE = node.position.clone(), REACH = .105, HALF = .043
const coils = [['W_U', 90, 2], ['W_V', 330, 3], ['W_W', 210, 2]].map(([name, angle, back]) => {
  const o = part(name), a = angle * Math.PI / 180, glow = []
  for (const m of meshes(o)) if (m.material.name === 'winding') { m.material = m.material.clone(); m.material.emissive = new Color(0xff5410); m.material.emissiveIntensity = 0; glow.push(m.material) }
  const wires = [0, 1].map(() => { const w = new Mesh(lead.geometry, lead.material); w.castShadow = true; wind.add(w); return w })
  return { o, glow, wires, a, back: back * Math.PI, corner: new Vector3(Math.cos(a) * REACH, Math.sin(a) * REACH, 0).add(MIDDLE) }
})
const leadLength = new Box3().setFromBufferAttribute(lead.geometry.attributes.position).getSize(new Vector3()).x
let swing = 0, swingTo = 0, phase = 0
function layout() {
  const e = swing * swing * (3 - 2 * swing)
  for (const { o, wires, a, back, corner } of coils) {
    const way = a + Math.PI + e * Math.PI / 6, length = REACH * (1 + e * (Math.sqrt(3) - 1)), at = d => new Vector3(Math.cos(way) * d, Math.sin(way) * d, 0).add(corner)
    o.position.copy(at(length / 2)); o.rotation.set(0, 0, way - back) // turned so that the letter can be read
    const gap = length / 2 - HALF
    wires.forEach((w, i) => { w.position.copy(at(i ? length - gap / 2 : gap / 2)); w.rotation.z = way; w.scale.x = gap / leadLength })
  }
  node.scale.setScalar(Math.max(.001, 1 - e)); renderer.shadowMap.needsUpdate = true
}

// ---------------------------------------------------------------- camera
const controls = new OrbitControls(camera, canvas)
Object.assign(controls, { enableZoom: false, enablePan: false, enableDamping: true, dampingFactor: .09, minPolarAngle: .5, maxPolarAngle: 1.62, rotateSpeed: .7 })
canvas.style.touchAction = 'pan-y'
const VIEWS = { // what has to fit into the picture: middle, direction, width, height
  all: [[0, .43, .02], [.1, .2, 1], 1.52, 1.26], contactors: [[-.345, .572, -.02], [.12, .1, 1], .53, .46],
  motor: [[.31, .16, .1], [.5, .42, 1], .7, .6], open: [[0, .097, .076], [1, .3, .55], .37, .19], wind: [[0, .137, .01], [.34, .16, 1], .43, .35],
}
let view = 'all', flight = null
function goal(name) {
  const [middle, direction, w, h] = VIEWS[name], half = Math.tan(camera.fov * Math.PI / 360)
  const tall = camera.aspect < 1 && name === 'all'
  const distance = Math.max(h / 2 / half, (tall ? w * .93 : w) / 2 / half / camera.aspect)
  const target = new Vector3(...middle)
  if (name === 'all' && camera.aspect > 1.2) target.x -= .13 // room for the open door
  return { target, position: new Vector3(...direction).normalize().multiplyScalar(distance).add(target) }
}
function fly(name, now = false) {
  const stageOf = v => v === 'open' || v === 'wind' ? v : '', inner = stageOf(name), changed = inner !== stageOf(view)
  view = name
  for (const b of $$('view')) b.setAttribute('aria-pressed', b.value === name)
  root.classList.toggle('is-open', name === 'open')
  const to = goal(name)
  if (changed) {
    bodies.forEach(o => { o.visible = !inner }); open.visible = inner === 'open'; wind.visible = inner === 'wind'; ground.visible = inner !== 'open'; ground.scale.setScalar(inner ? .3 : 1); ground.position.y = inner ? .02 : -.056
    renderer.shadowMap.needsUpdate = true; light()
  }
  controls.minAzimuthAngle = name === 'open' ? -Infinity : -1.25; controls.maxAzimuthAngle = name === 'open' ? Infinity : 1.25
  if (now || changed || calm.matches) { camera.position.copy(to.position); controls.target.copy(to.target); flight = null; if (changed && inner === 'open' && !calm.matches) { apart = 0; opening = 1 } }
  else flight = { t: 0, from: { position: camera.position.clone(), target: controls.target.clone() }, to }
  wake()
}
let opening = 0
function light() {
  const dark = html.classList.contains('dark-theme')
  scene.environmentIntensity = (dark ? .34 : .62) * (view === 'open' ? 1.7 : view === 'wind' ? 1.25 : 1)
  sun.intensity = dark ? .85 : 1.9; sun.color.setHex(dark ? 0xbfd0ee : 0xfff3e2)
  inside.intensity = dark && view !== 'open' && view !== 'wind' ? .55 : 0
  ground.material.opacity = dark ? 1 : .8
  renderer.toneMappingExposure = dark ? 1.05 : 1.12
  size()
}
const resolution = share => { still = share > fine; renderer.setPixelRatio(html.classList.contains('theme-8bit') ? .28 : Math.min(devicePixelRatio, stage.clientWidth < 700 ? 2 : 1.75) * share) }
function size() {
  const { clientWidth: w, clientHeight: h } = stage
  renderer.setSize(w, h, false); resolution(fine)
  camera.aspect = w / h; camera.updateProjectionMatrix()
  wake()
}

// ---------------------------------------------------------------- operating it
let Program = Controller, plant = new Plant(3, Program), power = 0
const history = []            // [seconds, amps, connection]
const taps = new Map()
function push(name) {
  if (name === 'estop') plant.press.estop = !plant.press.estop
  else { plant.press[name] = true; taps.set(name, .14) }
  hear(); click(.25, 2400); wake()
}
const pushed = value => $$('press').find(b => b.value === value)
for (const b of $$('press')) b.addEventListener('click', () => push(b.value))
const timer = $('timer'), tellTimer = () => { plant.plc.timer = +timer.value; $('timer-value').textContent = number(+timer.value, 1) + ' s' }
timer.addEventListener('input', tellTimer)
$('stuck').addEventListener('change', e => { plant.stuck = e.target.checked; wake() })
$('jam').addEventListener('change', e => { plant.jam = e.target.checked; wake() })
$('wired').addEventListener('change', e => { plant.wired = e.target.checked; wake() })
$$('view').forEach(b => b.addEventListener('click', () => fly(b.value)))
$('home').addEventListener('click', () => { fly(view); if (view === 'open' || view === 'wind') { const to = goal(view); camera.position.copy(to.position); controls.target.copy(to.target) } })
$('apart').addEventListener('input', e => { apart = +e.target.value; opening = 0; renderer.shadowMap.needsUpdate = true; wake() })
$('coil').addEventListener('click', e => { pullTo = pullTo ? 0 : 1; e.currentTarget.setAttribute('aria-pressed', !!pullTo); hear(); click(.8, 900); wake() })
let mesh = false
$('mesh').addEventListener('click', e => { mesh = !mesh; e.currentTarget.setAttribute('aria-pressed', mesh); wake() })
const clay = new MeshStandardMaterial({ color: 0xd9d3c6, roughness: .8, vertexColors: true, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 })
const lines = new MeshBasicMaterial({ color: 0x8f3f2b, wireframe: true, transparent: true, opacity: .5 })

// ---------------------------------------------------------------- pointing at things
const at = (x, z, w, h, name, en, de) => ({ name, en, de, box: new Box3(new Vector3((x - w / 2 - 330) / 1000, (z - h / 2 + 470) / 1000, -.06), new Vector3((x + w / 2 - 330) / 1000, (z + h / 2 + 470) / 1000, .035)) })
const THINGS = [
  at(-205, 205, 56, 96, '-Q1', 'Motor protection switch', 'Motorschutzschalter'), at(-142, 205, 58, 92, '-F1', 'Miniature circuit breakers', 'Leitungsschutzschalter'),
  at(-68, 205, 64, 114, '-T1', 'Power supply, 24 V DC', 'Netzteil 24 V DC'), at(62, 205, 166, 108, '-A1', 'PLC: runs the step sequence', 'SPS: führt die Schrittkette aus'),
  at(184, 205, 46, 106, '-A2', 'Input module', 'Eingangsmodul'), at(-196, -5, 58, 96, '-K1', 'Contactor, left', 'Schütz Links'), at(-122, -5, 58, 96, '-K2', 'Contactor, right', 'Schütz Rechts'),
  at(-48, -5, 58, 96, '-K3', 'Contactor, delta', 'Schütz Dreieck'), at(26, -5, 58, 96, '-K4', 'Contactor, star', 'Schütz Stern'), at(108, -5, 60, 86, '-F4', 'Overload relay', 'Überlastrelais'),
  at(199, -5, 70, 82, '-K5', 'Coupling relays, 24 V', 'Koppelrelais 24 V'), at(-105, -215, 200, 66, '-X1', 'Terminals. The first six go to the motor', 'Klemmen. Die ersten sechs gehen zum Motor'),
]
const ray = new Raycaster(), mouse = new Vector2(), tip = $('tip'), hit = new Vector3()
function find(e) {
  const r = canvas.getBoundingClientRect(); mouse.set((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2)
  ray.setFromCamera(mouse, camera)
  if (view === 'open' || view === 'wind') return null
  for (const k in caps) if (ray.intersectObject(caps[k], true).length) return { button: k }
  if (ray.intersectObject(part('Motor'), true).length) return { name: '-M1', en: `Motor, 4 kW, ${RATED.rpm} rpm`, de: `Motor, 4 kW, ${RATED.rpm} 1/min` }
  return THINGS.find(t => ray.ray.intersectBox(t.box, hit))
}
let down = null
canvas.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; flight = null; opening = 0 })
canvas.addEventListener('pointerup', e => {
  if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6) return
  const f = find(e); down = null
  if (f?.button) push(f.button); else name(f, e)
})
canvas.addEventListener('pointermove', e => { if (e.pointerType === 'mouse' && !e.buttons) name(find(e), e) })
canvas.addEventListener('pointerleave', () => name(null))
function name(f, e) {
  canvas.style.cursor = f?.button ? 'pointer' : 'grab'
  tip.hidden = !f?.name
  if (!f?.name) return
  tip.innerHTML = `<b>${f.name}</b> ${both(f.en, f.de)}`
  const r = stage.getBoundingClientRect()
  tip.style.left = Math.min(r.width - tip.offsetWidth - 8, Math.max(8, e.clientX - r.left - tip.offsetWidth / 2)) + 'px'
  tip.style.top = Math.max(8, e.clientY - r.top - tip.offsetHeight - 14) + 'px'
}

// ---------------------------------------------------------------- sound, made here, off until someone wants it
let audio, hum, humGain, loud = false
$('sound').addEventListener('click', e => { loud = !loud; e.currentTarget.setAttribute('aria-pressed', loud); hear(); click(.6, 900); if (humGain && !loud) humGain.gain.value = 0 })
function hear() {
  if (!loud) return
  if (!audio) {
    audio = new AudioContext(); hum = audio.createOscillator(); hum.type = 'sawtooth'
    const low = audio.createBiquadFilter(); low.frequency.value = 260; humGain = audio.createGain(); humGain.gain.value = 0
    hum.connect(low).connect(humGain).connect(audio.destination); hum.start()
  }
  audio.resume()
}
function click(level, tone) {
  if (!loud || !audio) return
  const t = audio.currentTime, n = audio.sampleRate * .09, buffer = audio.createBuffer(1, n, audio.sampleRate), d = buffer.getChannelData(0)
  for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.exp(-i / audio.sampleRate * 90) + .6 * Math.sin(i / audio.sampleRate * 2 * Math.PI * 110) * Math.exp(-i / audio.sampleRate * 45)
  const s = audio.createBufferSource(), f = audio.createBiquadFilter(), g = audio.createGain(); s.buffer = buffer; f.type = 'lowpass'; f.frequency.value = tone * 2; g.gain.value = level * .5
  s.connect(f).connect(g).connect(audio.destination); s.start(t)
}

// ---------------------------------------------------------------- text beside the picture
const SAY = {
  S040: ['Ready. Press Left or Right.', 'Bereit. Links oder Rechts drücken.'], S026: ['Left', 'Links'], S027: ['Right', 'Rechts'],
  Stern: ['Star: a third of the current while the motor speeds up', 'Stern: ein Drittel des Stroms, während der Motor hochläuft'], Pause: ['Pause: both contactors open', 'Pause: beide Schütze offen'],
  dreieck: ['Delta: full torque', 'Dreieck: volles Drehmoment'], S034: ['Everything off', 'Alles aus'],
}
const VOLTS = {
  off: ['Press Left or Right and watch the windings.', 'Links oder Rechts drücken und auf die Wicklungen achten.'],
  Stern: ['Star: 230 V on every winding', 'Stern: 230 V an jeder Wicklung'], Pause: SAY.Pause,
  dreieck: ['Delta: 400 V on every winding', 'Dreieck: 400 V an jeder Wicklung'],
}
let said = '', stepShown = '', stepSince = 0
function report() {
  const { plc, press, coil } = plant
  let line = SAY[plc.step], bad = true
  if (!plant.mains) line = ['Short circuit between star and delta. Q1 has tripped. Press Reset.', 'Kurzschluss zwischen Stern und Dreieck. Q1 hat ausgelöst. Bitte quittieren.']
  else if (press.estop) line = ['Emergency stop. Press it again to release it.', 'Not-Halt. Zum Entriegeln noch einmal drücken.']
  else if (plc.fault === 'K4') line = ['Fault: K4 did not open, so K3 stays off. Free it, then press Reset.', 'Störung: K4 ist nicht abgefallen, K3 bleibt aus. K4 lösen, dann quittieren.']
  else if (plc.fault === 'F4') line = ['Fault: overload. Free the motor, then press Reset.', 'Störung: Überlast. Motor lösen, dann quittieren.']
  else { bad = false; if (view === 'wind') line = VOLTS[plc.step] ?? VOLTS.off }
  const key = line[0] + bad
  if (key !== said) { said = key; const s = $('status'); s.innerHTML = both(...line); s.classList.toggle('is-bad', bad) }
  pushed('estop').setAttribute('aria-pressed', press.estop)
  pushed('reset').disabled = !(plc.fault || !plant.mains)
  // a step that lasts one scan would never be seen: every step stays lit for a moment
  if (plc.step !== stepShown && plant.time - stepSince > (stepShown === 'S026' || stepShown === 'S027' ? .25 : stepShown === 'Pause' ? .3 : 0)) { stepShown = stepShown === 'S040' && plc.running && plc.t < .1 ? (plc.left ? 'S026' : 'S027') : plc.step; stepSince = plant.time }
  for (const s of root.querySelectorAll('[data-step]')) s.classList.toggle('is-on', s.dataset.step === stepShown)
  for (const s of root.querySelectorAll('[data-coil]')) s.classList.toggle('is-on', coil[s.dataset.coil])
  $('rpm').textContent = number(Math.abs(plant.rpm)); $('amps').textContent = number(plant.amps, 1)
}
const chart = $('chart'), pen = chart.getContext('2d')
function plot() {
  if (!chart.clientWidth) return // folded away
  const w = chart.clientWidth, h = chart.clientHeight, k = Math.min(2, devicePixelRatio), css = getComputedStyle(html), tone = n => css.getPropertyValue(n).trim()
  if (chart.width !== Math.round(w * k)) { chart.width = Math.round(w * k); chart.height = Math.round(h * k) }
  pen.setTransform(k, 0, 0, k, 0, 0); pen.clearRect(0, 0, w, h); pen.font = `11px ${tone('--mono') || 'monospace'}`; pen.textBaseline = 'middle'
  const SPAN = 9, end = Math.max(SPAN, history.at(-1)?.[0] ?? 0), X = t => 30 + (t - end + SPAN) / SPAN * (w - 34), Y = a => h - 20 - a / 84 * (h - 34)
  for (const a of [0, 20, 40, 60, 80]) { pen.strokeStyle = tone('--rule'); pen.lineWidth = 1; pen.globalAlpha = a ? .6 : 1; pen.beginPath(); pen.moveTo(30, Y(a)); pen.lineTo(w, Y(a)); pen.stroke(); pen.globalAlpha = 1; pen.fillStyle = tone('--muted'); pen.textAlign = 'right'; pen.fillText(a, 24, Y(a)) }
  const seen = history.filter(p => p[0] >= end - SPAN)
  let from = null
  pen.textAlign = 'center'
  seen.forEach((p, i) => { // name the two connections under the line
    if (p[2] !== seen[i - 1]?.[2]) from = p[0]
    if (p[2] && p[2] !== seen[i + 1]?.[2]) { const a = X(from), b = X(p[0]), word = p[2] === 'star' ? (html.lang === 'de' ? 'Stern' : 'Star') : html.lang === 'de' ? 'Dreieck' : 'Delta'; pen.fillStyle = tone(p[2] === 'star' ? '--rule' : '--accent'); pen.fillRect(a, h - 16, Math.max(1, b - a - 2), 3); if (b - a > 40) { pen.fillStyle = tone('--muted'); pen.fillText(word, (a + b) / 2, h - 5) } }
  })
  pen.strokeStyle = tone('--accent'); pen.lineWidth = 2; pen.lineJoin = 'round'; pen.beginPath()
  seen.forEach((p, i) => pen[i ? 'lineTo' : 'moveTo'](X(p[0]), Y(p[1]))); pen.stroke()
  const peak = seen.reduce((a, b) => b[1] > a[1] ? b : a, [0, 0])
  if (peak[1] > 5) { pen.fillStyle = tone('--ink'); pen.textAlign = X(peak[0]) > w - 60 ? 'right' : 'left'; pen.font = `600 12px ${tone('--sans') || 'sans-serif'}`; pen.fillText(`${number(peak[1])} A`, X(peak[0]) + (pen.textAlign === 'left' ? 6 : -6), Math.max(8, Y(peak[1]) - 6)) }
}
function show() { // the small screen inside the cabinet
  ink.fillStyle = '#07130e'; ink.fillRect(0, 0, 448, 200)
  ink.fillStyle = plant.plc.fault || !plant.mains ? '#ff7a5c' : '#9df5c0'
  ink.font = '600 54px "IBM Plex Mono", monospace'; ink.fillText(!plant.mains ? 'Q1 AUS' : plant.plc.fault ? `${plant.plc.fault}!` : plant.plc.step, 24, 74)
  ink.font = '40px "IBM Plex Mono", monospace'
  ink.fillText(`${Math.round(Math.abs(plant.rpm))} 1/min`, 24, 128); ink.fillText(`${plant.amps.toFixed(1)} A`, 24, 178)
  if (plant.plc.step === 'Stern') { ink.strokeStyle = '#9df5c0'; ink.strokeRect(270, 150, 150, 26); ink.fillRect(270, 150, 150 * Math.min(1, plant.plc.t / plant.plc.timer), 26) }
  picture.needsUpdate = true
}

// ---------------------------------------------------------------- one picture
let frame = 0, last = 0, visible = true, shown = 0, rested = false, before = {}
function wake() { moving = true; rested = false; if (!frame && visible) { last = performance.now(); frame = requestAnimationFrame(tick) } }
controls.addEventListener('change', wake)
function tick(now) {
  if (still && moving) resolution(fine)
  slow = now - last > 60 ? slow + 1 : 0
  if (slow > 12 && fine > .5) { fine = Math.max(.5, fine * .75); slow = 0; size() }
  const dt = Math.min(.05, (now - last) / 1000); last = now; frame = 0
  power += dt
  while (power >= SCAN) {
    power -= SCAN; plant.step()
    for (const [k, left] of taps) if (left <= SCAN) { plant.press[k] = false; taps.delete(k) } else taps.set(k, left - SCAN)
    if (plant.amps || plant.rpm || (history.length && plant.time - history.at(-1)[0] < .1 && history.at(-1)[1])) history.push([plant.time, plant.amps, plant.coil.K3 ? 'delta' : plant.coil.K4 ? 'star' : ''])
  }
  if (history.length > 2400) history.splice(0, 600)
  KEYS.forEach((k, i) => { const on = plant.contact[k] === 1; plungers[i].position.z = plungerAt[i] - .0015 * plant.contact[k]; flags[i].color.copy(RED); if (on) flags[i].color.setHex(GREEN); flags[i].emissive.setHex(on ? 0x1f7a40 : 0); if (plant.coil[k] !== before[k]) { if (before[k] !== undefined) click(plant.coil[k] ? 1 : .6, plant.coil[k] ? 1100 : 700); before[k] = plant.coil[k] } })
  const x = plant.inputs
  if (x) [x.Linkslauf, x.Rechtslauf, x.S0, x.NOT_Aus, x.F4, x.K4_closed].forEach((on, i) => lamps.i[i](on))
  KEYS.forEach((k, i) => lamps.q[i](plant.coil[k])); lamps.run(!plant.plc.fault)
  for (const k in caps) caps[k].position.y = capAt - (plant.press[k] ? k === 'estop' ? .006 : .0035 : 0)
  caps.left.cap.emissiveIntensity = plant.coil.K1 ? .9 : 0; caps.right.cap.emissiveIntensity = plant.coil.K2 ? .9 : 0
  const speed = Math.abs(plant.rpm), turn = plant.rpm / 60 * 2 * Math.PI * dt
  rotor.rotation.x -= Math.sign(turn) * Math.min(Math.abs(turn), .42)          // right is clockwise, seen from the shaft
  blur.material.opacity = Math.min(.72, Math.max(0, speed - 90) / 700)
  if (humGain) { humGain.gain.value = loud ? Math.min(.05, speed / 1500 * .035 + plant.amps / 900) : 0; hum.frequency.value = 30 + speed / 1500 * 70 }

  if (plant.closed('K3')) swingTo = 1; else if (plant.closed('K4')) swingTo = 0
  if (wind.visible) {
    if (swing !== swingTo) { const by = calm.matches ? 1 : dt * 2.6; swing = swingTo > swing ? Math.min(1, swing + by) : Math.max(0, swing - by); layout() }
    // the real field turns 25 times a second, here it takes a good second for one turn
    const way = plant.amps ? (plant.closed('K2') ? 1 : -1) : 0, level = Math.min(1, (plant.amps * (plant.closed('K3') ? .577 : 1) / 14) ** .6)
    phase += way * dt * (calm.matches ? 1.2 : 5); needle.rotation.z = -phase
    coils.forEach(({ glow }, i) => glow.forEach(m => { m.emissiveIntensity = level * .75 * Math.cos(phase - i * 2 * Math.PI / 3) ** 2 }))
  }
  if (open.visible) {
    if (opening) { apart = Math.min(1, apart + dt * 1.1); if (apart === 1) opening = 0; renderer.shadowMap.needsUpdate = true; $('apart').value = apart }
    if (pull !== pullTo) { pull = pullTo > pull ? Math.min(1, pull + dt * 14) : Math.max(0, pull - dt * 14); renderer.shadowMap.needsUpdate = true }
    const e = apart * apart * (3 - 2 * apart)
    pieces.forEach((p, i) => { part(p).position.z = APART[i] * e - (MOVES.includes(p) ? .0058 * pull : 0) })
    part('X_spring').scale.z = 1 - .3 * pull * (1 - e * .5)
  }
  if (flight) {
    flight.t = Math.min(1, flight.t + dt / .9); const e = 1 - (1 - flight.t) ** 3
    camera.position.lerpVectors(flight.from.position, flight.to.position, e); controls.target.lerpVectors(flight.from.target, flight.to.target, e)
    if (flight.t === 1) flight = null
  }
  const moved = controls.update()
  if (now - shown > 90) { shown = now; report(); plot(); show() }

  if (still) { /* the sharp picture is already there */ } else if (mesh) {
    ground.visible = glass.visible = blur.visible = false; scene.overrideMaterial = clay; renderer.render(scene, camera); renderer.autoClear = false
    scene.overrideMaterial = lines; renderer.render(scene, camera)
    ground.visible = view !== 'open'; glass.visible = blur.visible = renderer.autoClear = true; scene.overrideMaterial = null
  } else renderer.render(scene, camera)
  moving = flight || moved || opening || pull !== pullTo || (wind.visible && swing !== swingTo) || taps.size || speed > .5 || plant.plc.running || plant.amps || Object.values(plant.contact).some(c => c % 1) || plant.time - stepSince < .5
  const busy = moving || plant.heat > 0 // the relay cools down unseen
  if (!moving && !still && fine < 1 && !mesh) { resolution(1); renderer.render(scene, camera) }
  if (busy) { rested = false; if (visible) frame ||= requestAnimationFrame(tick) } else if (!rested) { rested = moving = true; report(); plot(); show(); frame ||= requestAnimationFrame(tick) } // one last picture, then nothing until something happens
}

// ---------------------------------------------------------------- the tests
const mistake = $('mistake'), list = $('tests')
MISTAKES.forEach((m, i) => { const o = new Option(m.en, i); o.dataset.en = m.en; o.dataset.de = m.de; mistake.add(o) })
const words = () => { for (const o of mistake.options) if (o.dataset.de) o.text = o.dataset[html.lang === 'de' ? 'de' : 'en'] }
mistake.addEventListener('change', () => {
  Program = MISTAKES[mistake.value]?.Program ?? Controller
  const { stuck, jam, wired } = plant
  plant = Object.assign(new Plant(+timer.value, Program), { stuck, jam, wired }); history.length = 0; stepShown = ''; stepSince = 0; list.replaceChildren(); $('result').textContent = ''; wake()
})
$('run-tests').addEventListener('click', async e => {
  const button = e.currentTarget; button.disabled = mistake.disabled = true
  list.innerHTML = TESTS.map(t => `<li>${both(t.en, t.de)}</li>`).join('')
  let good = 0, spent = 0
  for (const [i, t] of TESTS.entries()) {
    const begin = performance.now(), ok = runTest(t, Program); spent += performance.now() - begin; good += ok
    list.children[i].className = ok ? 'is-ok' : 'is-bad'; list.children[i].insertAdjacentHTML('afterbegin', `<b>${ok ? both('Pass', 'Gut') : both('Fail', 'Fehler')}</b>`)
    if (!calm.matches) await new Promise(r => setTimeout(r, 70))
  }
  $('result').innerHTML = good === TESTS.length ? both(`All ${good} passed in ${number(spent)} ms`, `Alle ${good} bestanden in ${number(spent)} ms`) : both(`${TESTS.length - good} of ${TESTS.length} failed: the mistake was found`, `${TESTS.length - good} von ${TESTS.length} fehlgeschlagen: der Fehler wurde gefunden`)
  button.disabled = mistake.disabled = false
})

new MutationObserver(() => { words(); tellTimer(); light(); said = ''; shown = 0 }).observe(html, { attributes: true, attributeFilter: ['class', 'lang'] })
new ResizeObserver(() => { size(); if (!flight) { const to = goal(view), away = camera.position.clone().sub(controls.target).normalize(); controls.target.copy(to.target); camera.position.copy(to.target).addScaledVector(away.lengthSq() ? away : new Vector3(0, 0, 1), to.position.distanceTo(to.target)) } }).observe(stage)
new IntersectionObserver(seen => { visible = seen.at(-1).isIntersecting; if (visible) wake(); else if (humGain) humGain.gain.value = 0 }, { rootMargin: '80px' }).observe(stage)

open.visible = wind.visible = false; layout()
words(); tellTimer(); size(); light(); fly('all', true)
renderer.shadowMap.needsUpdate = true
plant.step(); report(); show()
await renderer.compileAsync(scene, camera)
wake()
root.classList.add('is-ready')

// the motor starts by itself the first time someone sees it, and stops again; any touch of the controls ends the show
if (!calm.matches && !weak) {
  let mine = true, waits = []
  const end = () => { mine = false; waits.forEach(clearTimeout) }
  for (const kind of ['pointerdown', 'keydown', 'change']) root.addEventListener(kind, end, { once: true })
  new IntersectionObserver((seen, watch) => {
    if (seen.at(-1).intersectionRatio < .6) return
    watch.disconnect()
    if (mine) waits = [setTimeout(push, 900, 'right'), setTimeout(push, 9500, 'stop')]
  }, { threshold: .6 }).observe(stage)
}
