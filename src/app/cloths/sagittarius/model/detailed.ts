// Detailed Sagittarius pieces sculpted in Blender (tools/blender/build_sagittarius.py) and
// shipped as a Draco GLB. Each piece is a top-level node named after it; right-side pieces are
// the left ones mirrored. The procedural builders in pieces.ts remain as the fallback.
import * as THREE from 'three';
import { loadScene } from '../../../three/gltf';
import { DEG } from '../../../three/kit/geometry';
import type { BuiltPiece, Channels, PieceModel } from '../../../three/model';
import { BOW } from './pieces';

export const DETAILED_URL = 'models/sagittarius.glb';
export const FEATHERS = 8;

let scene: THREE.Object3D | null = null;

/** Loads the GLB once; resolves false (and keeps the procedural model) when it cannot load. */
export async function loadDetailed(url = DETAILED_URL): Promise<boolean> {
  if (scene) return true;
  try {
    scene = await loadScene(url);
    return true;
  } catch (e) {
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
export function wingPose(arm: THREE.Object3D | undefined, feathers: THREE.Object3D[], w: number) {
  const a = lerp(-62, 26, w) * DEG;
  if (arm) arm.rotation.set(0, 0, a);
  const ca = Math.cos(a);
  const sa = Math.sin(a);
  feathers.forEach((f, i) => {
    const t = i / (feathers.length - 1);
    const px = 0.05 + 0.46 * t;
    f.position.set(px * ca + 0.02 * sa, px * sa - 0.02 * ca, -0.009 * i);
    const phi = lerp(-95 + i * 2.2, -112 + t * 122, w);
    f.rotation.set(0, (i - 3.5) * 1.6 * DEG, (phi - 90) * DEG);
  });
}

function wing(node: THREE.Object3D, side: 1 | -1): BuiltPiece {
  const arm = node.getObjectByName('asa_braco');
  const feathers: THREE.Object3D[] = [];
  for (let i = 0; i < FEATHERS; i++) {
    const f = node.getObjectByName(`asa_pena${i}`);
    if (f) feathers.push(f);
  }
  const apply = (ch: Channels) => wingPose(arm, feathers, ch.wings);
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

/** Builder that clones a node of the detailed model, or falls back to the procedural one. */
export function glbPiece(name: string, side: 1 | -1, fallback: PieceModel['build']): PieceModel['build'] {
  return (bank, owner) => {
    const src = scene?.getObjectByName(name);
    if (!src) return fallback(bank, owner);
    const node = src.clone(true);
    node.position.set(0, 0, 0);
    node.quaternion.identity();
    node.scale.set(1, 1, 1);
    bank.adopt(node, owner);
    if (name === 'asa') return wing(node, side);
    if (name === 'arco') return bow(node);
    return { root: sided(node, side) };
  };
}
