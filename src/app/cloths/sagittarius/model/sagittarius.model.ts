// Sagittarius Gold Cloth: where each piece sits as the worn cloth (an empty armour on an
// invisible 1.80 m mannequin facing +z) and as the object form (the centaur archer facing +x).
import * as THREE from 'three';
import type { V3 } from '../../../three/kit/geometry';
import { sagittariusGlyph } from '../../../three/kit/geometry';
import type { ClothModel, PieceModel } from '../../../three/model';
import { P, aimPose, basisPose, basisQuatYZ, compose, mirrorPose, type Pose } from '../../../three/pose';
import { glbBoxParts, glbPiece, loadDetailed, pickModelUrl } from './detailed';
import {
  BOW, buildArrow, buildBack, buildBelt, buildBow, buildBracer, buildChest, buildGauntlet,
  buildGreave, buildHelmet, buildShoulder, buildSkirt, buildThigh, buildWing,
} from './pieces';

// ---------- worn: mannequin joints (character's left on +x) ----------
const B = {
  head: [0, 1.66, 0],
  chest: [0, 1.3, 0],
  waist: [0, 1.04, 0],
  shoulder: [0.19, 1.45, 0],
  elbow: [0.29, 1.17, 0],
  wrist: [0.36, 0.925, 0.035],
  hand: [0.385, 0.75, 0.055],
  hip: [0.1, 0.93, 0],
  knee: [0.12, 0.495, 0.02],
  ankle: [0.12, 0.09, -0.005],
  wing: [0.09, 1.38, -0.15],
} satisfies Record<string, V3>;

const wornL = {
  shoulder: P(B.shoulder),
  bracer: aimPose(B.elbow, B.wrist),
  gauntlet: aimPose(B.wrist, B.hand),
  thigh: aimPose(B.hip, B.knee),
  greave: aimPose(B.knee, B.ankle),
  wing: basisPose(B.wing, [1, 0, -0.32], [0, 1, 0]),
};
const wornBow: Pose = { p: new THREE.Vector3(0.43, 0.72, 0.07), q: basisQuatYZ([0, 1, 0], [1, 0, 0]), s: new THREE.Vector3(1, 1, 1) };
const wornArrow: Pose = { p: new THREE.Vector3(-0.4, 1.04, 0.075), q: basisQuatYZ([0, 0, 1], [0, -1, 0]), s: new THREE.Vector3(1, 1, 1) };

// ---------- object: the centaur archer, facing +x ----------
/** Maps the mannequin's torso onto the centaur's human half. */
const HUMAN: Pose = P([0.3, 0.26, 0], [0, 90, 0]);
const human = (p: Pose) => compose(HUMAN, p);
const vec = (a: V3) => new THREE.Vector3(...a);
const arr = (v: THREE.Vector3): V3 => [v.x, v.y, v.z];

const shoulderL = vec([0.3, 1.71, -0.19]);
const armDir = vec([1, 0.54, 0.22]).normalize();
const aim = vec([1, 0.31, 0]).normalize();
const elbowL = shoulderL.clone().addScaledVector(armDir, 0.3);
const wristL = elbowL.clone().addScaledVector(armDir, 0.26);
const handL = wristL.clone().addScaledVector(armDir, 0.13);
const grip = wristL.clone().addScaledVector(armDir, 0.07);
/** The bow is held larger in the object form, as tall as on the anime's totem. */
const BOW_SCALE = 1.25;
const nock = grip.clone().addScaledVector(aim, (BOW.rest - BOW.draw) * BOW_SCALE);
const wristR = nock.clone().add(vec([-0.07, -0.01, 0.05]));
const elbowR = vec([0.06, 1.79, 0.17]);
const bowUp = vec([0, 1, 0]).addScaledVector(aim, -aim.y).normalize();
const bowQ = basisQuatYZ(bowUp, aim);
const arrowQ = bowQ.clone().multiply(new THREE.Quaternion().setFromAxisAngle(vec([0, 0, 1]), THREE.MathUtils.degToRad(72)));

const objectWingL = basisPose([0.15, 1.64, -0.09], [-0.32, 0.27, -1], [0.16, 1, 0], 1.12);

type Build = PieceModel['build'];

function pair(
  id: string,
  build: (side: 1 | -1) => Build,
  worn: Pose,
  objectL: Pose,
  objectR: Pose | null,
  hotspot: V3,
  order: number,
  explode?: { L?: PieceModel['explode']; R?: PieceModel['explode'] },
): PieceModel[] {
  return [
    { id: `${id}-e`, build: build(1), poses: { worn, object: objectL }, hotspot, order, explode: explode?.L },
    {
      id: `${id}-d`,
      build: build(-1),
      poses: { worn: mirrorPose(worn, 'x'), object: objectR ?? mirrorPose(objectL, 'z') },
      hotspot: [-hotspot[0], hotspot[1], hotspot[2]],
      order: order + 0.5,
      explode: explode?.R,
    },
  ];
}

const ONE = () => new THREE.Vector3(1, 1, 1);

/**
 * Object-form leg layout. The detailed model has an internal frame (like a figure's object
 * frame), so the leg armour sits at natural size on its joints; the procedural fallback has no
 * frame and stretches the pieces into whole legs instead.
 */
function legs(detailed: boolean) {
  if (detailed) {
    // Match the chassis in tools/blender/sagittarius/frame.py.
    const fit = (start: V3, end: V3, length: number, facing: V3): Pose =>
      aimPose(start, end, facing, [1, vec(start).distanceTo(vec(end)) / length, 1]);
    return {
      greaveL: fit([-0.92, 0.43, -0.17], [-0.77, 0.065, -0.18], 0.42, [1, 0, 0]),
      greaveR: fit([-0.73, 0.45, 0.16], [-0.54, 0.069, 0.18], 0.42, [1, 0, 0]),
      thighL: fit([0.26, 1.0, -0.13], [0.64, 0.97, -0.17], 0.432, [0.2, 1, 0]),
      thighR: fit([0.24, 1.0, 0.13], [0.37, 0.59, 0.19], 0.432, [1, 0, 0]),
      // the waist belt becomes the girth, riding over the barding lames
      belt: basisPose([0.1, 1.03, 0], [0, 1, 0], [1, 0, 0], [1.52, 1, 1.95]),
      back: basisPose([-0.27, 1.04, 0], [0, 0, -1], [1, 0, 0], [1.16, 1.78, 1.9]),
    };
  }
  return {
    greaveL: aimPose([-0.66, 0.98, -0.13], [-0.8, 0, -0.13], [1, 0, 0], [1.1, 2, 1.1]),
    greaveR: aimPose([-0.6, 0.98, 0.13], [-0.68, 0, 0.13], [1, 0, 0], [1.1, 2, 1.1]),
    thighL: aimPose([0.24, 1.0, -0.13], [0.62, 0.74, -0.13], [0.5, 1, 0], [1.15, 1.5, 1.15]),
    thighR: aimPose([0.22, 1.0, 0.13], [0.27, 0.05, 0.13], [1, 0, 0], [1.15, 2.2, 1.15]),
    belt: basisPose([0.0, 1.06, 0], [0, 1, 0], [1, 0, 0], [1.45, 1, 1.75]),
    back: basisPose([-0.34, 0.96, 0], [0, 0, -1], [1, 0, 0], [1.25, 2.2, 3.0]),
  };
}

/** The cloth's pieces; `detailed` uses the Blender-sculpted GLB (see detailed.ts). */
export function makeModel(detailed: boolean): ClothModel {
  const g = (name: string, side: 1 | -1, fallback: Build): Build => (detailed ? glbPiece(name, side, fallback) : fallback);
  const L = legs(detailed);
  const greave = (side: 1 | -1): Build => {
    const fallback: Build = (bank, owner) => buildGreave(bank, owner, side);
    if (!detailed) return fallback;
    const pose = side === 1 ? L.greaveL : L.greaveR;
    const up = new THREE.Vector3(0, 1, 0).applyQuaternion(pose.q.clone().invert());
    return glbPiece('perneira', side, fallback, Math.atan2(up.z, up.y));
  };
  const pieces: PieceModel[] = [
    ...pair('perneira', greave, wornL.greave, L.greaveL, L.greaveR, [0.0, -0.2, 0.07], 0),
    ...pair('coxal', (s) => g('coxal', s, (b, o) => buildThigh(b, o, s)), wornL.thigh, L.thighL, L.thighR, [0.03, -0.2, 0.08], 1),
    {
      id: 'cinturao', build: g('cinturao', 1, buildBelt), hotspot: [0, 0, 0.13], order: 2.2,
      poses: { worn: P(B.waist), object: L.belt },
      explode: { worn: [0, 0.08, 0.06], object: [0.1, -0.1, 0] },
    },
    {
      id: 'dorsal', build: g('dorsal', 1, buildBack), hotspot: [0, 0.05, -0.15], order: 2,
      poses: { worn: P(B.chest), object: L.back },
      explode: { worn: [0, 0.05, -0.25], object: [0, 0.35, 0] },
    },
    {
      id: 'saiote', build: g('saiote', 1, buildSkirt), hotspot: [0, -0.16, 0.14], order: 2.6,
      poses: { worn: P(B.waist), object: human(P(B.waist)) },
      explode: { worn: [0, -0.16, 0.22], object: [0.25, -0.1, 0] },
    },
    {
      id: 'peitoral', build: g('peitoral', 1, buildChest), hotspot: [0, 0.04, 0.16], order: 3,
      poses: { worn: P(B.chest), object: human(P(B.chest)) },
      explode: { worn: [0, 0.04, 0.24], object: [0.2, 0.08, 0] },
    },
    ...pair('ombreira', (s) => g('ombreira', s, (b, o) => buildShoulder(b, o, s)), wornL.shoulder,
      human(wornL.shoulder), human(mirrorPose(wornL.shoulder, 'x')), [0.06, 0.08, 0], 4),
    ...pair('bracelete', (s) => g('bracelete', s, (b, o) => buildBracer(b, o, s)), wornL.bracer,
      aimPose(arr(elbowL), arr(wristL), [0, 1, 0]), aimPose(arr(elbowR), arr(wristR), [0, 1, 0]), [0.05, -0.12, 0], 5),
    ...pair('manopla', (s) => g('manopla', s, (b, o) => buildGauntlet(b, o, s)), wornL.gauntlet,
      aimPose(arr(wristL), arr(handL), [0, 1, 0]),
      aimPose(arr(wristR), arr(nock.clone().addScaledVector(aim, 0.05)), [0, 1, 0]), [0.045, -0.06, 0], 6),
    ...pair('asa', (s) => g('asa', s, (b, o) => buildWing(b, o, s)), wornL.wing, objectWingL, null, [0.22, 0.02, 0.02], 7,
      { L: { worn: [0.35, 0.1, -0.25], object: [0, 0.3, -0.35] }, R: { worn: [-0.35, 0.1, -0.25], object: [0, 0.3, 0.35] } }),
    {
      id: 'elmo', build: g('elmo', 1, buildHelmet), hotspot: [0, 0.2, 0.1], order: 8,
      poses: { worn: P(B.head), object: human(P(B.head, [-12, 0, 0])) },
      explode: { worn: [0, 0.3, 0], object: [0.1, 0.35, 0] },
    },
    {
      id: 'arco', build: g('arco', 1, buildBow), hotspot: [0, 0.3, 0.04], order: 9,
      poses: { worn: wornBow, object: { p: grip.clone(), q: bowQ.clone(), s: ONE().multiplyScalar(BOW_SCALE) } },
      explode: { worn: [0.3, 0, 0.1], object: [0.35, 0.1, -0.2] },
    },
    {
      id: 'flecha', build: g('flecha', 1, buildArrow), hotspot: [0, 0, 0.62], order: 9.5,
      poses: { worn: wornArrow, object: { p: nock.clone(), q: (detailed ? arrowQ : bowQ).clone(), s: ONE().multiplyScalar(BOW_SCALE) } },
      explode: { worn: [-0.3, 0, 0.1], object: [0.2, 0.25, 0.2] },
    },
  ];
  if (detailed) {
    pieces.push({
      id: 'estrutura', build: g('estrutura', 1, () => ({ root: new THREE.Group() })), hotspot: [-0.3, 1.0, 0.19], order: 1.6, anchor: true,
      poses: {
        object: P([0, 0, 0]),
        worn: { p: new THREE.Vector3(-0.2, 0.9, 0), q: new THREE.Quaternion(), s: new THREE.Vector3(0.001, 0.001, 0.001), hidden: true },
      },
    });
  }
  return {
    id: 'sagittarius',
    pieces,
    channels: {
      box: { wings: 0, draw: 0 },
      object: { wings: 1, draw: 1 },
      worn: { wings: 0.35, draw: 0 },
    },
    view: {
      box: { target: [0, 0.5, 0], dist: 5.4 },
      object: { target: [0.0, 1.2, 0], dist: 9.2 },
      worn: { target: [0, 0.98, 0], dist: 7.6 },
    },
    emblem: () => sagittariusGlyph(0.2, 0.014),
    boxParts: detailed ? glbBoxParts : undefined,
  };
}

/** Procedural model (no network); kept for tests and as the fallback. */
export const SAGITTARIUS_MODEL = makeModel(false);

/** Loads the detailed GLB when available and returns the matching model. */
export async function loadSagittarius(url = pickModelUrl()): Promise<ClothModel> {
  return makeModel(await loadDetailed(url));
}
