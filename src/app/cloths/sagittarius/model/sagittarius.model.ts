// Sagittarius Gold Cloth: where each piece sits as the worn cloth (an empty armour on an
// invisible wearer facing +z, at full draw) and as the object form (the centaur archer facing +x).
import * as THREE from 'three';
import type { V3 } from '../../../three/kit/geometry';
import { DEG, sagittariusGlyph } from '../../../three/kit/geometry';
import type { ClothModel, PieceModel, ShotModel } from '../../../three/model';
import { P, aimPose, basisPose, basisQuatYZ, clonePose, compose, mirrorPose, type Pose } from '../../../three/pose';
import { type JointPose, type JointSets, WORN_WINGS, glbBoxParts, glbPiece, loadDetailed, pickModelUrl } from './detailed';
import {
  BOW, buildArrow, buildBack, buildBelt, buildBow, buildBracer, buildChest, buildGauntlet,
  buildGreave, buildHelmet, buildShoulder, buildSkirt, buildThigh, buildWing,
} from './pieces';
import stance from './stance.json';

// ---------- worn: the wearer's joints (character's left on +x) ----------
// The proportions are measured on the full-size statue, whose breastplate is 0.18 of the height: long
// legs, the belt at 0.62 of the height, the pauldrons 2.4 breastplates across and the collar close
// under the helmet (docs/pipeline-das-armaduras.md, 4.6.2).
const B = {
  head: [0, 1.778, 0],
  chest: [0, 1.458, 0],
  waist: [0, 1.2, 0],
  shoulder: [0.1764, 1.593, 0],
  hip: [0.11, 1.091, 0],
  knee: [0.124, 0.624, 0.006],
  ankle: [0.124, 0.0845, 0.006],
  wing: [0.0756, 1.512, -0.126],
} satisfies Record<string, V3>;
/** The torso's plates are modelled at the centaur's size (see C); the wearer's are this much smaller. */
const FIT = 0.84;

const wornL = {
  shoulder: P(B.shoulder, [0, 0, 0], FIT),
  thigh: aimPose(B.hip, B.knee, [0, 0, 1], 1.08),
  greave: aimPose(B.knee, B.ankle, [0, 0, 1], [1.16, 1.28, 1.16]),
  wing: basisPose(B.wing, [1, 0, -0.32], [0, 1, 0]),
};
const wornTrunk = P(B.chest, [0, 0, 0], [FIT, 0.9, FIT]);
const wornHips = P(B.waist, [0, 0, 0], FIT);

// ---------- object: the centaur archer, facing +x ----------
// The stance (turn and lean of the waist, aim, leg joints) lives in stance.json, which
// tools/blender/sagittarius/frame.py also reads to build the horse's chassis and the arms on the
// same joints. Everything here has the horse facing +x; FACING turns the whole totem at the end.
const vec = (a: V3) => new THREE.Vector3(...a);
const arr = (v: THREE.Vector3): V3 => [v.x, v.y, v.z];
const WAIST = vec(stance.waist as V3);
const UP = vec([0, 1, 0]);
const ONE = () => vec([1, 1, 1]);
/** Turns the finished totem to show its chest and the drawn bow to the default camera. */
export const FACING: Pose = P([0, 0, 0], [0, stance.facing, 0]);
/** The joints of the centaur's human half, from its waist and facing +z. Its torso keeps the plates' full size. */
const C = { chest: [0, 0.26, 0], shoulder: [0.21, 0.41, 0], head: [0, 0.62, 0] } satisfies Record<string, V3>;
const HUMAN: Pose = P(arr(WAIST), [0, 90, 0]);
const human = (p: Pose) => compose(HUMAN, p);

/** Level direction at `deg` from the horse's heading, turning toward the archer's left. */
const heading = (deg: number) => vec([Math.cos(deg * DEG), 0, -Math.sin(deg * DEG)]);
/** Turns `v` in the vertical plane of the level direction `d`, so that `d` itself would rise by `deg`. */
const raised = (v: THREE.Vector3, d: THREE.Vector3, deg: number) => v.clone().applyAxisAngle(vec([-d.z, 0, d.x]), deg * DEG);
const ahead = heading(stance.aimYaw);
/** Horizontal axis across the shot: turning about it raises the arrow and the shoulders. */
const across = vec([-ahead.z, 0, ahead.x]);

/** Turn round the spine, then lean back in the arrow's plane, both about the waist (degrees). */
const aboutWaist = (turn: number, lean: number): Pose => compose(
  { p: WAIST.clone(), q: new THREE.Quaternion().setFromAxisAngle(across, lean * DEG), s: vec([1, 1, 1]) },
  compose(P([0, 0, 0], [0, -turn, 0]), P([-WAIST.x, -WAIST.y, -WAIST.z])),
);
/**
 * An archer stands side-on to the target with the shoulders along the arrow. The centaur shoots
 * across its own flank, so the chest keeps looking where the horse does and the waist hardly turns:
 * the chest gives the last few degrees (twist) and leans back until the shoulders carry the
 * arrow's slope.
 */
const TORSO = aboutWaist(stance.twist, stance.lean);
const HIPS = aboutWaist(stance.hipTwist, 0);
const twisted = (p: Pose) => compose(TORSO, p);
const upper = (p: Pose) => twisted(human(p));
const at = (m: V3) => upper(P(m)).p;
const trunk = upper(P(C.chest));
const hips = compose(HIPS, HUMAN);
const chestDir = vec([0, 0, 1]).applyQuaternion(trunk.q);

export const UPPER_ARM = 0.31;
export const FOREARM = 0.26;
/** Two-bone reach: the elbow sits on the side of the shoulder-wrist line the pole points to. */
export function elbowFor(shoulder: THREE.Vector3, wrist: THREE.Vector3, pole: THREE.Vector3): THREE.Vector3 {
  const d = wrist.clone().sub(shoulder);
  const len = Math.min(d.length(), UPPER_ARM + FOREARM - 1e-4);
  const u = d.normalize();
  const cosA = THREE.MathUtils.clamp((UPPER_ARM ** 2 + len ** 2 - FOREARM ** 2) / (2 * UPPER_ARM * len), -1, 1);
  const v = pole.clone().addScaledVector(u, -pole.dot(u)).normalize();
  return shoulder.clone().addScaledVector(u, UPPER_ARM * cosA).addScaledVector(v, UPPER_ARM * Math.sqrt(1 - cosA * cosA));
}

/** The bow is held larger than the plain bow of pieces.ts, so its draw reaches from the outstretched fist to the jaw. */
export const BOW_SCALE = 1.15;

/** An archer at full draw: where the bow, the arrow, both arms and the head go. */
export interface Archer {
  aim: THREE.Vector3;
  head: THREE.Vector3;
  helmetQ: THREE.Quaternion;
  nock: THREE.Vector3;
  grip: THREE.Vector3;
  bowQ: THREE.Quaternion;
  arrowQ: THREE.Quaternion;
  shoulderL: THREE.Vector3;
  elbowL: THREE.Vector3;
  wristL: THREE.Vector3;
  handL: THREE.Vector3;
  /** The bow forearm is rolled halfway between hanging and gripping, so its bracer opens downward. */
  bracerFront: V3;
  shoulderR: THREE.Vector3;
  elbowR: THREE.Vector3;
  wristR: THREE.Vector3;
  /** Size of the bow (and the arrow) in the archer's hands, against pieces.ts's BOW. */
  bowScale: number;
}

/**
 * Full draw, in either form, from the head, the shoulders, the way the chest faces and the level
 * directions of the shot (`ahead`) and of the face (`look`). The arrow rises `stance.aimPitch`; the
 * neck turns the face most of the way to the target and the eyes do the rest. The string comes back
 * under the jaw, in front of the chest and clear of the helmet (stance.nock: ahead of the head, under
 * it and back along the arrow). The fist holds the bow under the arrow, which rests on top of it; the
 * bow arm is nearly straight, with the elbow turned toward `elbowPole`. The draw hand hooks the string,
 * the forearm carries on the arrow's line and the elbow sits straight behind the hand. The draw, from
 * the string to the grip, grows with the size of the bow (`bowScale`).
 */
function fullDraw(o: {
  head: THREE.Vector3; shoulderL: THREE.Vector3; shoulderR: THREE.Vector3; chestDir: THREE.Vector3;
  ahead: THREE.Vector3; look: THREE.Vector3; elbowPole: THREE.Vector3; bowScale: number;
}): Archer {
  const { head, shoulderL, shoulderR, chestDir, bowScale } = o;
  const aim = raised(o.ahead, o.ahead, stance.aimPitch);
  const headFwd = raised(o.look, o.look, stance.aimPitch * 0.6);
  const headUp = raised(UP, o.look, stance.aimPitch * 0.6);
  const [nockAhead, nockUp, nockBack] = stance.nock;
  const nock = head.clone().addScaledVector(chestDir, nockAhead).addScaledVector(UP, nockUp).addScaledVector(aim, -nockBack);
  const bowUp = UP.clone().addScaledVector(aim, -aim.y).normalize();
  const grip = nock.clone().addScaledVector(aim, (stance.draw * bowScale) / BOW_SCALE).addScaledVector(bowUp, -BOW.nock * bowScale);
  const armDir = grip.clone().sub(shoulderL).normalize();
  const wristL = grip.clone().addScaledVector(armDir, -0.07);
  const elbowL = elbowFor(shoulderL, wristL, o.elbowPole);
  const wristR = nock.clone().addScaledVector(aim, -0.075).addScaledVector(chestDir, 0.02);
  const bowQ = basisQuatYZ(bowUp, aim);
  return {
    aim, head, nock, grip, bowQ, shoulderL, elbowL, wristL, shoulderR, wristR, bowScale,
    helmetQ: basisQuatYZ(headUp, headFwd),
    arrowQ: bowQ.clone().multiply(new THREE.Quaternion().setFromAxisAngle(vec([0, 0, 1]), THREE.MathUtils.degToRad(72))),
    handL: wristL.clone().addScaledVector(wristL.clone().sub(elbowL).normalize(), 0.13),
    bracerFront: arr(chestDir.clone().multiplyScalar(0.87).addScaledVector(UP, 0.5)),
    elbowR: elbowFor(shoulderR, wristR, aim.clone().negate()),
  };
}

const archer = fullDraw({
  head: at(C.head), shoulderL: at(C.shoulder), shoulderR: at([-C.shoulder[0], C.shoulder[1], C.shoulder[2]]),
  chestDir, ahead, look: heading(stance.headYaw), elbowPole: vec([-1, -0.6, 0]), bowScale: BOW_SCALE,
});
export const { aim, head, nock, grip, shoulderL, elbowL, wristL, shoulderR, elbowR, wristR } = archer;
const helmetObject: Pose = { p: head.clone(), q: archer.helmetQ, s: ONE() };

// ---------- worn: the empty armour at full draw ----------
/**
 * The worn cloth shoots to its left (+x) with its chest to the front: side-on to the target like any
 * archer, the shoulders along the arrow and the arrow in front of the chest. It draws as the centaur
 * does, the face turned by the same `headYaw` from the chest's heading, the bow elbow turned back and
 * down; its legs, waist and wings stay as they are. Its shoulders are narrower than the centaur's broad
 * chest, so it holds the bow a little smaller, sized to its own draw: about 0.75 m, the wingspan over
 * 2.5, with the bow arm about as straight as the centaur's.
 */
export const WORN_BOW_SCALE = 1.06;
export const WORN_ARCHER = fullDraw({
  head: vec(B.head), shoulderL: vec(B.shoulder), shoulderR: vec([-B.shoulder[0], B.shoulder[1], B.shoulder[2]]),
  chestDir: vec([0, 0, 1]), ahead: vec([1, 0, 0]),
  look: vec([Math.sin(stance.headYaw * DEG), 0, Math.cos(stance.headYaw * DEG)]), elbowPole: vec([0, -0.6, -1]),
  bowScale: WORN_BOW_SCALE,
});
const helmetWorn: Pose = { p: vec(B.head), q: WORN_ARCHER.helmetQ, s: ONE() };

/**
 * The wings hang from the archer's back as they do when worn, arched above the shoulders and swept
 * back past the horse's flanks, a little smaller so their tips stay above the legs. They turn with
 * the chest but stay level.
 */
const sweep = stance.wingSweep * DEG;
const rise = stance.wingRise * DEG;
const [wingBack, wingUp, wingOut] = stance.wingRoot;
const wingBase = basisPose([WAIST.x - wingBack, WAIST.y + wingUp, -wingOut],
  [-Math.sin(sweep) * Math.cos(rise), Math.sin(rise), -Math.cos(sweep) * Math.cos(rise)], [0, 1, 0], stance.wingScale);
const wingObject = (p: Pose): Pose => ({ ...compose(aboutWaist(stance.twist, 0), p), p: twisted(p).p });
const objectWingL = wingObject(wingBase);
const objectWingR = wingObject(mirrorPose(wingBase, 'z'));

type Build = PieceModel['build'];

/**
 * A left piece and its mirror. `worn` is the left piece's worn pose, mirrored for the right one, or
 * both when the two sides do different things (the arms at full draw).
 */
function pair(
  id: string,
  build: (side: 1 | -1) => Build,
  worn: Pose | { L: Pose; R: Pose },
  objectL: Pose,
  objectR: Pose | null,
  hotspot: V3,
  order: number,
  explode?: { L?: PieceModel['explode']; R?: PieceModel['explode'] },
): PieceModel[] {
  const [wornL, wornR] = 'L' in worn ? [worn.L, worn.R] : [worn, mirrorPose(worn, 'x')];
  return [
    { id: `${id}-e`, build: build(1), poses: { worn: wornL, object: objectL }, hotspot, order, explode: explode?.L },
    {
      id: `${id}-d`,
      build: build(-1),
      poses: { worn: wornR, object: objectR ?? mirrorPose(objectL, 'z') },
      hotspot: [-hotspot[0], hotspot[1], hotspot[2]],
      order: order + 0.5,
      explode: explode?.R,
    },
  ];
}

/**
 * Object-form leg layout. The detailed model has an internal frame (like a figure's object frame): the
 * thigh guards arm its forelegs and the greaves its hind legs, on the same joints (frame.py, which gives
 * the other half of each leg the same shapes) and as large beside the torso's plates as when worn. The
 * procedural fallback has no frame and stretches the pieces into whole legs instead.
 */
function legs(detailed: boolean) {
  if (detailed) {
    const { foreL, foreR, hindL, hindR } = stance.legs;
    const fit = (start: number[], end: number[], length: number, across: number, facing: V3): Pose =>
      aimPose(start as V3, end as V3, facing, [across, vec(start as V3).distanceTo(vec(end as V3)) / length, across]);
    return {
      greaveL: fit(hindL.stifle, hindL.ankle, 0.42, 1.38, [1, 0, 0]),
      greaveR: fit(hindR.stifle, hindR.ankle, 0.42, 1.38, [1, 0, 0]),
      thighL: fit(foreL.elbow, foreL.knee, 0.432, 1.29, [1, 0, 0]),
      thighR: fit(foreR.elbow, foreR.knee, 0.432, 1.29, [0.2, 1, 0]),
    };
  }
  return {
    greaveL: aimPose([-0.4, 1.08, -0.13], [-0.56, 0, -0.13], [1, 0, 0], [1.1, 2.2, 1.1]),
    greaveR: aimPose([-0.34, 1.08, 0.13], [-0.34, 0, 0.13], [1, 0, 0], [1.1, 2.2, 1.1]),
    thighL: aimPose([0.24, 1.0, -0.13], [0.62, 0.74, -0.13], [0.5, 1, 0], [1.15, 1.5, 1.15]),
    thighR: aimPose([0.22, 1.0, 0.13], [0.27, 0.05, 0.13], [1, 0, 0], [1.15, 2.2, 1.15]),
  };
}

/**
 * What a raised arm asks of the plates round its shoulder, on the unmirrored left piece. The pauldron
 * turns (degrees round x, y and z) and rises on the strap at its inner corner. The deltoid cap follows a
 * share of the arm's swing and the biceps band all of it, and both roll round the arm to where they
 * clear their neighbours (stance_check.py).
 */
const RAISED = {
  left: { turn: [0, 0, 0] as V3, rise: 0, cap: { share: 0.6, roll: 144, out: 0.02 }, band: { share: 1, roll: 0, out: 0 } },
  right: { turn: [-20, 20, 0] as V3, rise: 0.015, cap: { share: 0.9, roll: -36, out: 0.01 }, band: { share: 1, roll: -82, out: 0 } },
};
/**
 * The worn chest is narrower than the centaur's, and the cap of the draw arm would graze it under the arm:
 * it stands a little further out along the arm.
 */
const WORN_RAISED: typeof RAISED = { ...RAISED, right: { ...RAISED.right, cap: { ...RAISED.right.cap, out: 0.035 } } };
const STRAP: V3 = [-0.115, 0.075, 0];
const raisedOn = (side: 1 | -1, raised = RAISED) => (side === 1 ? raised.left : raised.right);
const tipped = (side: 1 | -1): Pose => {
  const { turn: [x, y, z], rise } = raisedOn(side);
  const about = compose(P([STRAP[0], STRAP[1] + rise, STRAP[2]], [0, y, 0]), compose(P([0, 0, 0], [0, 0, z]), P([0, 0, 0], [x, 0, 0])));
  return compose(about, P(arr(vec(STRAP).negate())));
};

/**
 * The plates under the pauldron at full draw, in the pauldron's own unmirrored space, for an archer
 * whose chest turns by `chest` (the pauldron sits on it, tipped).
 */
function shoulderJoints(side: 1 | -1, a: Archer, chest: THREE.Quaternion, raised = RAISED): Record<string, JointPose> {
  const hanging = vec([0.1, -0.28, 0]).normalize();  // the arm the plates are modelled round (classic.py)
  const arm = (side === 1 ? a.elbowL.clone().sub(a.shoulderL) : a.elbowR.clone().sub(a.shoulderR))
    .applyQuaternion(chest.clone().invert()).normalize();
  arm.x *= side;
  const { q, p } = tipped(side);
  const back: Pose = { p: p.clone().negate().applyQuaternion(q.clone().invert()), q: q.clone().invert(), s: ONE() };
  const { cap, band } = raisedOn(side, raised);
  const on = ({ share, roll, out }: typeof cap): JointPose => compose(back, {
    p: arm.clone().multiplyScalar(out),
    q: new THREE.Quaternion().setFromAxisAngle(arm, roll * DEG)
      .multiply(new THREE.Quaternion().slerp(new THREE.Quaternion().setFromUnitVectors(hanging, arm), share)),
    s: ONE(),
  });
  return { ombreira_calota: on(cap), ombreira_lames: on(band) };
}
/** A skirt plate swung `deg` away from the body on its hinge (torso.py SKIRT_HINGES). */
const swung = (deg: number): JointPose => P([0, 0, 0], [-deg, 0, 0]);

/** The boot stands flat under a greave that leans, and the anklet between them takes half of the turn. */
function ankleJoints({ q, s }: Pose): Record<string, JointPose> {
  const level = vec([0, 0, 1]).applyQuaternion(q).setY(0).applyQuaternion(q.clone().invert()).divide(s);
  const turn = Math.atan2(-level.y, level.z) / DEG;
  return { perneira_sapata: P([0, 0, 0], [turn, 0, 0]), perneira_tornozeleira: P([0, 0, 0], [turn / 2, 0, 0]) };
}

/**
 * The kneecap stands halfway between the thigh guard and the lower leg that folds under it. The plates it
 * has to clear on a straight leg turn away as the leg bends, so it comes in against the hinge.
 */
function kneeJoint({ q, s }: Pose, { knee, ankle }: { knee: number[]; ankle: number[] }): Record<string, JointPose> {
  const shank = vec(ankle as V3).sub(vec(knee as V3)).applyQuaternion(q.clone().invert()).divide(s);
  const bend = Math.atan2(-shank.z, -shank.y);
  return { coxal_joelho: compose(P([0, 0, 0], [bend / DEG / 2, 0, 0]), P([0, 0, -stance.kneeTuck * Math.sin(bend)])) };
}

/**
 * The articulated children of the pieces, by piece id, channel and node name: `totem` in the object
 * form, `archer` for the worn cloth at full draw.
 */
export const JOINTS: Record<string, JointSets> = {
  'ombreira-e': { totem: shoulderJoints(1, archer, trunk.q), archer: shoulderJoints(1, WORN_ARCHER, wornTrunk.q, WORN_RAISED) },
  'ombreira-d': { totem: shoulderJoints(-1, archer, trunk.q), archer: shoulderJoints(-1, WORN_ARCHER, wornTrunk.q, WORN_RAISED) },
  saiote: { totem: { saiote_aba: swung(82), saiote_placas: swung(36) } },  // on the horse's back, over the raised thigh
  'coxal-e': { totem: kneeJoint(legs(true).thighL, stance.legs.foreL) },
  'coxal-d': { totem: kneeJoint(legs(true).thighR, stance.legs.foreR) },
  'perneira-e': { totem: ankleJoints(legs(true).greaveL) },
  'perneira-d': { totem: ankleJoints(legs(true).greaveR) },
};

/** The forearms at full draw (left and right bracers), the bow forearm rolled so its bracer opens downward. */
const bracers = (a: Archer) => ({ L: aimPose(arr(a.elbowL), arr(a.wristL), a.bracerFront), R: drawHand(a, 1)['bracelete-d'] });
/** The fist round the grip, and the draw hand reaching for the string. */
const gauntlets = (a: Archer) => ({ L: aimPose(arr(a.wristL), arr(a.handL), [0, 1, 0]), R: drawHand(a, 1)['manopla-d'] });
const bowPose = (a: Archer): Pose => ({ p: a.grip.clone(), q: a.bowQ.clone(), s: ONE().multiplyScalar(a.bowScale) });
/** The arrow on the string, its fletching turned off the bow in the detailed model. */
const arrowPose = (a: Archer, detailed: boolean): Pose =>
  ({ p: a.nock.clone(), q: (detailed ? a.arrowQ : a.bowQ).clone(), s: ONE().multiplyScalar(a.bowScale) });
/** Both forms shoot the same arrow from the same bow; the string's middle travels BOW.draw from full draw to its rest. */
const shot = (a: Archer, aimed: THREE.Vector3, hand?: ShotModel['hand']): ShotModel =>
  ({ arrow: 'flecha', bow: 'arco', travel: BOW.draw * a.bowScale, aim: arr(aimed), hand });

/**
 * The draw hand with the string at `pull` (ShotModel.hand): the wrist slides along the arrow, the elbow
 * stays behind it and the forearm and the fist follow, as at full draw.
 */
export function drawHand(a: Archer, pull: number): Record<string, Pose> {
  const shift = a.aim.clone().multiplyScalar(BOW.draw * a.bowScale * (1 - pull));
  const wrist = a.wristR.clone().add(shift);
  const fingers = a.nock.clone().add(shift).addScaledVector(a.aim, 0.05);
  const elbow = elbowFor(a.shoulderR, wrist, a.aim.clone().negate());
  return { 'bracelete-d': aimPose(arr(elbow), arr(wrist), [0, 1, 0]), 'manopla-d': aimPose(arr(wrist), arr(fingers), [0, 1, 0]) };
}

/** The cloth's pieces; `detailed` uses the Blender-sculpted GLB (see detailed.ts). */
export function makeModel(detailed: boolean): ClothModel {
  const g = (name: string, side: 1 | -1, fallback: Build, joints?: JointSets): Build =>
    (detailed ? glbPiece(name, side, fallback, joints) : fallback);
  const L = legs(detailed);
  const [forearms, fists] = [bracers(archer), gauntlets(archer)];
  const pieces: PieceModel[] = [
    ...pair('perneira', (s) => g('perneira', s, (b, o) => buildGreave(b, o, s), JOINTS[s === 1 ? 'perneira-e' : 'perneira-d']), wornL.greave, L.greaveL, L.greaveR, [0.0, -0.2, 0.07], 0),
    ...pair('coxal', (s) => g('coxal', s, (b, o) => buildThigh(b, o, s), JOINTS[s === 1 ? 'coxal-e' : 'coxal-d']), wornL.thigh, L.thighL, L.thighR, [0.03, -0.2, 0.08], 1),
    {
      id: 'cinturao', build: g('cinturao', 1, buildBelt), hotspot: [0, 0, 0.13], order: 2.2,
      poses: { worn: wornHips, object: hips },
      explode: { worn: [0, 0.08, 0.06], object: [0.25, 0.02, 0] },
    },
    {
      id: 'dorsal', build: g('dorsal', 1, buildBack), hotspot: [0, 0.05, -0.15], order: 2,
      poses: { worn: wornTrunk, object: trunk },
      explode: { worn: [0, 0.05, -0.25], object: [-0.35, 0.1, 0] },
    },
    {
      id: 'saiote', build: g('saiote', 1, buildSkirt, JOINTS['saiote']), hotspot: [0, -0.16, 0.14], order: 2.6,
      poses: { worn: clonePose(wornHips), object: clonePose(hips) },
      explode: { worn: [0, -0.16, 0.22], object: [0.25, -0.1, 0] },
    },
    {
      id: 'peitoral', build: g('peitoral', 1, buildChest), hotspot: [0, 0.04, 0.16], order: 3,
      poses: { worn: clonePose(wornTrunk), object: clonePose(trunk) },
      explode: { worn: [0, 0.04, 0.24], object: [0.2, 0.08, 0] },
    },
    ...pair('ombreira', (s) => g('ombreira', s, (b, o) => buildShoulder(b, o, s), JOINTS[s === 1 ? 'ombreira-e' : 'ombreira-d']),
      { L: compose(wornL.shoulder, tipped(1)), R: mirrorPose(compose(wornL.shoulder, tipped(-1)), 'x') },
      upper(compose(P(C.shoulder), tipped(1))), upper(mirrorPose(compose(P(C.shoulder), tipped(-1)), 'x')), [0.06, 0.08, 0], 4),
    ...pair('bracelete', (s) => g('bracelete', s, (b, o) => buildBracer(b, o, s)), bracers(WORN_ARCHER),
      forearms.L, forearms.R, [0.05, -0.12, 0], 5),
    ...pair('manopla', (s) => g('manopla', s, (b, o) => buildGauntlet(b, o, s)), gauntlets(WORN_ARCHER),
      fists.L, fists.R, [0.045, -0.06, 0], 6),
    ...pair('asa', (s) => g('asa', s, (b, o) => buildWing(b, o, s)), wornL.wing, objectWingL, objectWingR, [0.22, 0.02, 0.02], 7,
      { L: { worn: [0.35, 0.1, -0.25], object: [0, 0.3, -0.35] }, R: { worn: [-0.35, 0.1, -0.25], object: [0, 0.3, 0.35] } }),
    {
      id: 'elmo', build: g('elmo', 1, buildHelmet), hotspot: [0, 0.2, 0.1], order: 8,
      poses: { worn: helmetWorn, object: helmetObject },
      explode: { worn: [0, 0.3, 0], object: [0.1, 0.35, 0] },
    },
    {
      id: 'arco', build: g('arco', 1, buildBow), hotspot: [0, 0.3, 0.04], order: 9,
      poses: { worn: bowPose(WORN_ARCHER), object: bowPose(archer) },
      explode: { worn: [0.3, 0.05, 0.4], object: [0.35, 0.1, -0.2] },  // in front of the wing it is drawn across
    },
    {
      id: 'flecha', build: g('flecha', 1, buildArrow), hotspot: [0, 0, 0.62], order: 9.5,
      poses: { worn: arrowPose(WORN_ARCHER, detailed), object: arrowPose(archer, detailed) },
      explode: { worn: [-0.15, 0.32, 0.45], object: [0.2, 0.25, 0.2] },  // above the bow arm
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
  for (const piece of pieces) {
    piece.poses.object = compose(FACING, piece.poses.object);
    if (piece.explode?.object) piece.explode = { ...piece.explode, object: arr(vec(piece.explode.object).applyQuaternion(FACING.q)) };
  }
  return {
    id: 'sagittarius',
    pieces,
    channels: {
      box: { wings: 0, draw: 0, totem: 0, archer: 0 },
      object: { wings: 1, draw: 1, totem: 1, archer: 0 },
      worn: { wings: WORN_WINGS, draw: 1, totem: 0, archer: 1 },
    },
    shots: {
      object: shot(archer, aim.clone().applyQuaternion(FACING.q)),
      worn: shot(WORN_ARCHER, WORN_ARCHER.aim, (pull) => drawHand(WORN_ARCHER, pull)),
    },
    view: {
      box: { target: [0, 0.5, 0], dist: 5.4 },
      object: { target: [0.0, 1.2, 0], dist: 9.2 },
      worn: { target: [0, 1.06, 0], dist: 8.1 },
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
