// Pieces cloned from a cloth's GLB (tools/blender/build_<cloth>.py): each piece is a top-level node named
// after it, the right-side pieces are the left ones mirrored, and named children can be articulated.
import * as THREE from 'three';
import { loadScene } from './gltf';
import type { BuiltPiece, Channels, JointPose, PieceModel } from './model';

/** Lite model on phones and modest hardware, full on desktops (?lod=full|lite forces it). */
export function wantsLite(): boolean {
  const forced = new URLSearchParams(location.search).get('lod');
  if (forced === 'full') return false;
  if (forced === 'lite') return true;
  const nav = navigator as Navigator & { deviceMemory?: number };
  const coarse = matchMedia('(pointer: coarse)').matches;
  const weak = (nav.hardwareConcurrency ?? 8) <= 4 || (nav.deviceMemory ?? 8) <= 4;
  return coarse || weak;
}

/** A right-side piece: the left node mirrored under a group, so the viewer can pose it with unit scale. */
export function sided(node: THREE.Object3D, side: 1 | -1): THREE.Object3D {
  if (side === 1) return node;
  const root = new THREE.Group();
  node.scale.x = -1;
  root.add(node);
  return root;
}

/** The channels that move articulated children, and where each one takes them when full (by node name). */
export type JointChannel = 'totem';
export type JointSets = Partial<Record<JointChannel, Record<string, JointPose>>>;

/**
 * Where one articulated child goes for the given channels: each channel's pose, scaled by its value,
 * on top of the rest place (only one is full in any form; between forms they cross-fade).
 */
export function jointDelta(sets: JointSets, name: string, ch: Channels): JointPose {
  const p = new THREE.Vector3();
  const q = new THREE.Quaternion();
  for (const [channel, joints] of Object.entries(sets) as [JointChannel, Record<string, JointPose>][]) {
    const to = joints[name];
    if (!to) continue;
    p.addScaledVector(to.p, ch[channel]);
    q.multiply(new THREE.Quaternion().slerp(to.q, ch[channel]));
  }
  return { p, q };
}

/** Drives the articulated children of a piece (by node name) with their channels, or straight to a place. */
export function jointed(node: THREE.Object3D, sets: JointSets): Pick<BuiltPiece, 'apply' | 'joints'> {
  const names = new Set(Object.values(sets).flatMap((joints) => Object.keys(joints ?? {})));
  const moving = [...names].flatMap((name) => {
    const part = node.getObjectByName(name);
    return part ? [{ name, part, p: part.position.clone(), q: part.quaternion.clone() }] : [];
  });
  const put = (part: THREE.Object3D, p: THREE.Vector3, q: THREE.Quaternion, to: JointPose) => {
    part.position.copy(to.p).applyQuaternion(q).add(p);
    part.quaternion.copy(q).multiply(to.q);
  };
  return {
    apply: (ch) => {
      for (const { name, part, p, q } of moving) put(part, p, q, jointDelta(sets, name, ch));
    },
    joints: (to) => {
      for (const { name, part, p, q } of moving) if (to[name]) put(part, p, q, to[name]);
    },
  };
}

/** One cloth's GLB, loaded once (the lite copy on modest hardware), its pieces cloned on demand. */
export class GlbLibrary {
  private scene: THREE.Object3D | null = null;
  private url: string | null = null;

  /** `urlFor` gives the full or the lite copy; `name` only labels the warning when neither loads. */
  constructor(private readonly name: string, readonly urlFor: (lite: boolean) => string) {}

  /** Resolves false, and the model falls back on its procedural pieces, when neither copy loads. */
  async load(url = this.urlFor(wantsLite())): Promise<boolean> {
    if (this.scene && this.url === url) return true;
    try {
      this.scene = await loadScene(url);
      this.url = url;
      return true;
    } catch (e) {
      const full = this.urlFor(false);
      if (url !== full) return this.load(full);
      console.warn(`[${this.name}] detailed model unavailable, using the procedural one`, e);
      return false;
    }
  }

  /** A copy of a top-level node with its own transform cleared, or null when the GLB lacks it. */
  clone(name: string): THREE.Object3D | null {
    const src = this.scene?.getObjectByName(name);
    if (!src) return null;
    const node = src.clone(true);
    node.position.set(0, 0, 0);
    node.quaternion.identity();
    node.scale.set(1, 1, 1);
    return node;
  }

  /** Builder that clones a piece's node (mirrored for the right side), or falls back to `fallback`. */
  piece(name: string, side: 1 | -1, fallback: PieceModel['build'], joints?: JointSets): PieceModel['build'] {
    return (bank, owner) => {
      const node = this.clone(name);
      if (!node) return fallback(bank, owner);
      bank.adopt(node, owner);
      return { root: sided(node, side), ...(joints ? jointed(node, joints) : {}) };
    };
  }
}
