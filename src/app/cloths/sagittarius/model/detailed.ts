// Detailed Sagittarius pieces sculpted in Blender (tools/blender/build_sagittarius.py) and
// shipped as Draco GLBs. Each piece is a top-level node named after it; right-side pieces are
// the left ones mirrored. The procedural builders in pieces.ts remain as the fallback.
import * as THREE from 'three';
import { loadScene } from '../../../three/gltf';
import { DEG } from '../../../three/kit/geometry';
import type { BoxParts, BuiltPiece, Channels, PieceModel } from '../../../three/model';
import { BOW } from './pieces';

export const DETAILED_URL = 'models/sagittarius.glb';
export const DETAILED_LITE_URL = 'models/sagittarius-lite.glb';
export const FEATHERS = 10;
export const SECONDARIES = 7;

let scene: THREE.Object3D | null = null;

/** Full model on desktops; the decimated one on phones and modest hardware (?lod=full|lite forces it). */
export function pickModelUrl(): string {
  const forced = new URLSearchParams(location.search).get('lod');
  if (forced === 'full') return DETAILED_URL;
  if (forced === 'lite') return DETAILED_LITE_URL;
  const nav = navigator as Navigator & { deviceMemory?: number };
  const coarse = matchMedia('(pointer: coarse)').matches;
  const weak = (nav.hardwareConcurrency ?? 8) <= 4 || (nav.deviceMemory ?? 8) <= 4;
  return coarse || weak ? DETAILED_LITE_URL : DETAILED_URL;
}

/** Loads the GLB once; resolves false (and keeps the procedural model) when it cannot load. */
export async function loadDetailed(url = pickModelUrl()): Promise<boolean> {
  if (scene) return true;
  try {
    scene = await loadScene(url);
    return true;
  } catch (e) {
    if (url !== DETAILED_URL) return loadDetailed(DETAILED_URL);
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

/** The worn value of the wings channel (see the model's channels). */
export const WORN_WINGS = 0.35;
/** Piecewise-linear through the three forms: box (0), worn (WORN_WINGS) and object (1). */
const key3 = (w: number, box: number, worn: number, object: number) =>
  w <= WORN_WINGS ? lerp(box, worn, w / WORN_WINGS) : lerp(worn, object, (w - WORN_WINGS) / (1 - WORN_WINGS));

/**
 * Fans the feathers along the wing's arm: 0 folded down the back (in the box), WORN_WINGS as on
 * the figure (the arm rising behind the shoulder, the long blades hanging along the body with
 * their tips flaring out near the ankles), 1 spread wide.
 */
export function wingPose(arm: THREE.Object3D | undefined, feathers: THREE.Object3D[], secondaries: THREE.Object3D[], w: number) {
  const a = key3(w, -52, 60, 36) * DEG;
  if (arm) arm.rotation.set(0, 0, a);
  const ca = Math.cos(a);
  const sa = Math.sin(a);
  const along = (px: number, py: number, out: THREE.Vector3) => out.set(px * ca - py * sa, px * sa + py * ca, out.z);
  feathers.forEach((f, i) => {
    const t = i / Math.max(1, feathers.length - 1);
    along(0.05 + 0.48 * t, -0.02, f.position);
    f.position.z = -0.010 * i;
    const phi = key3(w, -98 + i * 2.2, -101 + t * 32, -109 + t * 99);
    f.rotation.set(0, (i - 4.5) * 1.4 * DEG, (phi - 90) * DEG);
  });
  secondaries.forEach((f, i) => {
    const t = i / Math.max(1, secondaries.length - 1);
    along(0.04 + 0.36 * t, -0.03, f.position);
    f.position.z = 0.012 + 0.004 * i;
    const phi = key3(w, -101 + i * 3, -104 + t * 22, -112 + t * 85);
    f.rotation.set(0, (i - 3) * 1.2 * DEG, (phi - 90) * DEG);
  });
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
  apply({ wings: 0, draw: 0 });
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
    const length = Math.hypot(BOW.tip, pull);
    segments[0].position.set(0, BOW.tip * 0.5, BOW.rest - pull * 0.5);
    segments[1].position.set(0, -BOW.tip * 0.5, BOW.rest - pull * 0.5);
    const angle = Math.atan2(pull, BOW.tip);
    segments[0].rotation.x = angle;
    segments[1].rotation.x = -angle;
    for (const segment of segments) segment.scale.y = length;
  };
  apply({ draw: 0, wings: 0 });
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

/** Builder that clones a node of the detailed model, or falls back to the procedural one. */
export function glbPiece(name: string, side: 1 | -1, fallback: PieceModel['build'], ankle = 0): PieceModel['build'] {
  return (bank, owner) => {
    const node = cloneNode(name);
    if (!node) return fallback(bank, owner);
    bank.adopt(node, owner);
    if (name === 'asa') return wing(node, side);
    if (name === 'dorsal') {
      // The wing sockets belong to the worn back plate; on the centaur the plate is the saddle.
      const sockets = node.getObjectByName('dorsal_encaixes');
      return { root: sided(node, side), apply: ({ draw }) => { if (sockets) sockets.visible = draw < 0.5; } };
    }
    if (name === 'ombreira') {
      const lames = node.getObjectByName('ombreira_lames');
      const root = sided(node, side);
      return {
        root,
        apply: ({ draw }) => {
          if (lames) lames.rotation.x = (side === 1 ? -117 : 103) * DEG * draw;
        },
      };
    }
    if (name === 'arco') return bow(node);
    if (name === 'perneira') {
      const foot = node.getObjectByName('perneira_sapata');
      const root = sided(node, side);
      return { root, apply: ({ draw }) => { if (foot) foot.rotation.x = ankle * draw; } };
    }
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
