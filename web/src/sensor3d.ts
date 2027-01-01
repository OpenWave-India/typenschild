// An M12 inductive sensor modelled in code. One unit is one millimetre.
// Proportions follow common M12 sensors: M12x1 thread, 17 mm nuts, M12 plug. It copies no product.
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

export type Part = 'face' | 'coil' | 'board' | 'barrel' | 'nuts' | 'light' | 'plug' | 'label'

// Which part a value is about.
export const PART_OF: Record<string, Part[]> = {
  manufacturer: ['label'], type_code: ['label'], article_number: ['label'],
  sensing_distance: ['face', 'coil'], mounting: ['nuts', 'face'], switching_frequency: ['coil', 'light'],
  supply_voltage: ['plug', 'board'], output_type: ['board'], switching_function: ['board', 'light'],
  load_current: ['plug'], no_load_current: ['board'], voltage_drop: ['board'],
  thread: ['barrel', 'nuts'], housing_length: ['barrel'], housing_material: ['barrel'],
  connection: ['plug'], ambient_temperature: ['barrel', 'face', 'plug'], protection: ['face', 'plug'],
}
const INSIDE = new Set<Part>(['coil', 'board'])
// How far each part moves along the sensor when it is taken apart.
const SPREAD: Record<Part, number> = { face: 41, coil: 40, board: 40, barrel: 0, nuts: 0, light: -3, plug: -7, label: 0 }
// Parts that turn to glass when something inside them is being looked at.
const COVER = new Set<Part>(['barrel', 'nuts', 'label'])
// Middle height and size of the whole, closed and taken apart, so both fill the view.
const CLOSED = { middle: 12.8, scale: 1 }, APART = { middle: 29.8, scale: 0.64 }

/** A screw thread: a tube whose radius follows a 60 degree profile along a helix. */
function thread(radius: number, length: number, pitch: number) {
  const around = 96, along = Math.round((length / pitch) * 10), depth = 0.61 * pitch
  const points: number[] = [], index: number[] = []
  for (let j = 0; j <= along; j++) {
    const y = (j / along) * length
    const edge = Math.min(1, Math.min(y, length - y) / (pitch * 0.9)) // thread runs out at both ends
    for (let i = 0; i <= around; i++) {
      const turn = i / around, phase = (((y / pitch - turn) % 1) + 1) % 1
      const wave = Math.min(1, Math.max(0, Math.abs(phase - 0.5) * 2.6 - 0.25)) // flat crest, flat root
      const r = radius - depth * (1 - edge * (1 - wave))
      points.push(r * Math.cos(turn * Math.PI * 2), y, r * Math.sin(turn * Math.PI * 2))
      if (i < around && j < along) {
        const a = j * (around + 1) + i, b = a + around + 1
        index.push(a, b, a + 1, b, b + 1, a + 1)
      }
    }
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(points, 3))
  g.setIndex(index)
  g.computeVertexNormals()
  return g
}

// Profiles must run upwards, or the surface faces inwards.
const turned = (profile: [number, number][]) =>
  new THREE.LatheGeometry((profile[0][1] > profile.at(-1)![1] ? profile.toReversed() : profile).map(([r, y]) => new THREE.Vector2(r, y)), 96)

function nut() {
  const shape = new THREE.Shape(), r = 17 / Math.sqrt(3)
  for (let i = 0; i < 6; i++) shape[i ? 'lineTo' : 'moveTo'](r * Math.cos((i * Math.PI) / 3), r * Math.sin((i * Math.PI) / 3))
  shape.closePath()
  shape.holes.push(new THREE.Path().absarc(0, 0, 5.95, 0, Math.PI * 2, true))
  const g = new THREE.ExtrudeGeometry(shape, { depth: 2.8, bevelEnabled: true, bevelSize: 0.45, bevelThickness: 0.45, bevelSegments: 4, curveSegments: 48 })
  return g.rotateX(-Math.PI / 2)
}

/** A photo studio made of glowing panels; metal needs something to reflect. Warm side matches the scene photo. */
function studio(renderer: THREE.WebGLRenderer) {
  const room = new THREE.Scene()
  room.background = new THREE.Color(0x0b0807)
  const panel = (colour: number, power: number, w: number, h: number, x: number, y: number, z: number) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(colour).multiplyScalar(power), side: THREE.DoubleSide }))
    m.position.set(x, y, z)
    m.lookAt(0, 0, 0)
    room.add(m)
  }
  panel(0xff6a26, 9, 5, 12, -8, 1, 2)
  panel(0xfff3e8, 11, 2.2, 13, 7, 2, 4)
  panel(0xffffff, 5, 7, 3, 0, 9, 1)
  panel(0xcfe0ff, 2.5, 2, 9, 5, 0, -7)
  panel(0xff8a45, 2.2, 8, 2, -2, -8, 3)
  const pmrem = new THREE.PMREMGenerator(renderer)
  const map = pmrem.fromScene(room, 0.025).texture
  pmrem.dispose()
  return map
}

function labelTexture() {
  const c = document.createElement('canvas')
  c.width = 1024; c.height = 560
  const x = c.getContext('2d')!
  x.fillStyle = '#c4c0ba'; x.fillRect(0, 0, 1024, 560)
  x.fillStyle = '#211d1b'; x.textAlign = 'center'; x.font = '600 128px Archivo Variable, sans-serif'
  x.fillText('M12x1  4 mm', 512, 180)
  x.font = '500 100px Archivo Variable, sans-serif'
  x.fillText('10-30 V DC', 512, 325)
  x.fillText('1 L+  3 M  4 Q', 512, 465)
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  t.anisotropy = 8
  return t
}

export type Stage = {
  light(parts: Part[]): void
  apart(on: boolean): void
  measure(what: 'distance' | 'length' | null, text: string): void
  dispose(): void
}

export function mount(host: HTMLElement, tag: HTMLElement, calm: boolean): Stage {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' })
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 0.95
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  renderer.domElement.setAttribute('aria-hidden', 'true')
  host.append(renderer.domElement)

  const scene = new THREE.Scene()
  scene.environment = studio(renderer)
  const camera = new THREE.PerspectiveCamera(24, 1, 1, 900)
  const controls = new OrbitControls(camera, renderer.domElement)
  controls.enablePan = controls.enableZoom = false
  controls.enableDamping = !calm
  controls.minPolarAngle = 0.9
  controls.maxPolarAngle = 1.75
  controls.touches.ONE = null // one finger scrolls the page on phones

  const key = new THREE.DirectionalLight(0xfff0e2, 1.6)
  key.position.set(40, 90, 60)
  key.castShadow = true
  key.shadow.mapSize.set(1024, 1024)
  key.shadow.radius = 6
  Object.assign(key.shadow.camera, { left: -60, right: 60, top: 70, bottom: -70, near: 10, far: 260 })
  const fire = new THREE.PointLight(0xff5a1c, 2600, 0, 2)
  fire.position.set(-46, 4, 26)
  scene.add(key, fire)

  const nickel = () => new THREE.MeshPhysicalMaterial({ color: 0xcfcac2, metalness: 1, roughness: 0.24, clearcoat: 0.15, clearcoatRoughness: 0.4 })
  const plastic = (color: number, roughness = 0.46) => new THREE.MeshPhysicalMaterial({ color, roughness, clearcoat: 0.25, clearcoatRoughness: 0.55 })
  const groups = {} as Record<Part, THREE.Group>
  const sensor = new THREE.Group()
  const add = (part: Part, geometry: THREE.BufferGeometry, material: THREE.Material, y = 0, x = 0, z = 0) => {
    groups[part] ??= sensor.add(Object.assign(new THREE.Group(), { name: part })).children.at(-1) as THREE.Group
    const m = new THREE.Mesh(geometry, material)
    m.position.set(x, y, z)
    m.castShadow = m.receiveShadow = true
    groups[part].add(m)
    return m
  }

  // y = 0 is the lower end of the barrel, the sensing face looks up
  const shell = nickel()
  add('barrel', thread(6, 40, 1), shell)
  add('barrel', turned([[4.7, 0], [4.7, 40]]), Object.assign(nickel(), { side: THREE.DoubleSide }))
  const nutMetal = nickel()
  nutMetal.roughness = 0.3
  add('nuts', nut(), nutMetal, 25)
  add('nuts', nut(), nutMetal, 12).rotation.y = 0.35
  add('face', turned([[0, 2.6], [4.5, 2.6], [5.15, 2.35], [5.4, 1.8], [5.4, 0], [4.6, 0], [4.6, -4], [0, -4]]), plastic(0xd9531a), 40)
  // ferrite pot core with its copper winding
  add('coil', turned([[0, 0], [4.3, 0], [4.3, 4], [3.6, 4], [3.6, 1.2], [1.6, 1.2], [1.6, 4], [0, 4]]), plastic(0x26221f, 0.8), 30)
  const copper = new THREE.MeshPhysicalMaterial({ color: 0xc8713a, metalness: 1, roughness: 0.3 })
  for (let layer = 0; layer < 3; layer++)
    for (let n = 0; n < 6; n++)
      add('coil', new THREE.TorusGeometry(2 + layer * 0.55, 0.24, 10, 64).rotateX(Math.PI / 2), copper, 31.6 + n * 0.46)
  add('board', new THREE.BoxGeometry(7.4, 24, 0.9), plastic(0x1d4a36, 0.55), 15)
  const chip = plastic(0x151413, 0.5)
  add('board', new THREE.BoxGeometry(4, 4.2, 1), chip, 18, 0, 0.9)
  add('board', new THREE.BoxGeometry(2.6, 3, 1), chip, 10, 1.4, 0.9)
  const tin = nickel()
  for (let i = 0; i < 9; i++) add('board', new THREE.BoxGeometry(0.9, 0.55, 0.6), tin, 6 + i * 2.15, -2.7, 0.7)
  add('light', turned([[4.6, 0], [5.7, 0], [5.9, 0.3], [5.9, 2.7], [5.7, 3], [4.6, 3]]),
    new THREE.MeshPhysicalMaterial({ color: 0xffb63c, roughness: 0.2, transmission: 0.35, thickness: 2, emissive: 0xff9a1f, emissiveIntensity: 0.55 }), -3)
  add('plug', turned([[4.4, 0], [5.9, 0], [5.9, -4.2], [5.5, -4.6], [5.5, -6], [4.4, -6]]), nickel(), -3)
  add('plug', thread(6, 8, 1), nickel(), -17)
  add('plug', turned([[4.9, 0], [4.9, 8]]), Object.assign(nickel(), { side: THREE.DoubleSide }), -17)
  add('plug', turned([[0, 0], [4.8, 0], [4.8, 5], [0, 5]]), plastic(0x1a1817), -14)
  const gold = new THREE.MeshPhysicalMaterial({ color: 0xe6b45a, metalness: 1, roughness: 0.22 })
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2 + Math.PI / 4
    add('plug', new THREE.CapsuleGeometry(0.5, 5, 6, 16), gold, -15, 2.5 * Math.cos(a), 2.5 * Math.sin(a))
  }
  const ink = labelTexture()
  const band = new THREE.CylinderGeometry(6.03, 6.03, 8.6, 96, 1, true, -0.75, 2.5)
  add('label', band, new THREE.MeshPhysicalMaterial({ map: ink, metalness: 0.75, roughness: 0.42 }), 5.6)
  scene.add(sensor)

  // the steel plate the sensor detects, and the lines for a measured value
  const plate = new THREE.Mesh(new THREE.BoxGeometry(18, 3, 18), new THREE.MeshPhysicalMaterial({ color: 0xa9a7a4, metalness: 1, roughness: 0.42 }))
  plate.visible = false
  const gauge = new THREE.Group() // moves with the sensor
  gauge.add(plate)
  scene.add(gauge)
  const ruler = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: 0xffd9a0, transparent: true }))
  ruler.visible = false
  gauge.add(ruler)
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(240, 240).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: 0.5 }))
  floor.position.y = -31
  floor.receiveShadow = true
  scene.add(floor)

  const glowing = new THREE.Color(0xff5a14)
  const glows = Object.values(groups).flatMap((g) => g.children.map((m) => {
    const mat = ((m as THREE.Mesh).material = ((m as THREE.Mesh).material as THREE.MeshPhysicalMaterial).clone())
    mat.transparent = COVER.has(g.name as Part)
    return { part: g.name as Part, mat, own: mat.emissive.clone(), ownPower: mat.emissiveIntensity }
  }))
  let lit = new Set<Part>(), wantApart = false, open = 0, power = 0, xray = 0, down = 0, gap = 0, ends: [THREE.Vector3, THREE.Vector3] | null = null
  let frame = 0, last = 0, seen = true

  const wake = () => { if (!frame && seen) { last = performance.now(); frame = requestAnimationFrame(tick) } }
  function tick(now: number) {
    frame = 0
    const step = calm ? 1 : 1 - Math.exp(-(Math.min(now - last, 50)) / 130)
    last = now
    const goal = wantApart && !ends ? 1 : 0, look = !wantApart && [...lit].some((p) => INSIDE.has(p)) ? 1 : 0
    open += (goal - open) * step
    xray += (look - xray) * step
    down += (gap / 2 - down) * step
    power += ((lit.size ? 1 : 0) - power) * step
    for (const [part, group] of Object.entries(groups)) group.position.y = SPREAD[part as Part] * open
    for (const g of glows) {
      const on = lit.has(g.part)
      g.mat.emissive.copy(on ? glowing : g.own)
      g.mat.emissiveIntensity = on ? 0.15 + 0.75 * power : g.ownPower
      if (COVER.has(g.part)) { g.mat.opacity = 1 - 0.86 * xray; g.mat.depthWrite = xray < 0.05 }
    }
    const scale = THREE.MathUtils.lerp(CLOSED.scale, APART.scale, open)
    sensor.scale.setScalar(scale)
    sensor.position.y = -THREE.MathUtils.lerp(CLOSED.middle, APART.middle, open) * scale - down
    gauge.position.y = sensor.position.y
    const moved = controls.update()
    renderer.render(scene, camera)
    place()
    if (moved || Math.max(Math.abs(goal - open), Math.abs(look - xray), Math.abs(gap / 2 - down)) > 0.002 || (lit.size ? 1 - power : 0) > 0.01) wake()
  }
  function place() {
    if (!ends) return
    const p = ends[0].clone().add(ends[1]).multiplyScalar(0.5).add(gauge.position).project(camera)
    tag.style.transform = `translate(${((p.x + 1) / 2) * host.clientWidth + 12}px, ${((1 - p.y) / 2) * host.clientHeight}px) translateY(-50%)`
  }
  function size() {
    const w = host.clientWidth, h = host.clientHeight
    if (!w || !h) return
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
    renderer.setSize(w, h)
    camera.aspect = w / h
    const far = Math.max(178, 88 / camera.aspect)
    camera.position.copy(camera.position.lengthSq() ? camera.position.normalize().multiplyScalar(far) : new THREE.Vector3(0.46, 0.2, 0.86).multiplyScalar(far))
    camera.updateProjectionMatrix()
    wake()
  }
  camera.position.set(0, 0, 0)
  size()
  controls.addEventListener('change', wake)
  const resize = new ResizeObserver(size)
  resize.observe(host)
  const sight = new IntersectionObserver(([e]) => { seen = e.isIntersecting; wake() })
  sight.observe(host)

  return {
    light(parts) { lit = new Set(parts); wake() },
    apart(on) { wantApart = on; wake() },
    measure(what, text) {
      tag.textContent = text
      tag.hidden = !what
      ruler.visible = !!what
      ends = null
      plate.visible = what === 'distance'
      gap = 0
      if (what) {
        const top = 42.6, x = 10.5
        // drawn true to scale: the plate floats as many millimetres above the face as the datasheet says
        if (what === 'distance') gap = Math.min(20, parseFloat(text) || 4)
        ends = what === 'distance' ? [new THREE.Vector3(x, top, 0), new THREE.Vector3(x, top + gap, 0)]
          : [new THREE.Vector3(x + 2, -17, 0), new THREE.Vector3(x + 2, top, 0)]
        plate.position.y = top + gap + 1.5
        const [a, b] = ends, tick = new THREE.Vector3(2, 0, 0), reach = new THREE.Vector3(5, 0, 0)
        ruler.geometry.setFromPoints([a, b, a.clone().sub(reach), a.clone().add(tick), b.clone().sub(reach), b.clone().add(tick)])
      }
      wake()
    },
    dispose() {
      cancelAnimationFrame(frame)
      seen = false
      resize.disconnect(); sight.disconnect(); controls.dispose()
      scene.traverse((o) => { if (o instanceof THREE.Mesh || o instanceof THREE.LineSegments) { o.geometry.dispose(); (o.material as THREE.Material).dispose() } })
      ink.dispose(); scene.environment?.dispose(); renderer.dispose(); renderer.domElement.remove()
    },
  }
}
