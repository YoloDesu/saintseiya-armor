// The wearer's skeleton, for the worn cloths' animations. The empty armour stands on an invisible
// body: hips that carry the spine, a chest that carries the arms and the neck, a head on the neck, and
// legs that keep their feet where they are put. A piece rides its bone: the bone's move from its rest
// (a "delta", a rigid world transform) is applied to the piece's rest pose. The joints follow the same
// chain as the reference game models' rigs (Waist, Chest, Neck, Head; Leg1, Leg2, Foot), placed on the
// cloth's own wearer (docs/pipeline-das-armaduras.md, 4.8.2).
import * as THREE from 'three';
import { DEG, type V3 } from './kit/geometry';
import { compose, type Pose } from './pose';

/** The wearer at rest, in the worn form's space (character's left on +x, facing +z), left side only. */
export interface Skeleton {
  /** Where the hips turn: between the hip joints. */
  hips: V3;
  /** Where the spine bends: the small of the back. */
  spine: V3;
  /** Where the head turns: the top of the neck. */
  neck: V3;
  hip: V3;
  knee: V3;
  ankle: V3;
}

/** A bone's move: a turn about its joint (degrees round the world axes at rest, x then y then z) and a shift (m). */
export interface Move {
  turn?: V3;
  shift?: V3;
}

/** What the body does at one moment: the hips carry the spine, the spine the neck; the feet stay planted. */
export interface BodyMoves {
  hips?: Move;
  spine?: Move;
  neck?: Move;
  /**
   * Where each ankle goes from its rest (m), and which way each knee bends when the leg has to shorten:
   * how far forward of the hip-to-ankle line it is pushed (m) before the bones' lengths set the bend.
   * A nearly straight leg bends a lot for a little shortening (1 cm folds the knee about 7 cm out),
   * so the push must outweigh the knee's small offset at rest or the knee folds inward.
   */
  feet?: { L?: V3; R?: V3 };
  knees?: { L?: number; R?: number };
}

/** One leg's joints in the world. */
export interface Leg {
  hip: THREE.Vector3;
  knee: THREE.Vector3;
  ankle: THREE.Vector3;
}

/** The body at one moment: how far each bone has moved from its rest, and where the legs are. */
export interface BodyPose {
  hips: Pose;
  spine: Pose;
  neck: Pose;
  L: Leg;
  R: Leg;
}

const v = (a: V3) => new THREE.Vector3(...a);
const ONE = () => new THREE.Vector3(1, 1, 1);
export const IDENTITY: Pose = { p: new THREE.Vector3(), q: new THREE.Quaternion(), s: ONE() };

/** The rigid move that turns about `pivot` and then shifts. */
function about(pivot: V3, m: Move = {}): Pose {
  const [x, y, z] = m.turn ?? [0, 0, 0];
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(x * DEG, y * DEG, z * DEG, 'XYZ'));
  const P = v(pivot);
  const p = P.clone().sub(P.clone().applyQuaternion(q)).add(v(m.shift ?? [0, 0, 0]));
  return { p, q, s: ONE() };
}

/** A pose carried by a bone's move (the move is rigid; the pose keeps its scale). */
export const carry = (move: Pose, rest: Pose): Pose => compose(move, rest);

/** The same move seen from the other side of the body (mirrored on x). */
export function mirrorMove(m: Move): Move {
  const [x, y, z] = m.turn ?? [0, 0, 0];
  const [a, b, c] = m.shift ?? [0, 0, 0];
  return { turn: [x, -y, -z], shift: [-a, b, c] };
}

export class Rig {
  /** Where each knee sits along its hip-to-ankle line at rest (0..1), and how far off it. */
  private readonly along: number;
  private readonly off: THREE.Vector3;

  constructor(readonly bones: Skeleton) {
    const [hip, knee, ankle] = [v(bones.hip), v(bones.knee), v(bones.ankle)];
    const line = ankle.clone().sub(hip);
    this.along = knee.clone().sub(hip).dot(line) / line.lengthSq();
    this.off = knee.clone().sub(hip.clone().addScaledVector(line, this.along));
  }

  /** The legs and the bones' moves for `m`; at rest (no moves) every joint is where the skeleton has it. */
  pose(m: BodyMoves = {}): BodyPose {
    const b = this.bones;
    const hips = about(b.hips, m.hips);
    const spine = compose(hips, about(b.spine, m.spine));
    const neck = compose(spine, about(b.neck, m.neck));
    const leg = (side: 1 | -1): Leg => {
      const at = (a: V3) => v([a[0] * side, a[1], a[2]]);
      const hip = at(b.hip).applyQuaternion(hips.q).add(hips.p);
      const ankle = at(b.ankle).add(v((side === 1 ? m.feet?.L : m.feet?.R) ?? [0, 0, 0]));
      const off = this.off.clone().setX(this.off.x * side);
      const forward = new THREE.Vector3(0, 0, (side === 1 ? m.knees?.L : m.knees?.R) ?? 0);
      // the knee keeps its place along the line and its offset from it, and comes forward as it bends;
      // the thigh and the shin keep their lengths
      const knee = hip.clone().lerp(ankle, this.along).add(off).add(forward);
      const [l1, l2] = [at(b.knee).distanceTo(at(b.hip)), at(b.ankle).distanceTo(at(b.knee))];
      return { hip, ankle, knee: twoBone(hip, ankle, l1, l2, knee) };
    };
    return { hips, spine, neck, L: leg(1), R: leg(-1) };
  }
}

/**
 * Two-bone reach from `a` toward `c` with bone lengths `l1` and `l2`: the middle joint on the side of
 * the line that `hint` lies on (a knee or an elbow). When `hint` already keeps both lengths it is returned.
 */
export function twoBone(a: THREE.Vector3, c: THREE.Vector3, l1: number, l2: number, hint: THREE.Vector3): THREE.Vector3 {
  const d = c.clone().sub(a);
  const len = Math.min(d.length(), l1 + l2 - 1e-6);
  const u = d.normalize();
  const cos = THREE.MathUtils.clamp((l1 * l1 + len * len - l2 * l2) / (2 * l1 * len), -1, 1);
  const side = hint.clone().sub(a);
  side.addScaledVector(u, -side.dot(u));
  if (side.lengthSq() < 1e-12) side.set(0, 0, 1).addScaledVector(u, -u.z);
  side.normalize();
  return a.clone().addScaledVector(u, l1 * cos).addScaledVector(side, l1 * Math.sqrt(1 - cos * cos));
}

/** Eases `k` (0..1) in and out. */
export const smoothstep = (k: number) => {
  const t = THREE.MathUtils.clamp(k, 0, 1);
  return t * t * (3 - 2 * t);
};
