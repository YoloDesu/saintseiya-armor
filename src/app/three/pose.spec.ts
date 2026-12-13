import * as THREE from 'three';
import { P, aimPose, clonePose, evalFlight, flightProgress, mirrorPose, type Flight, type Pose } from './pose';

function flight(from: Pose, to: Pose): Flight {
  return {
    from, to,
    fromOff: new THREE.Vector3(0, 0, 0),
    toOff: new THREE.Vector3(1, 2, 3),
    c1: from.p.clone().add(new THREE.Vector3(0, 1, 0)),
    c2: to.p.clone().add(new THREE.Vector3(0, 1, 0)),
    delay: 0.5, dur: 1, spin: Math.PI / 2, landed: false,
  };
}

describe('poses and flights', () => {
  const a = P([0, 0.4, 0], [0, 0, 0], 0.02);
  const b = P([1, 1.5, -0.3], [10, 40, -20], [1, 2, 1]);

  it('starts exactly at the origin pose and lands exactly on the target', () => {
    const f = flight(a, b);
    const out = clonePose(a);
    const off = new THREE.Vector3();
    evalFlight(f, 0, out, off);
    expect(out.p.distanceTo(a.p)).toBeLessThan(1e-9);
    expect(out.q.angleTo(a.q)).toBeLessThan(1e-6);
    expect(off.length()).toBe(0);
    evalFlight(f, 1, out, off);
    expect(out.p.distanceTo(b.p)).toBeLessThan(1e-9);
    expect(out.q.angleTo(b.q)).toBeLessThan(1e-6);
    expect(out.s.distanceTo(b.s)).toBeLessThan(1e-9);
    expect(off.distanceTo(f.toOff)).toBeLessThan(1e-9);
  });

  it('waits for its delay before moving', () => {
    const f = flight(a, b);
    expect(flightProgress(f, 0.2)).toBe(0);
    expect(flightProgress(f, 1)).toBeCloseTo(0.5);
    expect(flightProgress(f, 9)).toBe(1);
  });

  it('mirroring twice gives the original pose back', () => {
    for (const plane of ['x', 'z'] as const) {
      const m = mirrorPose(mirrorPose(b, plane), plane);
      expect(m.p.distanceTo(b.p)).toBeLessThan(1e-9);
      expect(m.q.angleTo(b.q)).toBeLessThan(1e-6);
    }
  });

  it('aims a limb so its local -y runs toward the target joint', () => {
    const pose = aimPose([0.29, 1.17, 0], [0.36, 0.925, 0.035]);
    const down = new THREE.Vector3(0, -1, 0).applyQuaternion(pose.q);
    const want = new THREE.Vector3(0.07, -0.245, 0.035).normalize();
    expect(down.distanceTo(want)).toBeLessThan(1e-6);
  });
});
