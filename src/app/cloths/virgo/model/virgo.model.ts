// Virgo Gold Cloth: where each piece sits as the worn cloth (an empty armour on an invisible wearer facing
// +z) and as the object form (the winged maiden kneeling in prayer, facing +z too). Both come from one
// body (body.json): the worn joints are the game model's, posed on our stance, where the pieces were
// measured (tools/blender/virgo/), and the object joints are the kneeling maiden's, with the same bones.
import * as THREE from 'three';
import { GlbLibrary, type JointSets } from '../../../three/glb-library';
import type { V3 } from '../../../three/kit/geometry';
import { DEG, mat4, virgoGlyph } from '../../../three/kit/geometry';
import { Rigid } from '../../../three/materials';
import type { BodyForm, ClothModel, PieceModel } from '../../../three/model';
import { P, aimPose, clonePose, mirrorPose, type Pose } from '../../../three/pose';
import body from './body.json';

type Joints = Record<keyof typeof body.worn, V3>;
export const WORN = body.worn as Joints;
export const OBJECT = body.object as Joints;

/** The classic cloth's GLB (tools/blender/build_virgo.py) and its lite copy. */
export const LIBRARY = new GlbLibrary('virgo', (lite) => `models/virgo-classic${lite ? '-lite' : ''}.glb`);

const q = (axis: V3, deg: number) => new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(...axis), deg * DEG);
const at = (p: V3, rot: THREE.Quaternion): Pose => ({ p: new THREE.Vector3(...p), q: rot, s: new THREE.Vector3(1, 1, 1) });

/** The frames the pieces were built in (tools/blender/virgo/surfaces.py FRAMES), on a body's joints. */
function frames(j: Joints, form: BodyForm) {
  const object = form === 'object';
  const lean = q([1, 0, 0], object ? body.lean : 0);
  const head = object ? q([0, 0, 1], body.tilt).multiply(q([1, 0, 0], body.bow)).multiply(lean.clone()) : new THREE.Quaternion();
  return {
    trunk: at(j.chest, lean),
    hips: at(j.waist, new THREE.Quaternion()),
    head: at(j.head, head),
    upperArm: aimPose(j.shoulder, j.elbow),
    // in prayer the forearm's and the hand's outer sides turn up and out: their fronts face the chest
    forearm: aimPose(j.elbow, j.wrist, object ? [0, 0.4, -1] : [0, 0, 1]),
    hand: aimPose(j.wrist, j.hand, object ? [0, 0, -1] : [0, 0, 1]),
    thigh: aimPose(j.hip, j.knee),
    // kneeling, the shin lies back along the ground with its front down
    shin: aimPose(j.knee, j.ankle, object ? [0, -1, 0] : [0, 0, 1]),
  };
}
export const WORN_FRAMES = frames(WORN, 'worn');
export const OBJECT_FRAMES = frames(OBJECT, 'object');

/**
 * The boot turns at the ankle (its node, perneira_sapata, is square to the world at the worn rest). Kneeling,
 * the foot lies back along the ground on its instep, sole up: the boot turned half a turn about x.
 */
const bootTurn = WORN_FRAMES.shin.q.clone().multiply(OBJECT_FRAMES.shin.q.clone().invert()).multiply(q([1, 0, 0], 180));
export const JOINTS: Record<string, JointSets> = {
  'perneira-e': { totem: { perneira_sapata: { p: new THREE.Vector3(), q: bootTurn } } },
  'perneira-d': { totem: { perneira_sapata: { p: new THREE.Vector3(), q: bootTurn.clone() } } },
};

type Build = PieceModel['build'];
type FrameKey = keyof typeof WORN_FRAMES;

/** Without the GLB (tests, a failed download): a plain gold stand-in of about the piece's size. */
function standIn(size: V3, offset: V3 = [0, 0, 0]): Build {
  return (bank, owner) => ({
    root: bank.make(new Rigid().add(new THREE.BoxGeometry(...size), 'gold', mat4(offset)), owner),
  });
}

export function makeModel(detailed: boolean): ClothModel {
  const g = (name: string, side: 1 | -1, fallback: Build, joints?: JointSets): Build =>
    (detailed ? LIBRARY.piece(name, side, fallback, joints) : fallback);
  const one = (id: string, frame: FrameKey, fallback: Build, hotspot: V3, order: number, explode: Partial<Record<BodyForm, V3>>): PieceModel => ({
    id, build: g(id, 1, fallback), hotspot, order, explode,
    poses: { worn: clonePose(WORN_FRAMES[frame]), object: clonePose(OBJECT_FRAMES[frame]) },
  });
  const pair = (id: string, frame: FrameKey, fallback: Build, hotspot: V3, order: number, out: V3): PieceModel[] =>
    ([1, -1] as const).map((s) => ({
      id: `${id}-${s === 1 ? 'e' : 'd'}`,
      build: g(id, s, fallback, JOINTS[`${id}-${s === 1 ? 'e' : 'd'}`]),
      hotspot: [hotspot[0] * s, hotspot[1], hotspot[2]] as V3,
      order,
      explode: { worn: [out[0] * s, out[1], out[2]] as V3, object: [out[0] * s, out[1], out[2]] as V3 },
      poses: s === 1
        ? { worn: clonePose(WORN_FRAMES[frame]), object: clonePose(OBJECT_FRAMES[frame]) }
        : { worn: mirrorPose(WORN_FRAMES[frame], 'x'), object: mirrorPose(OBJECT_FRAMES[frame], 'x') },
    }));
  // exploded: the viewer spreads the pieces from the form's centre (half as much in y), which would sink the
  // greaves into the pedestal; their extra lifts them back over it
  const pieces: PieceModel[] = [
    ...pair('perneira', 'shin', standIn([0.1, 0.55, 0.1], [0, -0.28, 0]), [0, -0.12, 0.08], 0, [0.06, 0.24, 0.06]),
    ...pair('coxal', 'thigh', standIn([0.12, 0.2, 0.13], [0, -0.3, 0]), [0, -0.26, 0.08], 1, [0.09, 0.12, 0.1]),
    one('cinturao', 'hips', standIn([0.3, 0.05, 0.25], [0, 0.135, 0]), [0, 0.14, 0.13], 2.2, { worn: [0, 0.06, 0.08], object: [0, 0.06, 0.1] }),
    one('dorsal', 'trunk', standIn([0.3, 0.45, 0.06], [0, 0, -0.1]), [0, 0.05, -0.14], 2, { worn: [0, 0.05, -0.25], object: [0, 0.05, -0.28] }),
    one('saiote', 'hips', standIn([0.36, 0.3, 0.3], [0, 0, 0]), [0, -0.05, 0.14], 2.6, { worn: [0, 0, 0.22], object: [0, -0.02, 0.26] }),
    one('peitoral', 'trunk', standIn([0.3, 0.45, 0.06], [0, 0, 0.1]), [0, 0.02, 0.13], 3, { worn: [0, 0.04, 0.24], object: [0, 0.04, 0.28] }),
    ...pair('ombreira', 'trunk', standIn([0.2, 0.1, 0.22], [0.2, 0.15, 0]), [0.22, 0.16, 0.05], 4, [0.12, 0.14, 0]),
    ...pair('bracal', 'upperArm', standIn([0.1, 0.12, 0.1], [0, -0.17, 0]), [0.04, -0.15, 0.02], 4.5, [0.12, 0.02, 0]),
    ...pair('bracelete', 'forearm', standIn([0.08, 0.25, 0.08], [0, -0.12, 0]), [0.03, -0.12, 0.02], 5, [0.1, -0.08, 0.04]),
    ...pair('manopla', 'hand', standIn([0.06, 0.12, 0.09], [0, -0.06, 0]), [0.02, -0.06, 0.02], 6, [0.08, -0.06, 0.06]),
    one('elmo', 'head', standIn([0.24, 0.2, 0.26]), [0, 0.11, 0.08], 8, { worn: [0, 0.3, 0], object: [0, 0.3, 0.05] }),
  ];
  if (detailed) {
    pieces.push({
      id: 'estrutura', build: g('estrutura', 1, () => ({ root: new THREE.Group() })), hotspot: [0.3, 1.0, -0.2], order: 1.6, anchor: true,
      poses: {
        object: P([0, 0, 0]),
        worn: { p: new THREE.Vector3(0, 0.9, -0.1), q: new THREE.Quaternion(), s: new THREE.Vector3(0.001, 0.001, 0.001), hidden: true },
      },
    });
  }
  return {
    id: 'virgo',
    pieces,
    channels: {
      box: { wings: 0, draw: 0, totem: 0 },
      object: { wings: 0, draw: 0, totem: 1 },
      worn: { wings: 0, draw: 0, totem: 0 },
    },
    view: {
      box: { target: [0, 0.5, 0], dist: 5.4 },
      object: { target: [0, 0.68, 0], dist: 6.6 },
      worn: { target: [0, 1.0, 0], dist: 8.1 },
    },
    emblem: () => virgoGlyph(0.2, 0.014),
  };
}

/** Procedural stand-ins (no network); kept for tests and as the fallback. */
export const VIRGO_MODEL = makeModel(false);

/** Loads the detailed GLB when available and returns the matching model. */
export async function loadVirgo(): Promise<ClothModel> {
  return makeModel(await LIBRARY.load());
}
