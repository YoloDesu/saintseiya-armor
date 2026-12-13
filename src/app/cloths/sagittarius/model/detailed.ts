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

/** Fans the feathers along the wing's arm: 0 folded down the back, 1 spread wide. */
export function wingPose(arm: THREE.Object3D | undefined, feathers: THREE.Object3D[], secondaries: THREE.Object3D[], w: number) {
  const a = lerp(-62, 26, w) * DEG;
  if (arm) arm.rotation.set(0, 0, a);
  const ca = Math.cos(a);
  const sa = Math.sin(a);
  const along = (px: number, py: number, out: THREE.Vector3) => out.set(px * ca - py * sa, px * sa + py * ca, out.z);
  feathers.forEach((f, i) => {
    const t = i / Math.max(1, feathers.length - 1);
    along(0.05 + 0.48 * t, -0.02, f.position);
    f.position.z = -0.009 * i;
    const phi = lerp(-95 + i * 1.9, -112 + t * 124, w);
    f.rotation.set(0, (i - 4.5) * 1.4 * DEG, (phi - 90) * DEG);
  });
  secondaries.forEach((f, i) => {
    const t = i / Math.max(1, secondaries.length - 1);
    along(0.04 + 0.36 * t, -0.03, f.position);
    f.position.z = 0.012 + 0.004 * i;
    const phi = lerp(-98 + i * 2.2, -118 + t * 92, w);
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
  const sg = new THREE.BufferGeometry();
  sg.setAttribute('position', new THREE.Float32BufferAttribute([0, BOW.tip, BOW.rest, 0, 0, BOW.rest, 0, -BOW.tip, BOW.rest], 3));
  const string = new THREE.Line(sg, new THREE.LineBasicMaterial({ color: '#fff3c9' }));
  string.raycast = () => undefined;
  root.add(string);
  const pos = sg.getAttribute('position') as THREE.BufferAttribute;
  return {
    root,
    apply: (ch) => {
      pos.setZ(1, BOW.rest - BOW.draw * ch.draw);
      pos.needsUpdate = true;
    },
  };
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
export function glbPiece(name: string, side: 1 | -1, fallback: PieceModel['build']): PieceModel['build'] {
  return (bank, owner) => {
    const node = cloneNode(name);
    if (!node) return fallback(bank, owner);
    bank.adopt(node, owner);
    if (name === 'asa') return wing(node, side);
    if (name === 'ombreira') {
      const lames = node.getObjectByName('ombreira_lames');
      const root = sided(node, side);
      return {
        root,
        apply: ({ draw }) => {
          if (lames) lames.rotation.x = (side === 1 ? -108 : 102) * DEG * draw;
        },
      };
    }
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
