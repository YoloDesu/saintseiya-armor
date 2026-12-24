// Detailed Sagittarius pieces sculpted in Blender (tools/blender/build_sagittarius.py) and
// shipped as Draco GLBs. Each piece is a top-level node named after it; right-side pieces are
// the left ones mirrored. The procedural builders in pieces.ts remain as the fallback.
import * as THREE from 'three';
import { loadScene } from '../../../three/gltf';
import { DEG } from '../../../three/kit/geometry';
import type { BoxParts, BuiltPiece, Channels, JointPose, PieceModel } from '../../../three/model';
export type { JointPose } from '../../../three/model';
import { BOW } from './pieces';
import wingLayout from './wing.json';

/** The classic cloth's GLB (build_sagittarius.py) and its lite copy. */
export const modelUrl = (lite: boolean) => `models/sagittarius-classic${lite ? '-lite' : ''}.glb`;
export const FEATHERS = wingLayout.primaries.length;
export const SECONDARIES = wingLayout.secondaries.length;

/** The loaded GLB the pieces are cloned from. */
let scene: THREE.Object3D | null = null;
let sceneUrl: string | null = null;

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

export function pickModelUrl(): string {
  return modelUrl(wantsLite());
}

/**
 * Loads the GLB; resolves false, and the model falls back on the procedural pieces, when neither
 * the chosen nor the full copy loads.
 */
export async function loadDetailed(url = pickModelUrl()): Promise<boolean> {
  if (scene && sceneUrl === url) return true;
  try {
    scene = await loadScene(url);
    sceneUrl = url;
    return true;
  } catch (e) {
    const full = url.replace('-lite.glb', '.glb');
    if (url !== full) return loadDetailed(full);
    console.warn('[sagittarius] detailed model unavailable, using the procedural one', e);
    return false;
  }
}

function sided(node: THREE.Object3D, side: 1 | -1): THREE.Object3D {
  if (side === 1) return node;
  const root = new THREE.Group();
  node.scale.x = -1;
  root.add(node);
  return root;
}

const lerp = THREE.MathUtils.lerp;
/** Every channel at rest: how the pieces come out of the GLB. */
export const REST: Channels = { wings: 0, draw: 0, totem: 0 };

/** The worn value of the wings channel (see the model's channels). */
export const WORN_WINGS = 0.35;
/** Piecewise-linear through the three forms: box (0), worn (WORN_WINGS) and object (1). */
const key3 = (w: number, box: number, worn: number, object: number) =>
  w <= WORN_WINGS ? lerp(box, worn, w / WORN_WINGS) : lerp(worn, object, (w - WORN_WINGS) / (1 - WORN_WINGS));

/**
 * Fans the feathers along the wing's arm: 0 folded down the back (in the box), WORN_WINGS worn,
 * 1 on the totem. wing.json holds each feather's hinge under the arm, size and angle in either form,
 * and wings.py builds the feathers from the same file. The shingling is modelled into the blades.
 */
export function wingPose(
  arm: THREE.Object3D | undefined, feathers: THREE.Object3D[], secondaries: THREE.Object3D[], w: number,
) {
  const a = key3(w, wingLayout.arm.box, wingLayout.arm.worn, wingLayout.arm.object) * DEG;
  if (arm) arm.rotation.set(0, 0, a);
  const ca = Math.cos(a);
  const sa = Math.sin(a);
  const row = (blades: THREE.Object3D[], layout: typeof wingLayout.primaries) => blades.forEach((f, i) => {
    const { at: [x, y, z], worn, object } = layout[i];
    f.position.set(x * ca - y * sa, x * sa + y * ca, z);
    f.rotation.set(0, 0, (key3(w, -97 + i * 1.6, worn, object) - 90) * DEG);
  });
  row(feathers, wingLayout.primaries);
  row(secondaries, wingLayout.secondaries);
}

function wing(node: THREE.Object3D, side: 1 | -1): BuiltPiece {
  const arm = node.getObjectByName('asa_braco');
  const pick = (prefix: string, n: number) => {
    const out: THREE.Object3D[] = [];
    for (let i = 0; i < n; i++) {
      const f = node.getObjectByName(`${prefix}${i}`);
      if (f) out.push(f);
    }
    return out;
  };
  const feathers = pick('asa_pena', FEATHERS);
  const secondaries = pick('asa_sec', SECONDARIES);
  const apply = (ch: Channels) => wingPose(arm, feathers, secondaries, ch.wings);
  apply(REST);
  return { root: sided(node, side), apply };
}

function bow(node: THREE.Object3D): BuiltPiece {
  const root = new THREE.Group();
  root.add(node);
  const geometry = new THREE.CylinderGeometry(0.0015, 0.0015, 1, 8);
  const material = new THREE.MeshStandardMaterial({ color: '#a78a53', roughness: 0.58, metalness: 0.25 });
  const segments = [new THREE.Mesh(geometry, material), new THREE.Mesh(geometry, material)];
  for (const segment of segments) {
    segment.raycast = () => undefined;
    root.add(segment);
  }
  const apply = ({ draw }: Channels) => {
    const pull = BOW.draw * draw;
    [BOW.tip, -BOW.tip].forEach((tip, i) => {
      const rise = tip - BOW.nock;
      segments[i].position.set(0, BOW.nock + rise * 0.5, BOW.rest - pull * 0.5);
      segments[i].rotation.x = Math.atan2(Math.sign(tip) * pull, Math.abs(rise));
      segments[i].scale.y = Math.hypot(rise, pull);
    });
  };
  apply(REST);
  return { root, apply };
}

function cloneNode(name: string): THREE.Object3D | null {
  const src = scene?.getObjectByName(name);
  if (!src) return null;
  const node = src.clone(true);
  node.position.set(0, 0, 0);
  node.quaternion.identity();
  node.scale.set(1, 1, 1);
  return node;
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
function jointed(node: THREE.Object3D, sets: JointSets): Pick<BuiltPiece, 'apply' | 'joints'> {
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

/** Builder that clones a node of the detailed model, or falls back to the procedural one. */
export function glbPiece(
  name: string, side: 1 | -1, fallback: PieceModel['build'], joints?: JointSets,
): PieceModel['build'] {
  return (bank, owner) => {
    const node = cloneNode(name);
    if (!node) return fallback(bank, owner);
    bank.adopt(node, owner);
    if (name === 'asa') return wing(node, side);
    if (name === 'dorsal') {
      // The sockets seat the worn wings. On the centaur the wings ride higher and would leave them bare.
      const sockets = node.getObjectByName('dorsal_encaixes');
      return { root: sided(node, side), apply: ({ totem }) => { if (sockets) sockets.visible = totem < 0.5; } };
    }
    if (joints) return { root: sided(node, side), ...jointed(node, joints) };
    if (name === 'arco') return bow(node);
    return { root: sided(node, side) };
  };
}

/** The sculpted Pandora box: body plus lid and door, each with its origin on its hinge. */
export function glbBoxParts(): BoxParts | null {
  const body = cloneNode('caixa_corpo');
  const lid = cloneNode('caixa_tampa');
  const front = cloneNode('caixa_frente');
  return body && lid && front ? { body, lid, front } : null;
}
