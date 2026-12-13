// Sagittarius Gold Cloth: where each piece sits as the worn cloth (an empty armour on an
// invisible 1.80 m mannequin facing +z) and as the object form (the centaur archer facing +x).
import * as THREE from 'three';
import type { V3 } from '../../../three/kit/geometry';
import { sagittariusGlyph } from '../../../three/kit/geometry';
import type { BodyForm, ClothModel, PieceModel } from '../../../three/model';
import { P, aimPose, basisPose, basisQuatYZ, compose, mirrorPose, type Pose } from '../../../three/pose';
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
const armDir = vec([1, 0.33, 0.12]).normalize();
const aim = vec([1, 0.33, 0]).normalize();
const elbowL = shoulderL.clone().addScaledVector(armDir, 0.3);
const wristL = elbowL.clone().addScaledVector(armDir, 0.26);
const handL = wristL.clone().addScaledVector(armDir, 0.13);
const grip = wristL.clone().addScaledVector(armDir, 0.07);
const nock = grip.clone().addScaledVector(aim, BOW.rest - BOW.draw);
const wristR = nock.clone().add(vec([-0.07, -0.01, 0.05]));
const elbowR = vec([0.06, 1.76, 0.17]);
const bowUp = vec([0, 1, 0]).addScaledVector(aim, -aim.y).normalize();
const bowQ = basisQuatYZ(bowUp, aim);

const objectWingL = basisPose([0.15, 1.64, -0.09], [-0.5, 0.25, -1], [0.2, 1, 0]);

const both = <T extends Record<BodyForm, Pose>>(left: T) => left;

function pair(
  id: string,
  build: (side: 1 | -1) => PieceModel['build'],
  worn: Pose,
  objectL: Pose,
  objectR: Pose | null,
  hotspot: V3,
  order: number,
  explode?: { L?: PieceModel['explode']; R?: PieceModel['explode'] },
): PieceModel[] {
  return [
    { id: `${id}-e`, build: build(1), poses: both({ worn, object: objectL }), hotspot, order, explode: explode?.L },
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

const PIECES: PieceModel[] = [
  ...pair('perneira', (s) => (b, o) => buildGreave(b, o, s), wornL.greave,
    aimPose([-0.66, 0.98, -0.13], [-0.8, 0, -0.13], [1, 0, 0], [1.1, 2, 1.1]),
    aimPose([-0.6, 0.98, 0.13], [-0.68, 0, 0.13], [1, 0, 0], [1.1, 2, 1.1]),
    [0.0, -0.2, 0.07], 0),
  ...pair('coxal', (s) => (b, o) => buildThigh(b, o, s), wornL.thigh,
    aimPose([0.24, 1.0, -0.13], [0.62, 0.74, -0.13], [0.5, 1, 0], [1.15, 1.5, 1.15]),
    aimPose([0.22, 1.0, 0.13], [0.27, 0.05, 0.13], [1, 0, 0], [1.15, 2.2, 1.15]),
    [0.03, -0.2, 0.08], 1),
  {
    id: 'cinturao', build: buildBelt, hotspot: [0, 0, 0.13], order: 2.2,
    poses: { worn: P(B.waist), object: basisPose([0.0, 1.06, 0], [0, 1, 0], [1, 0, 0], [1.45, 1, 1.75]) },
    explode: { worn: [0, 0.08, 0.06], object: [0.1, -0.1, 0] },
  },
  {
    id: 'dorsal', build: buildBack, hotspot: [0, 0.05, -0.15], order: 2,
    poses: { worn: P(B.chest), object: basisPose([-0.34, 0.96, 0], [0, 0, -1], [1, 0, 0], [1.25, 2.2, 3.0]) },
    explode: { worn: [0, 0.05, -0.25], object: [0, 0.35, 0] },
  },
  {
    id: 'saiote', build: buildSkirt, hotspot: [0, -0.16, 0.14], order: 2.6,
    poses: { worn: P(B.waist), object: human(P(B.waist)) },
    explode: { worn: [0, -0.16, 0.22], object: [0.25, -0.1, 0] },
  },
  {
    id: 'peitoral', build: buildChest, hotspot: [0, 0.04, 0.16], order: 3,
    poses: { worn: P(B.chest), object: human(P(B.chest)) },
    explode: { worn: [0, 0.04, 0.24], object: [0.2, 0.08, 0] },
  },
  ...pair('ombreira', (s) => (b, o) => buildShoulder(b, o, s), wornL.shoulder,
    human(wornL.shoulder), human(mirrorPose(wornL.shoulder, 'x')),
    [0.06, 0.07, 0], 4),
  ...pair('bracelete', (s) => (b, o) => buildBracer(b, o, s), wornL.bracer,
    aimPose(arr(elbowL), arr(wristL), [0, 1, 0]),
    aimPose(arr(elbowR), arr(wristR), [0, 1, 0]),
    [0.05, -0.12, 0], 5),
  ...pair('manopla', (s) => (b, o) => buildGauntlet(b, o, s), wornL.gauntlet,
    aimPose(arr(wristL), arr(handL), [0, 1, 0]),
    aimPose(arr(wristR), arr(nock.clone().addScaledVector(aim, 0.05)), [0, 1, 0]),
    [0.045, -0.06, 0], 6),
  ...pair('asa', (s) => (b, o) => buildWing(b, o, s), wornL.wing,
    objectWingL, null,
    [0.22, 0.02, 0.02], 7,
    { L: { worn: [0.35, 0.1, -0.25], object: [0, 0.3, -0.35] }, R: { worn: [-0.35, 0.1, -0.25], object: [0, 0.3, 0.35] } }),
  {
    id: 'elmo', build: buildHelmet, hotspot: [0, 0.2, 0.1], order: 8,
    poses: { worn: P(B.head), object: human(P(B.head, [-12, 0, 0])) },
    explode: { worn: [0, 0.3, 0], object: [0.1, 0.35, 0] },
  },
  {
    id: 'arco', build: buildBow, hotspot: [0, 0.3, 0.04], order: 9,
    poses: { worn: wornBow, object: { p: grip.clone(), q: bowQ.clone(), s: new THREE.Vector3(1, 1, 1) } },
    explode: { worn: [0.3, 0, 0.1], object: [0.35, 0.1, -0.2] },
  },
  {
    id: 'flecha', build: buildArrow, hotspot: [0, 0, 0.62], order: 9.5,
    poses: { worn: wornArrow, object: { p: nock.clone(), q: bowQ.clone(), s: new THREE.Vector3(1, 1, 1) } },
    explode: { worn: [-0.3, 0, 0.1], object: [0.2, 0.25, 0.2] },
  },
];

export const SAGITTARIUS_MODEL: ClothModel = {
  id: 'sagittarius',
  pieces: PIECES,
  channels: {
    box: { wings: 0, draw: 0 },
    object: { wings: 1, draw: 1 },
    worn: { wings: 0.35, draw: 0 },
  },
  view: {
    box: { target: [0, 0.5, 0], dist: 5.4 },
    object: { target: [0.05, 1.2, 0], dist: 8.8 },
    worn: { target: [0, 0.98, 0], dist: 7.4 },
  },
  emblem: () => sagittariusGlyph(0.2, 0.014),
};
