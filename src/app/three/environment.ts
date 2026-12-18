// The Sanctuary stage: the cosmos behind it (sky.ts), a Greek marble plinth with gold inlays,
// studio reflections for the metal and the lights.
import * as THREE from 'three';
import type { BackgroundId } from '../core/state/viewer-state';
import { PEDESTAL_LITE_URL, PEDESTAL_URL, Pedestal } from './pedestal';
import { createSky, type Sky } from './sky';

/** Subtle atmospheric harmony per Saint Seiya realm (the studio reflections stay pure for gold). */
const REALM_ACCENT: Record<BackgroundId, { bg: string; rim: string; glow: string }> = {
  cosmos:    { bg: '#03050b', rim: '#aecbff', glow: '#ffb23d' },
  sanctuary: { bg: '#07060f', rim: '#d9b5ff', glow: '#ffaa44' },
  asgard:    { bg: '#030a16', rim: '#8ce0ff', glow: '#78d4ff' },
  poseidon:  { bg: '#020c18', rim: '#7ad8f5', glow: '#5cc8f0' },
  eclipse:   { bg: '#05030b', rim: '#c799ff', glow: '#e8963a' },
};

export interface Stage {
  pedestal: THREE.Group;
  glow: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>;
  stars: THREE.Points;
  sky: Sky;
  grid: THREE.GridHelper;
  key: THREE.DirectionalLight;
  /** Lights the sign of the open cloth on the plinth's zodiac ring. */
  setSign(clothId: string): void;
  /** Switches the procedural Saint Seiya sky and harmonises the rim/plinth aura. */
  setBackground(id: BackgroundId): void;
  update(t: number, cosmo: number, blueprint: boolean): void;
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

export function createStage(renderer: THREE.WebGLRenderer, scene: THREE.Scene, rich: boolean): Stage {
  scene.background = new THREE.Color('#03050b');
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
  // The shadow volume hugs the cloth in every form (measured in light space: x -1.42..1.49 m,
  // y -1.13..2.82 m, with room for the exploded view) so texels stay small. normalBias is in
  // metres: about 8 texels keeps grazing plates free of acne while overlapping plates still
  // shadow each other (the old 2 cm erased those contact shadows).
  const size = rich ? 4096 : 2048;
  key.shadow.mapSize.set(size, size);
  Object.assign(key.shadow.camera, { left: -2.2, right: 2.2, top: 3.1, bottom: -1.2, near: 3, far: 10 });
  // bias is a share of the near..far depth range (7 m). With the 2.2 PCF radius, -0.0016 keeps the
  // grazing knee plates free of acne (checked with ?debug=1) and the lames still shadow each other.
  key.shadow.bias = -0.0016;
  key.shadow.normalBias = rich ? 0.009 : 0.018;
  key.shadow.radius = 2.2; // wider kernels need more bias on grazing plates; 2.2 is the balance
  const rim = new THREE.DirectionalLight('#aecbff', 1.05);
  rim.position.set(-3.2, 2.6, -4);
  const rim2 = new THREE.DirectionalLight('#ffd28a', 0.7);
  rim2.position.set(4, 1.5, -2.5);
  const hemi = new THREE.HemisphereLight('#a8bfff', '#20140a', 0.22);
  scene.add(key, key.target, rim, rim2, hemi);

  // the cosmos: procedural sky dome and twinkling star field (see sky.ts)
  const sky = createSky(rich);
  scene.add(sky.dome, sky.stars);
  const stars = sky.stars;

  // the Greek marble plinth (pedestal.ts): a plain stand-in until the sculpted one loads
  const plinth = new Pedestal();
  const pedestal = plinth.group;
  void plinth.load(rich ? PEDESTAL_URL : PEDESTAL_LITE_URL).then((ok) => {
    if (ok) renderer.shadowMap.needsUpdate = true;
  });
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
    pedestal, glow, stars, sky, grid, key,
    setSign: (id) => plinth.setSign(id),
    setBackground(id) {
      sky.setBackground(id);
      const a = REALM_ACCENT[id];
      rim.color.set(a.rim);
      glow.material.color.set(a.glow);
      if (scene.background instanceof THREE.Color) scene.background.set(a.bg);
    },
    update(t, cosmo, blueprint) {
      plinth.update(t, cosmo);
      sky.update(t, cosmo, renderer.getPixelRatio());
      sky.dome.visible = !blueprint;
      glow.material.opacity = blueprint ? 0 : 0.05 + cosmo * 0.5 + Math.sin(t * 1.3) * 0.015;
      pedestal.visible = !blueprint;
      grid.visible = blueprint;
    },
  };
}
