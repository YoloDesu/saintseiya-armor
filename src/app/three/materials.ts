// Finishes and material slots. Every piece owns its own material set (so one can glow when
// selected); meshes are merged per slot to keep draw calls low. Shells are open and
// double-sided: back faces are darkened and the inside of each plate uses the darker `inner`
// slot, so the empty cloth reads as hollow metal.
//
// The sculpted model carries occlusion baked in Blender as vertex colours (COLOR_0):
//   r  near occlusion (engravings, seams): darkens the metal like a figure's panel-line wash
//   g  far occlusion (inside of shells, gaps between plates): dims reflected light
//   b  convex edges: a touch smoother, so they catch the highlights
// Procedural geometry gets a neutral (1, 1, 0) colour.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { FinishId } from '../core/state/viewer-state';

export type Slot = 'gold' | 'trim' | 'pale' | 'dark' | 'gem' | 'inner';
const SLOTS: Slot[] = ['gold', 'trim', 'pale', 'dark', 'gem', 'inner'];

interface PbrSpec {
  color: string;
  roughness: number;
  clearcoat?: number;
  metalness?: number;
}

const PBR: Record<Exclude<FinishId, 'anime'>, Record<Slot, PbrSpec>> = {
  classic: {
    gold: { color: '#dea53d', roughness: 0.21, clearcoat: 0.35 },
    trim: { color: '#f4cb5e', roughness: 0.16, clearcoat: 0.4 },
    pale: { color: '#ecd6a0', roughness: 0.2, clearcoat: 0.3 },
    dark: { color: '#4a3514', roughness: 0.55, metalness: 0.8 },
    gem: { color: '#2f73ea', roughness: 0.06, clearcoat: 1, metalness: 0.15 },
    inner: { color: '#4a3217', roughness: 0.58 },
  },
  polished: {
    gold: { color: '#f0b844', roughness: 0.14, clearcoat: 0.8 },
    trim: { color: '#ffe28a', roughness: 0.1, clearcoat: 0.9 },
    pale: { color: '#f8e8bd', roughness: 0.12, clearcoat: 0.8 },
    dark: { color: '#5a4218', roughness: 0.4, metalness: 0.8 },
    gem: { color: '#3b82ff', roughness: 0.03, clearcoat: 1, metalness: 0.2 },
    inner: { color: '#563b1a', roughness: 0.5 },
  },
  antique: {
    gold: { color: '#9a6c28', roughness: 0.52 },
    trim: { color: '#c3913d', roughness: 0.4 },
    pale: { color: '#bb9c64', roughness: 0.5 },
    dark: { color: '#33230c', roughness: 0.7, metalness: 0.7 },
    gem: { color: '#1f4fa8', roughness: 0.18, clearcoat: 0.6, metalness: 0.15 },
    inner: { color: '#33230d', roughness: 0.7 },
  },
};

const TOON: Record<Slot, string> = { gold: '#f7c312', trim: '#ffdf4d', pale: '#f6dfa0', dark: '#6b3f06', gem: '#3d86ff', inner: '#9a6a12' };

/**
 * Shared uniforms of every cloth material: how strongly the baked occlusion shows, the uneven
 * polish and how dark the back faces are. The ?debug=1 panel switches them off to tell baked
 * shading apart from lighting and geometry.
 */
export const OCCLUSION = {
  uOccNear: { value: 0.85 },
  uOccFar: { value: 0.8 },
  uEdge: { value: 0.35 },
  uPolish: { value: 1 },
  uBackDim: { value: 0.3 },
};

interface ShaderSource {
  vertexShader: string;
  fragmentShader: string;
  uniforms: Record<string, { value: unknown }>;
}

/** A zero-length interpolated normal would turn into NaN and bloom into a coloured sparkle. */
const SAFE_NORMAL = THREE.ShaderChunk.normal_fragment_begin.replace(
  'vec3 normal = normalize( vNormal );',
  'vec3 normal = dot( vNormal, vNormal ) > 1e-12 ? normalize( vNormal ) : vec3( 0.0, 0.0, 1.0 );',
);

/** Cheap 3D value noise, used for the uneven polish of hand-finished metal. */
const NOISE = `
varying vec3 vObjPos;
float hash3(vec3 p) {
  p = fract(p * 0.3183099 + 0.1);
  p *= 17.0;
  return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float vnoise(vec3 x) {
  vec3 i = floor(x);
  vec3 f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(hash3(i), hash3(i + vec3(1, 0, 0)), f.x), mix(hash3(i + vec3(0, 1, 0)), hash3(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(hash3(i + vec3(0, 0, 1)), hash3(i + vec3(1, 0, 1)), f.x), mix(hash3(i + vec3(0, 1, 1)), hash3(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
`;

/**
 * Applies the baked occlusion. The limits matter: a near-black base colour combined with a
 * sharpened highlight produced single-pixel fireflies that the bloom pass smeared into colour.
 * Physical materials also get a faint, object-space variation of polish and tone, so large
 * plates do not look like perfect CG mirrors.
 */
const shadeMetal = (shader: ShaderSource) => {
  Object.assign(shader.uniforms, OCCLUSION);
  shader.vertexShader = shader.vertexShader
    .replace('void main() {', 'varying vec3 vObjPos;\nvoid main() {')
    .replace('#include <begin_vertex>', '#include <begin_vertex>\n  vObjPos = position;');
  shader.fragmentShader = shader.fragmentShader
    .replace('void main() {', `uniform float uOccNear;\nuniform float uOccFar;\nuniform float uEdge;\nuniform float uPolish;\nuniform float uBackDim;\n${NOISE}\nvoid main() {`)
    .replace(
      '#include <color_fragment>',
      `#ifdef USE_COLOR
  float occNear = clamp(mix(1.0, vColor.r, uOccNear), 0.25, 1.0);
  float occFar = clamp(mix(1.0, vColor.g, uOccFar), 0.2, 1.0);
  diffuseColor.rgb *= occNear;
#endif
#ifdef STANDARD
  float polish = vnoise(vObjPos * 9.0) * 0.6 + vnoise(vObjPos * 41.0) * 0.3 + vnoise(vObjPos * 160.0) * 0.1;
  diffuseColor.rgb *= mix(1.0, 0.95 + 0.1 * polish, uPolish);
#endif`,
    )
    .replace(
      '#include <roughnessmap_fragment>',
      `#include <roughnessmap_fragment>
#ifdef USE_COLOR
  roughnessFactor = min(1.0, roughnessFactor + 0.12 * (1.0 - occNear) - uEdge * 0.06 * clamp(vColor.b, 0.0, 1.0));
#endif
#ifdef STANDARD
  roughnessFactor = mix(roughnessFactor, clamp(roughnessFactor * (0.8 + 0.42 * polish), 0.04, 1.0), uPolish);
#endif`,
    )
    .replace(
      '#include <aomap_fragment>',
      `#include <aomap_fragment>
#ifdef USE_COLOR
  reflectedLight.indirectDiffuse *= occFar;
  reflectedLight.indirectSpecular *= occFar * occFar;
  reflectedLight.directDiffuse *= mix(1.0, occFar, 0.6);
  reflectedLight.directSpecular *= mix(1.0, occFar, 0.6);
#endif`,
    )
    .replace('#include <normal_fragment_begin>', SAFE_NORMAL)
    .replace('#include <dithering_fragment>', '#include <dithering_fragment>\n  if (!gl_FrontFacing) gl_FragColor.rgb *= uBackDim;');
};

/** Geometries collected for one rigid part, merged per slot by MaterialBank.make. */
export class Rigid {
  readonly parts: Array<{ geo: THREE.BufferGeometry; slot: Slot }> = [];
  add(geo: THREE.BufferGeometry, slot: Slot = 'gold', m?: THREE.Matrix4): this {
    const g = geo.clone();
    if (m) g.applyMatrix4(m);
    this.parts.push({ geo: g, slot });
    return this;
  }
  addAll(geos: THREE.BufferGeometry[], slot: Slot = 'gold', m?: THREE.Matrix4): this {
    for (const g of geos) this.add(g, slot, m);
    return this;
  }
}

interface Entry {
  mesh: THREE.Mesh;
  owner: string;
  slot: Slot;
  outline: THREE.Mesh;
}

interface OwnerSet {
  pbr: Record<Slot, THREE.MeshPhysicalMaterial>;
  toon: Record<Slot, THREE.MeshToonMaterial>;
}

const noRaycast = () => undefined;

export class MaterialBank {
  private finish: FinishId = 'classic';
  private blueprint = false;
  private readonly entries: Entry[] = [];
  private readonly owners = new Map<string, OwnerSet>();
  private readonly gradient: THREE.DataTexture;
  readonly outlineMat: THREE.MeshBasicMaterial;
  readonly blueprintMat: THREE.MeshBasicMaterial;
  private readonly glowColor = new THREE.Color('#ff9a1a');

  constructor() {
    this.gradient = new THREE.DataTexture(new Uint8Array([70, 165, 255]), 3, 1, THREE.RedFormat);
    this.gradient.minFilter = this.gradient.magFilter = THREE.NearestFilter;
    this.gradient.needsUpdate = true;
    this.outlineMat = new THREE.MeshBasicMaterial({ color: '#1a0d02', side: THREE.BackSide });
    this.outlineMat.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\n  transformed += normalize(normal) * 0.0085;',
      );
    };
    this.blueprintMat = new THREE.MeshBasicMaterial({ color: '#0c1a2c', side: THREE.DoubleSide, transparent: true, opacity: 0.92 });
  }

  private set(owner: string): OwnerSet {
    let s = this.owners.get(owner);
    if (s) return s;
    const pbr = {} as Record<Slot, THREE.MeshPhysicalMaterial>;
    const toon = {} as Record<Slot, THREE.MeshToonMaterial>;
    for (const slot of SLOTS) {
      const m = new THREE.MeshPhysicalMaterial({ metalness: 1, side: THREE.DoubleSide, clearcoatRoughness: 0.15, vertexColors: true });
      m.onBeforeCompile = shadeMetal;
      m.emissive.copy(this.glowColor);
      m.emissiveIntensity = 0;
      pbr[slot] = m;
      const t = new THREE.MeshToonMaterial({ color: TOON[slot], gradientMap: this.gradient, side: THREE.DoubleSide, vertexColors: true });
      t.onBeforeCompile = shadeMetal;
      t.emissive.copy(this.glowColor);
      t.emissiveIntensity = 0;
      toon[slot] = t;
    }
    s = { pbr, toon };
    this.owners.set(owner, s);
    this.paintPbr(s);
    return s;
  }

  private paintPbr(s: OwnerSet) {
    const spec = PBR[this.finish === 'anime' ? 'classic' : this.finish];
    for (const slot of SLOTS) {
      const m = s.pbr[slot];
      const p = spec[slot];
      m.color.set(p.color);
      m.roughness = p.roughness;
      m.metalness = p.metalness ?? 1;
      m.clearcoat = p.clearcoat ?? 0;
    }
  }

  /** Merges a rigid part into one mesh per slot, each with an outline hull (ink lines come from InkPass). */
  make(r: Rigid, owner: string, name = ''): THREE.Group {
    const group = new THREE.Group();
    group.name = name;
    const mats = this.set(owner);
    for (const slot of SLOTS) {
      const geos = r.parts.filter((p) => p.slot === slot).map((p) => normalise(p.geo));
      if (!geos.length) continue;
      const geo = geos.length === 1 ? geos[0] : mergeGeometries(geos, false);
      if (!geo) continue;
      geo.computeBoundingSphere();
      const mesh = new THREE.Mesh(geo, mats.pbr[slot]);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      group.add(mesh);
      this.register(mesh, owner, slot);
    }
    return group;
  }

  /** Takes over the meshes of a loaded model: material names (gold/trim/pale/dark) pick the slot. */
  adopt(root: THREE.Object3D, owner: string): THREE.Object3D {
    const meshes: THREE.Mesh[] = [];
    root.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh);
    });
    for (const mesh of meshes) {
      const name = (Array.isArray(mesh.material) ? mesh.material[0] : mesh.material).name;
      const slot = (SLOTS as string[]).includes(name) ? (name as Slot) : 'gold';
      neutralOcclusion(mesh.geometry);
      sanitizeNormals(mesh.geometry);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      this.register(mesh, owner, slot);
    }
    return root;
  }

  /** Forgets the meshes under `root` (a model being replaced) and frees their GPU buffers. */
  release(root: THREE.Object3D) {
    const gone = new Set<THREE.Object3D>();
    root.traverse((o) => gone.add(o));
    for (let i = this.entries.length - 1; i >= 0; i--) {
      const e = this.entries[i];
      if (!gone.has(e.mesh)) continue;
      e.mesh.geometry.dispose();
      this.entries.splice(i, 1);
    }
  }

  private register(mesh: THREE.Mesh, owner: string, slot: Slot) {
    this.set(owner);
    const outline = new THREE.Mesh(mesh.geometry, this.outlineMat);
    outline.raycast = noRaycast;
    outline.visible = false;
    mesh.add(outline);
    const e: Entry = { mesh, owner, slot, outline };
    this.entries.push(e);
    this.applyTo(e);
  }

  setFinish(f: FinishId) {
    this.finish = f;
    for (const s of this.owners.values()) this.paintPbr(s);
    for (const e of this.entries) this.applyTo(e);
  }

  setBlueprint(on: boolean) {
    this.blueprint = on;
    for (const e of this.entries) this.applyTo(e);
  }

  private applyTo(e: Entry) {
    const s = this.set(e.owner);
    const anime = this.finish === 'anime';
    e.mesh.material = this.blueprint ? this.blueprintMat : anime ? s.toon[e.slot] : s.pbr[e.slot];
    e.mesh.castShadow = !this.blueprint;
    e.outline.visible = anime && !this.blueprint;
  }

  /** Every registered mesh with its owner piece and material slot (for the ?debug=1 panel). */
  debugEntries(): ReadonlyArray<{ mesh: THREE.Mesh; owner: string; slot: Slot }> {
    return this.entries;
  }

  /** Per-frame emissive: cosmo level for everything, a pulse on the selected owner. */
  glow(cosmo: number, selected: string | null, time: number) {
    for (const [owner, s] of this.owners) {
      const sel = owner === selected ? 0.22 + 0.14 * Math.sin(time * 4) : 0;
      const k = cosmo * 0.55 + sel;
      for (const slot of SLOTS) {
        s.pbr[slot].emissiveIntensity = k;
        s.toon[slot].emissiveIntensity = k * 0.7;
      }
    }
  }

  dispose() {
    for (const e of this.entries) e.mesh.geometry.dispose();
    for (const s of this.owners.values()) for (const slot of SLOTS) {
      s.pbr[slot].dispose();
      s.toon[slot].dispose();
    }
    this.gradient.dispose();
    this.outlineMat.dispose();
    this.blueprintMat.dispose();
  }
}

function normalise(g: THREE.BufferGeometry): THREE.BufferGeometry {
  const n = g.index ? g.toNonIndexed() : g;
  for (const name of Object.keys(n.attributes)) {
    if (name !== 'position' && name !== 'normal' && name !== 'uv') n.deleteAttribute(name);
  }
  if (!n.getAttribute('normal')) n.computeVertexNormals();
  if (!n.getAttribute('uv')) {
    n.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(n.getAttribute('position').count * 2), 2));
  }
  return neutralOcclusion(n);
}

/**
 * Compressed normals can decode to zero at pinched tips; the vertex shader would normalise them
 * into NaN, which bloom spreads into coloured sparkles. Point those few along +y instead.
 */
export function sanitizeNormals(g: THREE.BufferGeometry): THREE.BufferGeometry {
  const n = g.getAttribute('normal') as THREE.BufferAttribute | undefined;
  if (!n) return g;
  let fixed = 0;
  for (let i = 0; i < n.count; i++) {
    const x = n.getX(i);
    const y = n.getY(i);
    const z = n.getZ(i);
    const l = x * x + y * y + z * z;
    if (!(l > 1e-8)) {
      n.setXYZ(i, 0, 1, 0);
      fixed++;
    }
  }
  if (fixed) n.needsUpdate = true;
  return g;
}

/** Geometry without baked occlusion gets (1, 1, 0): unoccluded, no edge highlight. */
export function neutralOcclusion(g: THREE.BufferGeometry): THREE.BufferGeometry {
  if (g.getAttribute('color')) return g;
  const count = g.getAttribute('position').count;
  const c = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    c[i * 3] = 1;
    c[i * 3 + 1] = 1;
  }
  g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
  return g;
}
