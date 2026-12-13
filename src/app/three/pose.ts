// Poses (where a piece sits in a form) and the arcing flight between two poses.
import * as THREE from 'three';
import { DEG, type V3 } from './kit/geometry';

export interface Pose {
  p: THREE.Vector3;
  q: THREE.Quaternion;
  s: THREE.Vector3;
  hidden?: boolean;
}

const v = (a: V3) => new THREE.Vector3(...a);
const scaleOf = (s: number | V3) => (typeof s === 'number' ? new THREE.Vector3(s, s, s) : v(s));

export function P(p: V3, rDeg: V3 = [0, 0, 0], s: number | V3 = 1): Pose {
  return {
    p: v(p),
    q: new THREE.Quaternion().setFromEuler(new THREE.Euler(rDeg[0] * DEG, rDeg[1] * DEG, rDeg[2] * DEG)),
    s: scaleOf(s),
  };
}

export function clonePose(a: Pose): Pose {
  return { p: a.p.clone(), q: a.q.clone(), s: a.s.clone(), hidden: a.hidden };
}

/** Rotation whose local axes x and y point to the given world directions (y re-orthogonalised). */
export function basisQuat(x: V3 | THREE.Vector3, yHint: V3 | THREE.Vector3): THREE.Quaternion {
  const X = (Array.isArray(x) ? v(x) : x.clone()).normalize();
  const Yh = Array.isArray(yHint) ? v(yHint) : yHint.clone();
  const Y = Yh.sub(X.clone().multiplyScalar(Yh.dot(X))).normalize();
  const Z = new THREE.Vector3().crossVectors(X, Y);
  return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, Y, Z));
}

/** Rotation whose local y and z point to the given world directions (z re-orthogonalised). */
export function basisQuatYZ(y: V3 | THREE.Vector3, zHint: V3 | THREE.Vector3): THREE.Quaternion {
  const Y = (Array.isArray(y) ? v(y) : y.clone()).normalize();
  const Zh = Array.isArray(zHint) ? v(zHint) : zHint.clone();
  const Z = Zh.sub(Y.clone().multiplyScalar(Zh.dot(Y))).normalize();
  const X = new THREE.Vector3().crossVectors(Y, Z);
  return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, Y, Z));
}

export function basisPose(p: V3, x: V3, yHint: V3, s: number | V3 = 1): Pose {
  return { p: v(p), q: basisQuat(x, yHint), s: scaleOf(s) };
}

/**
 * Pose with its origin at `from` and local -y running toward `to` (limbs are modelled hanging
 * down). `front` is the world direction the piece's local +z should face as closely as possible.
 */
export function aimPose(from: V3, to: V3, front: V3 = [0, 0, 1], s: number | V3 = 1): Pose {
  const down = v(to).sub(v(from)).normalize();
  const Y = down.clone().negate();
  return { p: v(from), q: basisQuatYZ(Y, front), s: scaleOf(s) };
}

/** Places a pose given in a parent frame into world space. */
export function compose(parent: Pose, child: Pose): Pose {
  return {
    p: child.p.clone().multiply(parent.s).applyQuaternion(parent.q).add(parent.p),
    q: parent.q.clone().multiply(child.q),
    s: child.s.clone().multiply(parent.s),
    hidden: child.hidden,
  };
}

/**
 * Mirror of a left-side pose for the right-side twin. Right pieces are the left geometry
 * mirrored on their local x, so R' = M_world · R · M_local stays a proper rotation.
 */
export function mirrorPose(a: Pose, plane: 'x' | 'z' = 'x'): Pose {
  const Mw = plane === 'x' ? new THREE.Matrix4().makeScale(-1, 1, 1) : new THREE.Matrix4().makeScale(1, 1, -1);
  const Ml = new THREE.Matrix4().makeScale(-1, 1, 1);
  const R = new THREE.Matrix4().makeRotationFromQuaternion(a.q);
  const out = Mw.clone().multiply(R).multiply(Ml);
  const p = a.p.clone();
  if (plane === 'x') p.x = -p.x;
  else p.z = -p.z;
  return { p, q: new THREE.Quaternion().setFromRotationMatrix(out), s: a.s.clone(), hidden: a.hidden };
}

// ---------- flights ----------

export interface Flight {
  from: Pose;
  to: Pose;
  fromOff: THREE.Vector3;
  toOff: THREE.Vector3;
  c1: THREE.Vector3;
  c2: THREE.Vector3;
  delay: number;
  dur: number;
  spin: number;
  landed: boolean;
}

export const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
export const easeOut = (t: number) => 1 - Math.pow(1 - t, 3);

const UP = new THREE.Vector3(0, 1, 0);
const tq = new THREE.Quaternion();

/** Progress of a flight at time t (seconds since the transition started), 0..1. */
export function flightProgress(f: Flight, t: number): number {
  return f.dur <= 0 ? 1 : Math.min(1, Math.max(0, (t - f.delay) / f.dur));
}

/** Writes the interpolated pose and explode offset of a flight at progress k. */
export function evalFlight(f: Flight, k: number, out: Pose, off: THREE.Vector3) {
  const e = easeInOut(k);
  const u = 1 - e;
  // cubic bezier
  out.p.set(0, 0, 0)
    .addScaledVector(f.from.p, u * u * u)
    .addScaledVector(f.c1, 3 * u * u * e)
    .addScaledVector(f.c2, 3 * u * e * e)
    .addScaledVector(f.to.p, e * e * e);
  out.q.slerpQuaternions(f.from.q, f.to.q, e);
  if (f.spin) out.q.premultiply(tq.setFromAxisAngle(UP, Math.sin(Math.PI * e) * f.spin));
  const g = f.from.s.x < f.to.s.x ? easeOut(k) : e;
  out.s.lerpVectors(f.from.s, f.to.s, g);
  out.hidden = k >= 1 ? f.to.hidden : k <= 0 ? f.from.hidden : false;
  off.lerpVectors(f.fromOff, f.toOff, e);
}
