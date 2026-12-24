// Sagittarius Gold Cloth: where each piece sits as the worn cloth (an empty armour on an
// invisible wearer facing +z) and as the object form (the centaur archer facing +x), and how the
// worn cloth takes up its bow to shoot.
import * as THREE from 'three';
import type { V3 } from '../../../three/kit/geometry';
import { DEG, sagittariusGlyph } from '../../../three/kit/geometry';
import type { ClothModel, JointPose, PieceModel, ShotFrame, ShotModel } from '../../../three/model';
import { P, aimPose, basisPose, basisQuatYZ, clonePose, compose, mirrorPose, type Pose } from '../../../three/pose';
import { type BodyMoves, type Leg, Rig, carry } from '../../../three/rig';
import { type JointSets, WORN_WINGS, glbBoxParts, glbPiece, loadDetailed, pickModelUrl } from './detailed';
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
  elbow: [0.275, 1.292, 0],
  wrist: [0.33, 1.04, 0.035],
  hand: [0.352, 0.865, 0.055],
  hip: [0.095, 1.091, 0],
  knee: [0.085, 0.624, -0.019],
  ankle: [0.0825, 0.0845, -0.024],
  wing: [0.063, 1.476, -0.17],
} satisfies Record<string, V3>;
/** The torso's plates are modelled at the centaur's size (see C); the wearer's are this much smaller. */
const FIT = 0.84;

const wornL = {
  shoulder: P(B.shoulder, [0, 0, 0], FIT),
  bracer: aimPose(B.elbow, B.wrist),
  gauntlet: aimPose(B.wrist, B.hand),
  // slimmer across and deeper than the plates were drawn, as the game model's legs (docs 4.6.3)
  thigh: aimPose(B.hip, B.knee, [0, 0, 1], [0.92, 1.08, 1.1]),
  greave: aimPose(B.knee, B.ankle, [0, 0, 1], [0.95, 1.28, 1.12]),
  // flat against the back and a little smaller, as on the game model (docs 4.6.3)
  wing: basisPose(B.wing, [1, 0, -0.08], [0, 1, 0], 0.85),
};
const wornTrunk = P(B.chest, [0, 0, 0], [FIT, 0.9, FIT]);
const wornHips = P([0, B.waist[1] - 0.005, 0], [0, 0, 0], [0.79, 0.83, 0.82]);
/** At rest the bow hangs in the left hand and the arrow in the right. */
const wornBow: Pose = { p: new THREE.Vector3(0.397, 0.835, 0.07), q: basisQuatYZ([0, 1, 0], [1, 0, 0]), s: new THREE.Vector3(1, 1, 1) };
const wornArrow: Pose = { p: new THREE.Vector3(-0.367, 1.155, 0.075), q: basisQuatYZ([0, 0, 1], [0, -1, 0]), s: new THREE.Vector3(1, 1, 1) };
/**
 * The wearer's skeleton for the worn cloth's animations (three/rig.ts): the hips turn between the hip
 * joints, the spine bends at the small of the back and the head turns on the top of the neck, at the
 * heights of the game model's Waist, Stomach and Neck bones scaled to this wearer.
 */
export const RIG = new Rig({ hips: [0, B.hip[1], -0.01], spine: [0, 1.2, -0.03], neck: [0, 1.66, -0.01], hip: B.hip, knee: B.knee, ankle: B.ankle });

// ---------- object: the centaur archer, facing +x ----------
// The stance (turn and lean of the waist, aim, leg joints) lives in stance.json, which
// tools/blender/sagittarius/frame.py also reads to build the horse's chassis and the arms on the
// same joints. Everything here has the horse facing +x; FACING turns the whole totem at the end.
const vec = (a: V3) => new THREE.Vector3(...a);
const arr = (v: THREE.Vector3): V3 => [v.x, v.y, v.z];
const WAIST = vec(stance.waist as V3);
const UP = vec([0, 1, 0]);
const ONE = () => vec([1, 1, 1]);
const clamp01 = (k: number) => THREE.MathUtils.clamp(k, 0, 1);
const mixDir = (a: THREE.Vector3, b: THREE.Vector3, k: number) => a.clone().lerp(b, k).normalize();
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

// ---------- worn: the empty armour at full draw, when it shoots ----------
/**
 * The worn cloth stands at rest with the bow down; the shot (wornShot) takes it to full draw. It
 * shoots to its left (+x) with its chest to the front: side-on to the target like any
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
/** The helmet sits on the head as it is. */
const helmetWorn = P(B.head);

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

/** A left piece and its mirror; `worn` is the left piece's worn pose, mirrored for the right one. */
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
 * clear their neighbours (stance_check.py); `ease` holds a roll back until late in the raise (w ** ease).
 */
type Plate = { share: number; roll: number; out: number; ease?: number };
type Raised = Record<'left' | 'right', { turn: V3; rise: number; cap: Plate; band: Plate }>;
const RAISED: Raised = {
  left: { turn: [-3, 0, 0], rise: 0.02, cap: { share: 0.8, roll: 144, out: 0.02 }, band: { share: 1, roll: 0, out: 0 } },
  right: { turn: [0, 5, 5], rise: 0, cap: { share: 0.9, roll: -36, out: 0.01 }, band: { share: 1, roll: -82, out: 0 } },
};
/**
 * The worn archer's own tune, for the shot (wornShot): the worn chest is narrower than the centaur's and
 * the hooded pauldrons reach further down its back (tuned with qa_crossings.py at every shot moment).
 */
const WORN_RAISED: Raised = {
  left: { turn: [0, 0, 0], rise: 0.012, cap: { share: 0.6, roll: 144, out: 0.02 }, band: { share: 1, roll: 0, out: 0 } },
  // pitching the draw-side pauldron would sink its rear lip into the back plate, so the shoulder rises,
  // rolls its outer end up and turns back a little; its cap then clears the chest unrolled, and the band
  // rolls only once the elbow nears the bracer
  right: {
    turn: [0, 10, 20], rise: 0.02,
    cap: { share: 0.9, roll: 0, out: 0.035 },
    band: { share: 1, roll: -100, out: 0.01, ease: 2 },
  },
};
const STRAP: V3 = [-0.115, 0.075, 0];
const raisedOn = (side: 1 | -1, raised: Raised = RAISED) => (side === 1 ? raised.left : raised.right);
/** The pauldron `k` of the way from its rest to where the raised arm tips it. */
const tipped = (side: 1 | -1, k = 1, raised: Raised = RAISED): Pose => {
  const { turn: [x, y, z], rise } = raisedOn(side, raised);
  const about = compose(P([STRAP[0], STRAP[1] + rise * k, STRAP[2]], [0, y * k, 0]), compose(P([0, 0, 0], [0, 0, z * k]), P([0, 0, 0], [x * k, 0, 0])));
  return compose(about, P(arr(vec(STRAP).negate())));
};

/** How much further out along the arm the plates stand while the arm passes between its rest and full draw (m). */
const PASSING = 0.03;
/** The worn upper arm hanging at rest (B), on the unmirrored left side. */
const RESTING_ARM = vec(B.elbow).sub(vec(B.shoulder)).normalize();

/**
 * The plates under the pauldron for a raised upper arm (`arm`, from the shoulder to the elbow), in the
 * pauldron's own unmirrored space, on a chest turned by `chest` (the pauldron sits on it, tipped by `w`).
 * The plates follow the arm; how far the pauldron tips and how far they roll to clear their neighbours
 * (RAISED, tuned at full draw) go with `w`, from the worn rest (0) to full draw (1), and how far they
 * stand out along the arm with `lift`, which comes as soon as the arm leaves its rest.
 */
function shoulderJoints(
  side: 1 | -1, upperArm: THREE.Vector3, chest: THREE.Quaternion, raised: Raised = RAISED, w = 1, lift = w,
): Record<string, JointPose> {
  const hanging = vec([0.1, -0.28, 0]).normalize();  // the arm the plates are modelled round (classic.py)
  const from = w >= 1 ? hanging : mixDir(RESTING_ARM, hanging, w);
  const arm = upperArm.clone().applyQuaternion(chest.clone().invert()).normalize();
  arm.x *= side;
  const { q, p } = tipped(side, w, raised);
  const back: Pose = { p: p.clone().negate().applyQuaternion(q.clone().invert()), q: q.clone().invert(), s: ONE() };
  const { cap, band } = raisedOn(side, raised);
  const on = ({ share, roll, out, ease = 1 }: Plate): JointPose => compose(back, {
    p: arm.clone().multiplyScalar((out + PASSING * (1 - w)) * lift),
    q: new THREE.Quaternion().setFromAxisAngle(arm, roll * w ** ease * DEG)
      .multiply(new THREE.Quaternion().slerp(new THREE.Quaternion().setFromUnitVectors(from, arm), share)),
    s: ONE(),
  });
  return { ombreira_calota: on(cap), ombreira_lames: on(band) };
}
/** A skirt plate swung `deg` away from the body on its hinge (torso.py SKIRT_HINGES). */
const swung = (deg: number): JointPose => P([0, 0, 0], [-deg, 0, 0]);

/** The boot stands flat under a greave that leans, and the anklet between them takes half of the turn. */
function ankleJoints(pose: Pose, from = 0): Record<string, JointPose> {
  const turn = ankleTurn(pose) - from;
  return { perneira_sapata: P([0, 0, 0], [turn, 0, 0]), perneira_tornozeleira: P([0, 0, 0], [turn / 2, 0, 0]) };
}
/** How far the boot turns back (degrees) to stand level under a greave posed so. */
function ankleTurn({ q, s }: Pose): number {
  const level = vec([0, 0, 1]).applyQuaternion(q).setY(0).applyQuaternion(q.clone().invert()).divide(s);
  return Math.atan2(-level.y, level.z) / DEG;
}

/**
 * The kneecap stands halfway between the thigh guard and the lower leg that folds under it. The plates it
 * has to clear on a straight leg turn away as the leg bends, so it comes in against the hinge.
 */
function kneeJoint(thigh: Pose, { knee, ankle }: { knee: number[]; ankle: number[] }, from = 0): Record<string, JointPose> {
  const bend = kneeBend(thigh, knee, ankle);
  return { coxal_joelho: compose(P([0, 0, 0], [(bend - from) / DEG / 2, 0, 0]), P([0, 0, -stance.kneeTuck * (Math.sin(bend) - Math.sin(from))])) };
}
/** How far the lower leg folds back under a thigh posed so (radians). */
function kneeBend({ q, s }: Pose, knee: number[], ankle: number[]): number {
  const shank = vec(ankle as V3).sub(vec(knee as V3)).applyQuaternion(q.clone().invert()).divide(s);
  return Math.atan2(-shank.z, -shank.y);
}

/** The articulated children of the pieces in the object form, by piece id, channel and node name. */
export const JOINTS: Record<string, JointSets> = {
  'ombreira-e': { totem: shoulderJoints(1, elbowL.clone().sub(shoulderL), trunk.q) },
  'ombreira-d': { totem: shoulderJoints(-1, elbowR.clone().sub(shoulderR), trunk.q) },
  saiote: { totem: { saiote_aba: swung(82), saiote_placas: swung(48) } },  // on the horse's back, over the raised thigh
  'coxal-e': { totem: kneeJoint(legs(true).thighL, stance.legs.foreL) },
  'coxal-d': { totem: kneeJoint(legs(true).thighR, stance.legs.foreR) },
  'perneira-e': { totem: ankleJoints(legs(true).greaveL) },
  'perneira-d': { totem: ankleJoints(legs(true).greaveR) },
};

/** The fingers on the string, a little ahead of the nock. */
const fingersOf = (a: Archer) => a.nock.clone().addScaledVector(a.aim, 0.05);
/** The forearms at full draw (left and right bracers), the bow forearm rolled so its bracer opens downward. */
const bracers = (a: Archer) => ({ L: aimPose(arr(a.elbowL), arr(a.wristL), a.bracerFront), R: aimPose(arr(a.elbowR), arr(a.wristR), [0, 1, 0]) });
/** The fist round the grip, and the draw hand hooked on the string. */
const gauntlets = (a: Archer) => ({ L: aimPose(arr(a.wristL), arr(a.handL), [0, 1, 0]), R: aimPose(arr(a.wristR), arr(fingersOf(a)), [0, 1, 0]) });
const bowPose = (a: Archer): Pose => ({ p: a.grip.clone(), q: a.bowQ.clone(), s: ONE().multiplyScalar(a.bowScale) });
/** The arrow on the string at `nock`, its fletching turned off the bow in the detailed model. */
const arrowPose = (a: Archer, detailed: boolean, nockAt = a.nock): Pose =>
  ({ p: nockAt.clone(), q: (detailed ? a.arrowQ : a.bowQ).clone(), s: ONE().multiplyScalar(a.bowScale) });
/** Both forms shoot the same arrow from the same bow; the string's middle travels BOW.draw from full draw to its rest. */
const shot = (a: Archer, aimed: THREE.Vector3): ShotModel =>
  ({ arrow: 'flecha', bow: 'arco', travel: BOW.draw * a.bowScale, aim: arr(aimed) });

// ---------- worn: the shot ----------
/**
 * Where the bow is held while the arrow is nocked, from its place at full draw (m): drawn in toward the
 * chest, lower and a little forward. With the bow arm outstretched the draw hand could not reach the
 * slack string without crossing the whole body, so the arrow is nocked with the bow held in, and the bow
 * arm pushes it out and up to the aim as the other hand draws, as archers do.
 */
export const NOCKING = WORN_ARCHER.aim.clone().multiplyScalar(-0.45).addScaledVector(UP, -0.25).add(vec([0, 0, 0.12]));
/** Which way the bow elbow bends: back and down, as in WORN_ARCHER. */
const BOW_POLE = vec([0, -0.6, -1]);
const mixPose = (a: Pose, b: Pose, k: number): Pose => ({ p: a.p.clone().lerp(b.p, k), q: a.q.clone().slerp(b.q, k), s: a.s.clone().lerp(b.s, k) });
/** `child` in the frame of an unscaled `parent` (compose() puts it back). */
const relativeTo = (parent: Pose, child: Pose): Pose => {
  const inv = parent.q.clone().invert();
  return { p: child.p.clone().sub(parent.p).applyQuaternion(inv), q: inv.multiply(child.q), s: child.s.clone() };
};

/** Where one arm is going: its elbow and wrist, where the hand points and how the bracer and the glove are rolled. */
interface ArmAim {
  elbow: THREE.Vector3;
  wrist: THREE.Vector3;
  hand: THREE.Vector3;
  bracer: THREE.Vector3;
  glove: THREE.Vector3;
}

/** The arms hanging at rest (B). They were drawn by eye, their bones a few millimetres off UPPER_ARM and FOREARM. */
function restArm(side: 1 | -1): ArmAim & { shoulder: THREE.Vector3 } {
  const at = (a: V3) => vec([a[0] * side, a[1], a[2]]);
  const wrist = at(B.wrist);
  return { shoulder: at(B.shoulder), elbow: at(B.elbow), wrist, hand: at(B.hand).sub(wrist).normalize(), bracer: vec([0, 0, 1]), glove: vec([0, 0, 1]) };
}
const REST_ARMS = { L: restArm(1), R: restArm(-1) };

/** Both arms with the arrow on the string: the bow arm at `reach`, the draw hand at `pull`. */
function drawnArms(pull: number, reach: number) {
  const a = WORN_ARCHER;
  const held = NOCKING.clone().multiplyScalar(1 - reach);
  const grip = a.grip.clone().add(held);
  const shift = a.aim.clone().multiplyScalar(BOW.draw * a.bowScale * (1 - pull)).add(held);
  const wristL = grip.clone().addScaledVector(grip.clone().sub(a.shoulderL).normalize(), -0.07);
  const elbowL = elbowFor(a.shoulderL, wristL, BOW_POLE);
  const wristR = a.wristR.clone().add(shift);
  const nock = a.nock.clone().add(shift);
  const L: ArmAim = { elbow: elbowL, wrist: wristL, hand: wristL.clone().sub(elbowL).normalize(), bracer: vec(a.bracerFront), glove: UP };
  // the draw hand bends back at the wrist only as the arm comes round behind the arrow
  const elbowR = elbowFor(a.shoulderR, wristR, a.aim.clone().negate());
  const R: ArmAim = {
    elbow: elbowR, wrist: wristR, bracer: UP, glove: UP,
    hand: mixDir(wristR.clone().sub(elbowR).normalize(), fingersOf(a).add(shift).sub(wristR).normalize(), 0.5 + 0.5 * reach),
  };
  return { grip, nock, L, R };
}

/** The unit direction `k` of the way from `a` to `b` on the shortest arc. */
const turnDir = (a: THREE.Vector3, b: THREE.Vector3, k: number) =>
  a.clone().applyQuaternion(new THREE.Quaternion().slerp(new THREE.Quaternion().setFromUnitVectors(a, b), k));
/** The same by way of a waypoint pulled toward `bias` (a quadratic arc on the sphere). */
const arcDir = (a: THREE.Vector3, b: THREE.Vector3, bias: THREE.Vector3, k: number) => {
  const mid = a.clone().add(b).normalize().add(bias).normalize();
  return turnDir(turnDir(a, mid, k), turnDir(mid, b, k), k);
};

/**
 * An arm `k` of the way from its rest to `to`, turned at the shoulder and at the elbow as a body moves
 * rather than slid along a line: the upper arm and the forearm swing by way of `bias` (the forearm in
 * front of the body, so the hand clears it), each keeping its length.
 */
function armBetween(side: 1 | -1, to: ArmAim, k: number, bias: { upper: V3; fore: V3 }) {
  const rest = side === 1 ? REST_ARMS.L : REST_ARMS.R;
  const { shoulder } = rest;
  const upper = [rest.elbow.clone().sub(shoulder), to.elbow.clone().sub(shoulder)];
  const fore = [rest.wrist.clone().sub(rest.elbow), to.wrist.clone().sub(to.elbow)];
  const len = (v: THREE.Vector3[]) => THREE.MathUtils.lerp(v[0].length(), v[1].length(), k);
  const dir = (v: THREE.Vector3[], b: V3) => arcDir(v[0].clone().normalize(), v[1].clone().normalize(), vec(b), k);
  const elbow = shoulder.clone().addScaledVector(dir(upper, bias.upper), len(upper));
  const wrist = elbow.clone().addScaledVector(dir(fore, bias.fore), len(fore));
  return {
    elbow, wrist, shoulder,
    bracer: aimPose(arr(elbow), arr(wrist), arr(mixDir(rest.bracer, to.bracer, k))),
    glove: aimPose(arr(wrist), arr(wrist.clone().add(arcDir(rest.hand, to.hand, vec(bias.fore), k))), arr(mixDir(rest.glove, to.glove, k))),
  };
}

/**
 * The arms through the shot, in the frame of the chest at rest: from the rest, the bow comes up in the
 * left fist, the right hand carries the arrow to the string and the head turns to the target (`ready`);
 * then the bow arm pushes out (`reach`) as the draw hand pulls the string to the jaw (`pull`). The bow
 * rides the left fist and the arrow the right hand, and the plates of the pauldrons follow the arms.
 */
export function wornArms(detailed: boolean): NonNullable<ShotModel['stance']> {
  const a = WORN_ARCHER;
  const gloveAt = (arm: ArmAim) => aimPose(arr(arm.wrist), arr(arm.wrist.clone().add(arm.hand)), arr(arm.glove));
  const arrowRest = relativeTo(mirrorPose(wornL.gauntlet, 'x'), wornArrow);
  const bowRest = wornBow.p.clone().sub(vec(B.wrist));
  // how far each upper arm has come from its rest toward its direction at full draw (0..1)
  const drawn = { L: a.elbowL.clone().sub(a.shoulderL).normalize(), R: a.elbowR.clone().sub(a.shoulderR).normalize() };
  // (full by the last fifth of the way), and how far it has left its rest (full by 40°)
  const smooth = (k: number) => k * k * (3 - 2 * k);
  const toward = (side: 1 | -1, arm: ReturnType<typeof armBetween>) => {
    const [full, rest] = side === 1 ? [drawn.L, RESTING_ARM] : [drawn.R, vec([-RESTING_ARM.x, RESTING_ARM.y, RESTING_ARM.z])];
    const u = arm.elbow.clone().sub(arm.shoulder).normalize();
    return { w: smooth(clamp01((1 - u.angleTo(full) / rest.angleTo(full)) / 0.8)), lift: smooth(clamp01(u.angleTo(rest) / (40 * DEG))) };
  };
  return (ready, pull, reach): ShotFrame => {
    const k = clamp01(ready);
    const to = drawnArms(pull, clamp01(reach));
    const L = armBetween(1, to.L, k, { upper: [0, 0, 0.3], fore: [0, 0, 0.6] });
    const R = armBetween(-1, to.R, k, { upper: [0, 0, 0.3], fore: [0, 0.2, 1] });
    const [wL, wR] = [toward(1, L), toward(-1, R)];
    // the arrow goes from the hip to the string in the hand, and lies along the aim once on it
    const arrowNocked = relativeTo(gloveAt(to.R), arrowPose(a, detailed, to.nock));
    return {
      poses: {
        elmo: { p: vec(B.head), q: new THREE.Quaternion().slerp(a.helmetQ, k), s: ONE() },
        'ombreira-e': compose(wornL.shoulder, tipped(1, wL.w, WORN_RAISED)),
        'ombreira-d': mirrorPose(compose(wornL.shoulder, tipped(-1, wR.w, WORN_RAISED)), 'x'),
        'bracelete-e': L.bracer,
        'manopla-e': L.glove,
        'bracelete-d': R.bracer,
        'manopla-d': R.glove,
        arco: {
          p: L.wrist.clone().add(bowRest.clone().lerp(to.grip.clone().sub(to.L.wrist), k)),  // riding the fist
          q: wornBow.q.clone().slerp(a.bowQ, k),
          s: wornBow.s.clone().lerp(ONE().multiplyScalar(a.bowScale), k),
        },
        flecha: compose(R.glove, mixPose(arrowRest, arrowNocked, k)),
      },
      joints: {
        'ombreira-e': shoulderJoints(1, L.elbow.clone().sub(L.shoulder), new THREE.Quaternion(), WORN_RAISED, wL.w, wL.lift),
        'ombreira-d': shoulderJoints(-1, R.elbow.clone().sub(R.shoulder), new THREE.Quaternion(), WORN_RAISED, wR.w, wR.lift),
      },
    };
  };
}

/**
 * How the whole body takes part in the shot (three/rig.ts), on top of the arms (wornArms). As it takes up
 * the bow (`ready`) the archer steps its front foot toward the target, settles its weight between the
 * feet with the knees soft, and opens its hips to the target while the chest stays square; at full draw
 * the shoulders turn a little further into the draw. After the release (`pull` past the hold) it gives
 * back from the bow and the wings flare out on the burst of cosmo, folding again as the bow comes down.
 * Degrees and metres.
 */
export const SHOT_BODY = {
  step: 0.11, shift: 0.035, settle: 0.004, knees: 0.1, hips: 5, draw: 2.5, recoil: 1.5,
  /** The wings' turn round their root (about y, then z) and how much further the feathers fan out. */
  flare: [0, 10, 12] as V3, fan: 0,
};
/** The pull at which the string is let go and the follow-through's reach (armor-viewer.ts SHOT.set, followPull). */
const HELD = 1.03;
const FOLLOW = 0.13;

/** The body's bones for a moment of the shot, and how far the wings flare (0..1). */
export function shotBody(ready: number, pull: number): { moves: BodyMoves; flare: number } {
  const k = clamp01(ready);
  const drawn = clamp01(pull);
  const after = clamp01((pull - HELD) / FOLLOW);
  const turn = SHOT_BODY.hips * k + SHOT_BODY.draw * drawn;
  return {
    moves: {
      hips: { turn: [0, SHOT_BODY.hips * k, 0], shift: [SHOT_BODY.shift * k, -SHOT_BODY.settle * k, 0] },
      spine: { turn: [0, -turn, SHOT_BODY.recoil * after * k] },
      // the head keeps its way: the helmet's own turn (wornArms) aims the face
      neck: { turn: [0, turn, -SHOT_BODY.recoil * after * k] },
      feet: { L: [SHOT_BODY.step * k, 0, 0] },
      knees: { L: SHOT_BODY.knees * k, R: SHOT_BODY.knees * k },
    },
    flare: after * k,
  };
}

/** The thigh guard and the greave on one leg, as wornL places them at rest. */
function legPieces(side: 1 | -1, leg: Leg, front: THREE.Vector3) {
  const left = (p: THREE.Vector3): V3 => [p.x * side, p.y, p.z];
  const f = left(front);
  const pose = (from: THREE.Vector3, to: THREE.Vector3, s: THREE.Vector3) => {
    const pz = aimPose(left(from), left(to), f, [s.x, s.y, s.z]);
    return side === 1 ? pz : mirrorPose(pz, 'x');
  };
  return { thigh: pose(leg.hip, leg.knee, wornL.thigh.s), greave: pose(leg.knee, leg.ankle, wornL.greave.s) };
}

const wornWing = (side: 1 | -1, flare: number): Pose => {
  const [x, y, z] = SHOT_BODY.flare.map((d) => d * flare);
  const turn = compose(P(B.wing), compose(P([0, 0, 0], [x, y, z]), P(arr(vec(B.wing).negate()))));
  const pz = compose(turn, wornL.wing);
  return side === 1 ? pz : mirrorPose(pz, 'x');
};

/**
 * The worn cloth through its shot (ShotModel.stance): the arms of wornArms, carried by the chest, and the
 * body of shotBody. The trunk and everything the arms hold ride the spine, the helmet the neck, the belt
 * and the skirt the hips; the legs reach from the hips to the planted feet with the boots kept level; the
 * wings ride the spine and flare round their roots, and their feathers fan out (channels.wings).
 */
export function wornShot(detailed: boolean): NonNullable<ShotModel['stance']> {
  const arms = wornArms(detailed);
  const turnAtRest = { L: ankleTurn(wornL.greave), R: ankleTurn(mirrorPose(wornL.greave, 'x')) };
  const bentAtRest = kneeBend(wornL.thigh, B.knee, B.ankle);
  const knee = (thigh: Pose, leg: Leg) => kneeJoint(thigh, { knee: arr(leg.knee), ankle: arr(leg.ankle) }, bentAtRest);
  return (ready, pull, reach): ShotFrame => {
    const frame = arms(ready, pull, reach);
    const { moves, flare } = shotBody(ready, pull);
    const body = RIG.pose(moves);
    const poses: Record<string, Pose> = {};
    for (const [id, pose] of Object.entries(frame.poses)) poses[id] = carry(id === 'elmo' ? body.neck : body.spine, pose);
    poses['peitoral'] = carry(body.spine, wornTrunk);
    poses['dorsal'] = carry(body.spine, wornTrunk);
    poses['cinturao'] = carry(body.hips, wornHips);
    poses['saiote'] = carry(body.hips, wornHips);
    poses['asa-e'] = carry(body.spine, wornWing(1, flare));
    poses['asa-d'] = carry(body.spine, wornWing(-1, flare));
    const front = vec([0, 0, 1]).applyQuaternion(body.hips.q);
    const L = legPieces(1, body.L, front);
    const R = legPieces(-1, body.R, front);
    Object.assign(poses, { 'coxal-e': L.thigh, 'perneira-e': L.greave, 'coxal-d': R.thigh, 'perneira-d': R.greave });
    return {
      poses,
      joints: {
        ...frame.joints,
        'perneira-e': ankleJoints(L.greave, turnAtRest.L), 'perneira-d': ankleJoints(R.greave, turnAtRest.R),
        'coxal-e': knee(L.thigh, body.L), 'coxal-d': knee(R.thigh, body.R),
      },
      channels: { wings: WORN_WINGS + SHOT_BODY.fan * flare },
    };
  };
}

/** The worn shot; the arrow flies along the line it lies on at full draw, where the body has turned it. */
function wornShotModel(detailed: boolean): ShotModel {
  const stanceAt = wornShot(detailed);
  const aimed = vec([0, 0, 1]).applyQuaternion(stanceAt(1, 1, 1).poses['flecha'].q);
  return { ...shot(WORN_ARCHER, aimed), stance: stanceAt };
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
    ...pair('ombreira', (s) => g('ombreira', s, (b, o) => buildShoulder(b, o, s), JOINTS[s === 1 ? 'ombreira-e' : 'ombreira-d']), wornL.shoulder,
      upper(compose(P(C.shoulder), tipped(1))), upper(mirrorPose(compose(P(C.shoulder), tipped(-1)), 'x')), [0.06, 0.08, 0], 4),
    ...pair('bracelete', (s) => g('bracelete', s, (b, o) => buildBracer(b, o, s)), wornL.bracer,
      forearms.L, forearms.R, [0.05, -0.12, 0], 5),
    ...pair('manopla', (s) => g('manopla', s, (b, o) => buildGauntlet(b, o, s)), wornL.gauntlet,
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
      poses: { worn: clonePose(wornBow), object: bowPose(archer) },
      explode: { worn: [0.3, 0, 0.1], object: [0.35, 0.1, -0.2] },
    },
    {
      id: 'flecha', build: g('flecha', 1, buildArrow), hotspot: [0, 0, 0.62], order: 9.5,
      poses: { worn: clonePose(wornArrow), object: arrowPose(archer, detailed) },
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
  for (const piece of pieces) {
    piece.poses.object = compose(FACING, piece.poses.object);
    if (piece.explode?.object) piece.explode = { ...piece.explode, object: arr(vec(piece.explode.object).applyQuaternion(FACING.q)) };
  }
  return {
    id: 'sagittarius',
    pieces,
    channels: {
      box: { wings: 0, draw: 0, totem: 0 },
      object: { wings: 1, draw: 1, totem: 1 },
      worn: { wings: WORN_WINGS, draw: 0, totem: 0 },
    },
    shots: {
      object: shot(archer, aim.clone().applyQuaternion(FACING.q)),
      worn: wornShotModel(detailed),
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
