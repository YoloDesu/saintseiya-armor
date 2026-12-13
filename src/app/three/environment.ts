// The Sanctuary stage: night-sky backdrop, starfield, a Greek marble plinth with gold inlays,
// studio reflections for the metal and the lights.
import * as THREE from 'three';

export interface Stage {
  pedestal: THREE.Group;
  glow: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>;
  stars: THREE.Points;
  grid: THREE.GridHelper;
  key: THREE.DirectionalLight;
  update(t: number, cosmo: number, blueprint: boolean): void;
}

function gradientTexture(stops: Array<[number, string]>, w = 1024, h = 600, cx = 0.5, cy = 0.42): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const g = c.getContext('2d')!;
  const rg = g.createRadialGradient(w * cx, h * cy, 0, w * cx, h * cy, Math.hypot(w, h) * 0.62);
  for (const [o, col] of stops) rg.addColorStop(o, col);
  g.fillStyle = rg;
  g.fillRect(0, 0, w, h);
  const neb = g.createRadialGradient(w * 0.2, h * 0.15, 0, w * 0.2, h * 0.15, w * 0.45);
  neb.addColorStop(0, 'rgba(70, 90, 170, 0.18)');
  neb.addColorStop(1, 'rgba(70, 90, 170, 0)');
  g.fillStyle = neb;
  g.fillRect(0, 0, w, h);
  const neb2 = g.createRadialGradient(w * 0.82, h * 0.7, 0, w * 0.82, h * 0.7, w * 0.4);
  neb2.addColorStop(0, 'rgba(160, 110, 40, 0.10)');
  neb2.addColorStop(1, 'rgba(160, 110, 40, 0)');
  g.fillStyle = neb2;
  g.fillRect(0, 0, w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function radialAlpha(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d')!;
  const rg = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  rg.addColorStop(0, 'rgba(255,255,255,1)');
  rg.addColorStop(0.35, 'rgba(255,255,255,0.45)');
  rg.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = rg;
  g.fillRect(0, 0, 256, 256);
  return new THREE.CanvasTexture(c);
}

/**
 * Reflection studio for the metal: a night-blue dome with warm softboxes at the sides and front
 * and a cool rim at the back. The top light is kept soft so up-facing plates (pauldrons, lid) do
 * not blow out to white.
 */
function studioScene(): THREE.Scene {
  const env = new THREE.Scene();
  const basic = (c: THREE.ColorRepresentation, k = 1) => new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.BackSide });
  env.add(new THREE.Mesh(new THREE.SphereGeometry(20, 32, 16), basic('#1b2a44', 1)));
  const floor = new THREE.Mesh(new THREE.CircleGeometry(20, 32), new THREE.MeshBasicMaterial({ color: '#2a2117' }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -1.5;
  env.add(floor);
  const panel = (w: number, h: number, pos: [number, number, number], color: string, k: number) => {
    const p = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(k), side: THREE.DoubleSide }));
    p.position.set(...pos);
    p.lookAt(0, 1, 0);
    env.add(p);
  };
  panel(6, 9, [-9, 2.5, 3], '#ffe7c2', 3.2);
  panel(6, 9, [9, 2.5, 2], '#fff1dc', 2.6);
  panel(13, 5, [0, 1.5, 10], '#fff0d8', 1.65);
  panel(9, 7, [0, 3, -10], '#c1d7fa', 1.2);
  panel(10, 10, [0, 12, 0], '#fff4e0', 1.1);
  panel(5, 3, [-4, 0.2, -6], '#ffb35a', 1.4);
  // thin strip boxes: the crisp highlight lines that run along polished curved plates
  panel(1.1, 12, [-6.5, 2.5, 7], '#fff6e8', 4.2);
  panel(1.1, 12, [7, 2.5, -6], '#fff1dc', 3.2);
  panel(1.4, 10, [-8, 2, -5], '#d8e6ff', 2.2);
  // diagonal softboxes close the light tent, so the plates facing the default camera angles
  // reflect warm light instead of the night sky
  panel(7, 5, [7.5, 1.6, 7.5], '#ffe9c8', 1.35);
  panel(7, 5, [-7.5, 1.6, 7.5], '#fff0dc', 1.1);
  panel(7, 5, [7.5, 1.6, -7.5], '#ffe2b8', 0.9);
  panel(7, 5, [-7.5, 1.6, -7.5], '#dfe8ff', 0.8);
  // warm bounce from the plinth, so down-facing plates do not drop to black
  panel(16, 3, [0, -1.0, 6], '#ffc77a', 0.8);
  panel(16, 3, [0, -1.0, -6], '#ffb766', 0.5);
  return env;
}

export function createStage(renderer: THREE.WebGLRenderer, scene: THREE.Scene): Stage {
  scene.background = gradientTexture([[0, '#1a2a45'], [0.45, '#0d1729'], [1, '#05080f']]);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const studio = studioScene();
  // The viewer clips everything below the plinth; that must not cut the lower half of the
  // reflection studio, or every down-facing plate would reflect black.
  const clipping = renderer.clippingPlanes;
  renderer.clippingPlanes = [];
  scene.environment = pmrem.fromScene(studio, 0.03).texture;
  renderer.clippingPlanes = clipping;
  scene.environmentIntensity = 0.88;
  pmrem.dispose();
  studio.traverse((o) => {
    const m = o as THREE.Mesh;
    m.geometry?.dispose();
    (m.material as THREE.Material | undefined)?.dispose();
  });

  const key = new THREE.DirectionalLight('#fff1da', 2.1);
  key.position.set(2.5, 5.2, 3.6);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  Object.assign(key.shadow.camera, { left: -2.6, right: 2.6, top: 3.2, bottom: -1.2, near: 0.5, far: 14 });
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.02;
  key.shadow.radius = 2.2; // wider PCF kernel: soft-edged shadows between the plates
  const rim = new THREE.DirectionalLight('#aecbff', 1.05);
  rim.position.set(-3.2, 2.6, -4);
  const rim2 = new THREE.DirectionalLight('#ffd28a', 0.7);
  rim2.position.set(4, 1.5, -2.5);
  const hemi = new THREE.HemisphereLight('#a8bfff', '#20140a', 0.22);
  scene.add(key, key.target, rim, rim2, hemi);

  // starfield
  const N = 1600;
  const pos = new Float32Array(N * 3);
  const col = new Float32Array(N * 3);
  const c = new THREE.Color();
  for (let i = 0; i < N; i++) {
    const u = Math.random() * 2 - 1;
    const th = Math.random() * Math.PI * 2;
    const r = 26 + Math.random() * 10;
    const s = Math.sqrt(1 - u * u);
    pos.set([r * s * Math.cos(th), Math.abs(u) * r * 0.9 + 1, r * s * Math.sin(th)], i * 3);
    c.setHSL(0.58 + Math.random() * 0.1, 0.5, 0.55 + Math.random() * 0.4);
    if (Math.random() < 0.12) c.set('#ffe3a3');
    const k = 0.35 + Math.random() * 0.65;
    col.set([c.r * k, c.g * k, c.b * k], i * 3);
  }
  const sg = new THREE.BufferGeometry();
  sg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  sg.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const stars = new THREE.Points(sg, new THREE.PointsMaterial({ size: 1.6, sizeAttenuation: false, vertexColors: true, transparent: true, depthWrite: false }));
  stars.raycast = () => undefined;
  scene.add(stars);

  // plinth
  const pedestal = new THREE.Group();
  const marble = new THREE.MeshStandardMaterial({ color: '#0c121e', roughness: 0.6, metalness: 0.05, envMapIntensity: 0.14 });
  const gold = new THREE.MeshStandardMaterial({ color: '#c9a24a', roughness: 0.28, metalness: 1, emissive: '#7a5a10', emissiveIntensity: 0.25 });
  const tiers: Array<[number, number, number, number]> = [[1.22, 1.26, 0.1, -0.17], [1.1, 1.13, 0.08, -0.08], [1.0, 1.03, 0.04, -0.02]];
  for (const [rt, rb, h, y] of tiers) {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, 128), marble);
    m.position.y = y;
    m.receiveShadow = true;
    pedestal.add(m);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(rt + 0.004, 0.007, 8, 160), gold);
    ring.rotation.x = Math.PI / 2;
    ring.position.y = y + h / 2;
    pedestal.add(ring);
  }
  const inner = new THREE.Mesh(new THREE.TorusGeometry(0.82, 0.004, 6, 160), gold);
  inner.rotation.x = Math.PI / 2;
  inner.position.y = 0.002;
  pedestal.add(inner);
  for (let k = 0; k < 12; k++) {
    const a = (k / 12) * Math.PI * 2;
    const dot = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.006, 16), gold);
    dot.position.set(Math.cos(a) * 0.91, 0.002, Math.sin(a) * 0.91);
    pedestal.add(dot);
  }
  pedestal.traverse((o) => (o.raycast = () => undefined));
  scene.add(pedestal);

  const glow = new THREE.Mesh(
    new THREE.PlaneGeometry(2.6, 2.6),
    new THREE.MeshBasicMaterial({ color: '#ffb23d', map: radialAlpha(), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.12 }),
  );
  glow.rotation.x = -Math.PI / 2;
  glow.position.y = 0.004;
  glow.raycast = () => undefined;
  scene.add(glow);

  const grid = new THREE.GridHelper(5, 25, '#2f7a92', '#173247');
  grid.position.y = 0.003;
  grid.visible = false;
  grid.raycast = () => undefined;
  scene.add(grid);

  return {
    pedestal, glow, stars, grid, key,
    update(t, cosmo, blueprint) {
      stars.rotation.y = t * 0.004;
      glow.material.opacity = blueprint ? 0 : 0.05 + cosmo * 0.5 + Math.sin(t * 1.3) * 0.015;
      pedestal.visible = !blueprint;
      grid.visible = blueprint;
    },
  };
}
