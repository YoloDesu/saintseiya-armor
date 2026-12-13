// Finishes and material slots. Every piece owns its own material set (so one can glow when
// selected); meshes are merged per slot to keep draw calls low. Shells are open and
// double-sided: back faces are darkened so the empty cloth reads as hollow metal.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { FinishId } from '../core/state/viewer-state';

export type Slot = 'gold' | 'trim' | 'pale' | 'dark' | 'gem';
const SLOTS: Slot[] = ['gold', 'trim', 'pale', 'dark', 'gem'];

interface PbrSpec {
  color: string;
  roughness: number;
  clearcoat?: number;
  metalness?: number;
}

const PBR: Record<Exclude<FinishId, 'anime'>, Record<Slot, PbrSpec>> = {
  classic: {
    gold: { color: '#d9a13a', roughness: 0.3, clearcoat: 0.3 },
    trim: { color: '#f4cb5e', roughness: 0.24, clearcoat: 0.38 },
    pale: { color: '#ecd6a0', roughness: 0.26, clearcoat: 0.3 },
    dark: { color: '#4a3514', roughness: 0.55, metalness: 0.8 },
    gem: { color: '#2f73ea', roughness: 0.06, clearcoat: 1, metalness: 0.15 },
  },
  polished: {
    gold: { color: '#f0b844', roughness: 0.1, clearcoat: 0.8 },
    trim: { color: '#ffe28a', roughness: 0.06, clearcoat: 0.9 },
    pale: { color: '#f8e8bd', roughness: 0.08, clearcoat: 0.8 },
    dark: { color: '#5a4218', roughness: 0.4, metalness: 0.8 },
    gem: { color: '#3b82ff', roughness: 0.03, clearcoat: 1, metalness: 0.2 },
  },
  antique: {
    gold: { color: '#9a6c28', roughness: 0.52 },
    trim: { color: '#c3913d', roughness: 0.4 },
    pale: { color: '#bb9c64', roughness: 0.5 },
    dark: { color: '#33230c', roughness: 0.7, metalness: 0.7 },
    gem: { color: '#1f4fa8', roughness: 0.18, clearcoat: 0.6, metalness: 0.15 },
  },
};

const TOON: Record<Slot, string> = { gold: '#f7c312', trim: '#ffdf4d', pale: '#f6dfa0', dark: '#6b3f06', gem: '#3d86ff' };

const darkenBackFaces = (shader: { fragmentShader: string }) => {
  shader.fragmentShader = shader.fragmentShader.replace(
    '#include <dithering_fragment>',
    '#include <dithering_fragment>\n  if (!gl_FrontFacing) gl_FragColor.rgb *= 0.3;',
  );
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
  /** Created on first use (anime ink or blueprint): costly on dense meshes. */
  edges: THREE.LineSegments | null;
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
  readonly edgeMat: THREE.LineBasicMaterial;
  readonly blueprintMat: THREE.MeshBasicMaterial;
  private readonly glowColor = new THREE.Color('#ff9a1a');
  private readonly edgeCache = new Map<THREE.BufferGeometry, THREE.EdgesGeometry>();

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
    this.edgeMat = new THREE.LineBasicMaterial({ color: '#2a1602', transparent: true, opacity: 0.95 });
    this.blueprintMat = new THREE.MeshBasicMaterial({ color: '#0c1a2c', side: THREE.DoubleSide, transparent: true, opacity: 0.92 });
  }

  private set(owner: string): OwnerSet {
    let s = this.owners.get(owner);
    if (s) return s;
    const pbr = {} as Record<Slot, THREE.MeshPhysicalMaterial>;
    const toon = {} as Record<Slot, THREE.MeshToonMaterial>;
    for (const slot of SLOTS) {
      const m = new THREE.MeshPhysicalMaterial({ metalness: 1, side: THREE.DoubleSide, clearcoatRoughness: 0.15 });
      m.onBeforeCompile = darkenBackFaces;
      m.emissive.copy(this.glowColor);
      m.emissiveIntensity = 0;
      pbr[slot] = m;
      const t = new THREE.MeshToonMaterial({ color: TOON[slot], gradientMap: this.gradient, side: THREE.DoubleSide });
      t.onBeforeCompile = darkenBackFaces;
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

  /** Merges a rigid part into one mesh per slot, each with an outline hull and edge lines. */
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
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      this.register(mesh, owner, slot);
    }
    return root;
  }

  private register(mesh: THREE.Mesh, owner: string, slot: Slot) {
    this.set(owner);
    const outline = new THREE.Mesh(mesh.geometry, this.outlineMat);
    outline.raycast = noRaycast;
    outline.visible = false;
    mesh.add(outline);
    const e: Entry = { mesh, owner, slot, outline, edges: null };
    this.entries.push(e);
    this.applyTo(e);
  }

  private edgesFor(e: Entry): THREE.LineSegments {
    if (!e.edges) {
      let g = this.edgeCache.get(e.mesh.geometry);
      if (!g) {
        g = new THREE.EdgesGeometry(e.mesh.geometry, 34);
        this.edgeCache.set(e.mesh.geometry, g);
      }
      e.edges = new THREE.LineSegments(g, this.edgeMat);
      e.edges.raycast = noRaycast;
      e.mesh.add(e.edges);
    }
    return e.edges;
  }

  setFinish(f: FinishId) {
    this.finish = f;
    for (const s of this.owners.values()) this.paintPbr(s);
    for (const e of this.entries) this.applyTo(e);
  }

  setBlueprint(on: boolean) {
    this.blueprint = on;
    this.edgeMat.color.set(on ? '#69d8f2' : '#2a1602');
    this.edgeMat.opacity = on ? 0.9 : 0.95;
    for (const e of this.entries) this.applyTo(e);
  }

  private applyTo(e: Entry) {
    const s = this.set(e.owner);
    const anime = this.finish === 'anime';
    e.mesh.material = this.blueprint ? this.blueprintMat : anime ? s.toon[e.slot] : s.pbr[e.slot];
    e.mesh.castShadow = !this.blueprint;
    e.outline.visible = anime && !this.blueprint;
    const wantEdges = this.blueprint || anime;
    if (wantEdges) this.edgesFor(e).visible = true;
    else if (e.edges) e.edges.visible = false;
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
    for (const g of this.edgeCache.values()) g.dispose();
    for (const s of this.owners.values()) for (const slot of SLOTS) {
      s.pbr[slot].dispose();
      s.toon[slot].dispose();
    }
    this.gradient.dispose();
    this.outlineMat.dispose();
    this.edgeMat.dispose();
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
  return n;
}
