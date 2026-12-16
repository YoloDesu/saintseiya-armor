// Detailed Sagittarius pieces sculpted in Blender (tools/blender/build_sagittarius.py) and
// shipped as Draco GLBs. Each piece is a top-level node named after it; right-side pieces are
// the left ones mirrored. The procedural builders in pieces.ts remain as the fallback.
import * as THREE from 'three';
import { loadScene } from '../../../three/gltf';
import { DEG } from '../../../three/kit/geometry';
import type { VersionId } from '../../../core/state/viewer-state';
import type { BoxParts, BuiltPiece, Channels, PieceModel } from '../../../three/model';
import { BOW } from './pieces';

/** One GLB per version of the cloth (build_sagittarius.py --variant), each with a lite copy. */
export const modelUrl = (version: VersionId, lite: boolean) => `models/sagittarius-${version}${lite ? '-lite' : ''}.glb`;
export const FEATHERS = 10;
export const SECONDARIES = 7;

/** The loaded GLB the pieces are cloned from: one version at a time. */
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

export function pickModelUrl(version: VersionId = 'ex'): string {
  return modelUrl(version, wantsLite());
}

/**
 * Loads a version's GLB (dropping the previous version's scene); resolves false, and the model
 * falls back on the procedural pieces, when neither the chosen nor the full copy loads.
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

/** The worn value of the wings channel (see the model's channels). */
export const WORN_WINGS = 0.35;
/** Piecewise-linear through the three forms: box (0), worn (WORN_WINGS) and object (1). */
const key3 = (w: number, box: number, worn: number, object: number) =>
  w <= WORN_WINGS ? lerp(box, worn, w / WORN_WINGS) : lerp(worn, object, (w - WORN_WINGS) / (1 - WORN_WINGS));

const CLASSIC_WORN_FEATHER_PHI = [-87.5, -83.5, -79.5, -75.0, -70.5, -66.0, -65.0, -64.5, -64.5, -65.0];
const CLASSIC_OBJ_FEATHER_PHI = [-58.0, -53.0, -47.5, -42.0, -36.5, -31.0, -27.5, -24.0, -20.5, -17.0];
const CLASSIC_WORN_SEC_PHI = [-88.5, -85.5, -82.0, -77.5, -72.0, -62.5, -53.0];
const CLASSIC_OBJ_SEC_PHI = [-60.0, -55.0, -49.5, -44.0, -38.5, -30.5, -23.0];

/**
 * The worn pose of each version, the middle key of the wings channel. The EX wears its wings as
 * the figure does: the arm rising behind the shoulder and the long blades hanging along the body
 * with their tips flaring out. The classic rises into a compact rounded angel-wing arch slightly
 * above the shoulders with sculpted separated primaries curving diagonally down-and-out to
 * lower-mid calf (asas_costas_3d.png & geral_costas_modelo3d.png).
 */
const WORN_KEY: Record<VersionId, { arm: number; feather: (i: number, t: number) => number; secondary: (i: number, t: number) => number }> = {
  ex: { arm: 60, feather: (_i, t) => -101 + t * 32, secondary: (_i, t) => -104 + t * 22 },
  classic: {
    arm: 0,
    feather: (i) => CLASSIC_WORN_FEATHER_PHI[i] ?? -68,
    secondary: (i) => CLASSIC_WORN_SEC_PHI[i] ?? -74,
  },
};

/** Compact rounded angel-wing arch spine of the classic wing (matches classic_arch in wings.py). */
const classicArchX = (u: number) => 0.055 + 0.235 * u;
const classicArchY = (u: number) => 0.020 + 0.245 * Math.pow(Math.sin(Math.PI * Math.pow(u, 0.84)), 0.80) - 0.025 * u;
const classicArchZ = (x: number, y: number) => -0.12 * x * x - 0.025 * Math.max(0, y) ** 2;

/** Fans the feathers along the wing's arm: 0 folded down the back (in the box), WORN_WINGS worn, 1 spread wide. */
export function wingPose(
  arm: THREE.Object3D | undefined, feathers: THREE.Object3D[], secondaries: THREE.Object3D[], w: number, version: VersionId = 'ex',
) {
  const worn = WORN_KEY[version];
  if (version === 'classic') {
    const a = key3(w, -82, worn.arm, -8) * DEG;
    if (arm) arm.rotation.set(0, 0, a);
    const ca = Math.cos(a);
    const sa = Math.sin(a);
    const along = (px: number, py: number, out: THREE.Vector3) => out.set(px * ca - py * sa, px * sa + py * ca, out.z);
    feathers.forEach((f, i) => {
      const t = i / Math.max(1, feathers.length - 1);
      const u = 0.06 + 0.90 * t;
      const px = classicArchX(u);
      const py = classicArchY(u) - 0.008;
      along(px, py, f.position);
      f.position.z = classicArchZ(px, py) - 0.004 - 0.0020 * i;
      const phi = key3(w, -96 + i * 1.4, worn.feather(i, t), CLASSIC_OBJ_FEATHER_PHI[i] ?? -35);
      f.rotation.set(0, (i - 4.5) * 1.2 * DEG, (phi - 90) * DEG);
    });
    secondaries.forEach((f, i) => {
      const t = i / Math.max(1, secondaries.length - 1);
      const u = 0.12 + 0.82 * t;
      const px = classicArchX(u);
      const py = classicArchY(u) - 0.006;
      along(px, py, f.position);
      f.position.z = classicArchZ(px, py) - 0.018 - 0.0020 * i;
      const phi = key3(w, -95 + i * 1.6, worn.secondary(i, t), CLASSIC_OBJ_SEC_PHI[i] ?? -42);
      f.rotation.set(0, (i - 3) * 1.2 * DEG, (phi - 90) * DEG);
    });
    return;
  }
  const a = key3(w, -52, worn.arm, 36) * DEG;
  if (arm) arm.rotation.set(0, 0, a);
  const ca = Math.cos(a);
  const sa = Math.sin(a);
  const along = (px: number, py: number, out: THREE.Vector3) => out.set(px * ca - py * sa, px * sa + py * ca, out.z);
  feathers.forEach((f, i) => {
    const t = i / Math.max(1, feathers.length - 1);
    along(0.05 + 0.48 * t, -0.02, f.position);
    f.position.z = -0.010 * i;
    const phi = key3(w, -98 + i * 2.2, worn.feather(i, t), -109 + t * 99);
    f.rotation.set(0, (i - 4.5) * 1.4 * DEG, (phi - 90) * DEG);
  });
  secondaries.forEach((f, i) => {
    const t = i / Math.max(1, secondaries.length - 1);
    along(0.04 + 0.36 * t, -0.03, f.position);
    f.position.z = 0.012 + 0.004 * i;
    const phi = key3(w, -101 + i * 3, worn.secondary(i, t), -112 + t * 85);
    f.rotation.set(0, (i - 3) * 1.2 * DEG, (phi - 90) * DEG);
  });
}

function wing(node: THREE.Object3D, side: 1 | -1, version: VersionId): BuiltPiece {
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
  const apply = (ch: Channels) => wingPose(arm, feathers, secondaries, ch.wings, version);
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

export interface LamesPose {
  p: THREE.Vector3;
  q: THREE.Quaternion;
}

/** Builder that clones a node of the detailed model, or falls back to the procedural one. */
export function glbPiece(
  name: string, side: 1 | -1, fallback: PieceModel['build'], ankle = 0, version: VersionId = 'ex', lamesPose?: LamesPose,
): PieceModel['build'] {
  return (bank, owner) => {
    const node = cloneNode(name);
    if (!node) return fallback(bank, owner);
    bank.adopt(node, owner);
    if (name === 'asa') return wing(node, side, version);
    if (name === 'dorsal') {
      // The wing sockets belong to the worn back plate; on the centaur the plate is the saddle.
      const sockets = node.getObjectByName('dorsal_encaixes');
      return { root: sided(node, side), apply: ({ draw }) => { if (sockets) sockets.visible = draw < 0.5; } };
    }
    if (name === 'ombreira') {
      const lames = node.getObjectByName('ombreira_lames');
      const root = sided(node, side);
      const idQ = new THREE.Quaternion();
      return {
        root,
        apply: ({ draw }) => {
          if (!lames) return;
          if (version === 'classic' && lamesPose) {
            lames.position.copy(lamesPose.p).multiplyScalar(draw);
            lames.quaternion.copy(idQ).slerp(lamesPose.q, draw);
          } else {
            lames.rotation.x = (side === 1 ? -117 : 103) * DEG * draw;
          }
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
