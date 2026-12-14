// The Sanctuary plinth shared by every cloth: a Greek crepidoma in white marble with a gold key
// frieze and the zodiac inlaid on a ring of black marble (tools/blender/build_pedestal.py ->
// public/models/pedestal.glb). The veins of the marble are drawn in the shader, in object space;
// the occlusion baked in Blender (COLOR_0) darkens the joints. The sign of the open cloth glows.
// A plain procedural plinth stands in while the model loads, or if it cannot load. Phones and
// modest machines get the decimated copy (pedestal-lite.glb, same rule as the cloth models).
import * as THREE from 'three';
import { loadScene } from './gltf';
import { sanitizeNormals } from './materials';

export const PEDESTAL_URL = 'models/pedestal.glb';
export const PEDESTAL_LITE_URL = 'models/pedestal-lite.glb';
const SIGNS = ['aries', 'taurus', 'gemini', 'cancer', 'leo', 'virgo', 'libra', 'scorpio', 'sagittarius', 'capricorn', 'aquarius', 'pisces'];

const NOISE = /* glsl */ `
float pHash(vec3 p) {
  p = fract(p * 0.3183099 + 0.1);
  p *= 17.0;
  return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float pNoise(vec3 x) {
  vec3 i = floor(x);
  vec3 f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(pHash(i), pHash(i + vec3(1, 0, 0)), f.x), mix(pHash(i + vec3(0, 1, 0)), pHash(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(pHash(i + vec3(0, 0, 1)), pHash(i + vec3(1, 0, 1)), f.x), mix(pHash(i + vec3(0, 1, 1)), pHash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float pFbm(vec3 p) {
  float s = 0.0;
  float a = 0.5;
  for (int i = 0; i < 4; i++) {
    s += a * pNoise(p);
    p = p * 2.07 + vec3(3.1, 7.7, 1.3);
    a *= 0.5;
  }
  return s;
}`;

/** Baked occlusion: r near (joints, inlay edges), g far (the corners of the steps). */
const OCCLUSION = /* glsl */ `
#ifdef USE_COLOR
  diffuseColor.rgb *= clamp(vColor.r, 0.35, 1.0) * mix(1.0, clamp(vColor.g, 0.3, 1.0), 0.75);
#endif`;

interface StoneLook {
  color: string;
  vein: string;
  veins: number;
  scale: number;
  roughness: number;
  clearcoat: number;
  /** Share of the studio reflection the stone keeps (scene.environmentIntensity overrides envMapIntensity). */
  env: number;
}

/** Polished marble with veins drawn from 3D noise in the model's space. */
function stone(look: StoneLook): THREE.MeshPhysicalMaterial {
  const m = new THREE.MeshPhysicalMaterial({
    color: look.color, roughness: look.roughness, metalness: 0, clearcoat: look.clearcoat, clearcoatRoughness: 0.22,
    specularIntensity: 0.6, vertexColors: true,
  });
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, {
      uVein: { value: new THREE.Color(look.vein) }, uVeins: { value: look.veins }, uScale: { value: look.scale }, uEnv: { value: look.env },
    });
    shader.vertexShader = shader.vertexShader
      .replace('void main() {', 'varying vec3 vStone;\nvoid main() {')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n  vStone = position;');
    shader.fragmentShader = shader.fragmentShader
      .replace('void main() {', `uniform vec3 uVein;\nuniform float uVeins;\nuniform float uScale;\nuniform float uEnv;\nvarying vec3 vStone;\n${NOISE}\nvoid main() {`)
      .replace('#include <color_fragment>', `
  vec3 q = vStone * uScale;
  float warp = pFbm(q * 1.2);
  float vein = pow(1.0 - abs(sin(q.x * 2.2 + q.z * 1.4 + q.y * 3.0 + warp * 7.5)), 22.0);
  vein += 0.55 * pow(1.0 - abs(sin(q.z * 3.6 - q.x * 0.9 + pFbm(q * 2.6 + 5.0) * 9.0)), 34.0);
  float cloud = pFbm(q * 3.3 + 11.0);
  diffuseColor.rgb *= 0.9 + 0.18 * cloud;
  diffuseColor.rgb = mix(diffuseColor.rgb, uVein, clamp(vein, 0.0, 1.0) * uVeins);
${OCCLUSION}`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n  roughnessFactor = clamp(roughnessFactor + 0.1 * (cloud - 0.5), 0.04, 1.0);')
      .replace('#include <lights_fragment_maps>', `#include <lights_fragment_maps>
#if defined( RE_IndirectSpecular )
  radiance *= uEnv;
  clearcoatRadiance *= uEnv;
#endif`);
  };
  m.customProgramCacheKey = () => 'sanctuary-stone';
  return m;
}

function inlay(emissive = '#000000'): THREE.MeshPhysicalMaterial {
  const m = new THREE.MeshPhysicalMaterial({ color: '#e2ad4b', roughness: 0.24, metalness: 1, clearcoat: 0.3, vertexColors: true, emissive, emissiveIntensity: 0 });
  m.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <color_fragment>', OCCLUSION);
  };
  m.customProgramCacheKey = () => 'sanctuary-inlay';
  return m;
}

/** Soft round falloff for the aura under the lit sign. */
function radial(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!;
  const rg = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  rg.addColorStop(0, 'rgba(255,255,255,1)');
  rg.addColorStop(0.3, 'rgba(255,255,255,0.5)');
  rg.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = rg;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

/** The plain plinth shown until the sculpted one arrives (and kept if it fails to load). */
function fallback(group: THREE.Group) {
  const marble = new THREE.MeshStandardMaterial({ color: '#cfc8bc', roughness: 0.35, metalness: 0 });
  const gold = new THREE.MeshStandardMaterial({ color: '#c9a24a', roughness: 0.28, metalness: 1 });
  const tiers: Array<[number, number, number, number]> = [[1.29, 1.3, 0.06, -0.19], [1.19, 1.2, 0.075, -0.125], [1.06, 1.075, 0.088, -0.044]];
  for (const [rt, rb, h, y] of tiers) {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, 128), marble);
    m.position.y = y;
    m.receiveShadow = true;
    group.add(m);
  }
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.8, 0.005, 6, 160), gold);
  ring.rotation.x = Math.PI / 2;
  group.add(ring);
}

export class Pedestal {
  readonly group = new THREE.Group();
  private readonly marble = stone({ color: '#c9c2b6', vein: '#7f828c', veins: 0.55, scale: 2.4, roughness: 0.5, clearcoat: 0.2, env: 0.7 });
  private readonly black = stone({ color: '#080a10', vein: '#8a93a6', veins: 0.35, scale: 3.2, roughness: 0.36, clearcoat: 0.4, env: 0.75 });
  private readonly gold = inlay();
  private readonly lit = inlay('#ffb53a');
  private signs: THREE.Mesh[] = [];
  private current = -1;
  /** Warm aura on the floor under the lit sign: the strokes alone are a pixel wide at the default zoom. */
  private readonly aura = new THREE.Mesh(
    new THREE.PlaneGeometry(0.36, 0.36),
    new THREE.MeshBasicMaterial({ color: '#ffb23d', map: radial(), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0 }),
  );

  constructor() {
    fallback(this.group);
    this.aura.rotation.x = -Math.PI / 2;
    this.aura.visible = false;
    this.group.traverse((o) => (o.raycast = () => undefined));
  }

  /** Swaps the stand-in for the sculpted plinth; resolves false if the model cannot load. */
  async load(url: string): Promise<boolean> {
    let scene: THREE.Group;
    try {
      scene = await loadScene(url);
    } catch (e) {
      console.warn('[pedestal] sculpted plinth unavailable, keeping the plain one', e);
      return false;
    }
    const old = [...this.group.children];
    for (const o of old) {
      this.group.remove(o);
      o.traverse((c) => {
        const m = c as THREE.Mesh;
        m.geometry?.dispose();
        (m.material as THREE.Material | undefined)?.dispose();
      });
    }
    const signs: THREE.Mesh[] = [];
    scene.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const name = (mesh.material as THREE.Material).name;
      sanitizeNormals(mesh.geometry);
      mesh.material = name === 'marble' ? this.marble : name === 'stone' ? this.black : this.gold;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      mesh.raycast = () => undefined;
      const sign = /^pedestal_signo(\d+)$/.exec(mesh.name);
      if (sign) signs[Number(sign[1])] = mesh;
    });
    this.signs = signs;
    this.group.add(scene, this.aura);
    this.light(this.current);
    return true;
  }

  /** Lights the sign of the given cloth on the zodiac ring. */
  setSign(clothId: string) {
    this.current = SIGNS.indexOf(clothId);
    this.light(this.current);
  }

  private light(index: number) {
    this.signs.forEach((m, i) => (m.material = i === index ? this.lit : this.gold));
    const sign = this.signs[index];
    this.aura.visible = !!sign;
    if (!sign) return;
    sign.geometry.computeBoundingBox();
    const c = sign.geometry.boundingBox!.getCenter(new THREE.Vector3());
    this.aura.position.set(c.x, 0.0035, c.z);
  }

  update(t: number, cosmo: number) {
    const pulse = Math.sin(t * 1.8);
    this.lit.emissiveIntensity = 1.6 + 0.4 * pulse + cosmo * 2;
    this.aura.material.opacity = 0.32 + 0.08 * pulse + cosmo * 0.45;
  }

  dispose() {
    for (const m of [this.marble, this.black, this.gold, this.lit, this.aura.material]) m.dispose();
    this.aura.material.map?.dispose();
    this.aura.geometry.dispose();
  }
}
