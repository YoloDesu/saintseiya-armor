import * as THREE from 'three';
import { MaterialBank } from '../../../three/materials';
import { SAGITTARIUS_PIECES } from '../sagittarius.info';
import {
  FOREARM, SAGITTARIUS_MODEL, UPPER_ARM, elbowL, elbowR, grip, head as headCenter, makeModel, nock, shoulderL, shoulderR, wristL, wristR,
} from './sagittarius.model';
import stance from './stance.json';

const finite = (v: THREE.Vector3) => Number.isFinite(v.x) && Number.isFinite(v.y) && Number.isFinite(v.z);

describe('Sagittarius model', () => {
  const pieces = SAGITTARIUS_MODEL.pieces;

  it('has the 19 cloth pieces, plus the object frame in the detailed model', () => {
    expect(pieces.length).toBe(19);
    expect(new Set(pieces.map((p) => p.id)).size).toBe(19);
    const detailed = makeModel(true).pieces.map((p) => p.id).sort();
    expect(detailed.length).toBe(20);
    expect(detailed).toEqual(SAGITTARIUS_PIECES.map((p) => p.id).sort());
  });

  it('keeps the detailed object frame anchored and hidden when worn', () => {
    const frame = makeModel(true).pieces.find((p) => p.id === 'estrutura')!;
    expect(frame.anchor).toBe(true);
    expect(frame.poses.worn.hidden).toBe(true);
  });

  it('places every piece in the object and worn forms', () => {
    for (const p of [...pieces, ...makeModel(true).pieces]) {
      for (const form of ['object', 'worn'] as const) {
        const pose = p.poses[form];
        expect(finite(pose.p), `${p.id} ${form} position`).toBe(true);
        expect(Math.abs(pose.q.length() - 1), `${p.id} ${form} rotation`).toBeLessThan(1e-6);
        expect(pose.s.x > 0 && pose.s.y > 0 && pose.s.z > 0, `${p.id} ${form} scale`).toBe(true);
        expect(pose.p.y, `${p.id} ${form} above the plinth`).toBeGreaterThanOrEqual(0);
      }
    }
  });

  it('draws the bow like an archer in the object form', () => {
    const reach = UPPER_ARM + FOREARM + 1e-6;
    expect(wristL.distanceTo(shoulderL), 'bow hand within reach').toBeLessThanOrEqual(reach);
    expect(wristL.distanceTo(grip), 'fist round the grip').toBeCloseTo(0.07, 6);
    expect(wristR.distanceTo(shoulderR), 'draw hand within reach').toBeLessThanOrEqual(reach);
    expect(elbowR.distanceTo(shoulderR)).toBeCloseTo(UPPER_ARM, 6);
    expect(elbowR.distanceTo(wristR)).toBeCloseTo(FOREARM, 6);
    // The draw hand comes back beside the face, clear of the helmet, not behind it...
    const head = headCenter;
    const aim = grip.clone().sub(nock).normalize();
    const along = (v: THREE.Vector3) => v.clone().sub(head).dot(aim);
    const aside = (v: THREE.Vector3) => {
      const d = v.clone().sub(head);
      return d.addScaledVector(aim, -d.dot(aim)).length();
    };
    expect(along(wristR), 'draw hand not behind the head').toBeGreaterThan(-0.12);
    expect(aside(wristR), 'draw hand outside the helmet').toBeGreaterThan(0.12);
    // ...the arrow runs clear of the head...
    expect(aside(nock), 'arrow clear of the head').toBeGreaterThan(0.11);
    // ...and the draw elbow is straight behind the hand, at the arrow's height or a little above.
    const deg = (a: THREE.Vector3, b: THREE.Vector3) => THREE.MathUtils.radToDeg(a.angleTo(b));
    expect(along(elbowR), 'elbow behind the head').toBeLessThan(-0.12);
    expect(deg(wristR.clone().sub(elbowR), aim), 'forearm along the arrow').toBeLessThan(25);
    const arrowY = nock.y + aim.y * elbowR.clone().sub(nock).dot(aim);
    expect(elbowR.y - arrowY, 'elbow not dropped').toBeGreaterThan(-0.01);
    expect(elbowR.y - arrowY, 'elbow not over the head').toBeLessThan(0.1);
    // The bow arm is all but straight and the shoulders lie along the arrow.
    const bend = 180 - deg(shoulderL.clone().sub(elbowL), wristL.clone().sub(elbowL));
    expect(bend, 'bow arm extended, not locked').toBeGreaterThan(5);
    expect(bend, 'bow arm extended').toBeLessThan(25);
    expect(deg(shoulderL.clone().sub(shoulderR), aim), 'shoulders along the arrow').toBeLessThan(20);
  });

  it('shares the turn of the waist and joints the hind legs like a horse', () => {
    expect(stance.hipTwist).toBeLessThanOrEqual(35);
    expect(stance.twist - stance.hipTwist).toBeLessThanOrEqual(35);
    for (const leg of [stance.legs.hindL, stance.legs.hindR]) {
      expect(leg.stifle[0], 'stifle ahead of the hip').toBeGreaterThan(leg.hip[0] + 0.08);
      expect(leg.hock[0], 'hock behind the stifle').toBeLessThan(leg.stifle[0] - 0.1);
      expect(leg.hock[1], 'hock below the stifle').toBeLessThan(leg.stifle[1]);
    }
    expect('hoofTilt' in stance.legs.foreR, 'one foreleg lifted').toBe(true);
    expect('hoofTilt' in stance.legs.foreL, 'the other planted').toBe(false);
  });

  it('wears the classic helmet on the head at its own size', () => {
    for (const m of [SAGITTARIUS_MODEL, makeModel(true)]) {
      const helmet = m.pieces.find((p) => p.id === 'elmo')!;
      for (const form of ['object', 'worn'] as const) expect(helmet.poses[form].s.x, `elmo ${form}`).toBeCloseTo(1, 6);
    }
  });

  it('mirrors left and right pieces across the body', () => {
    for (const left of pieces.filter((p) => p.id.endsWith('-e'))) {
      const right = pieces.find((p) => p.id === left.id.replace(/-e$/, '-d'))!;
      expect(right, left.id).toBeTruthy();
      expect(right.poses.worn.p.x).toBeCloseTo(-left.poses.worn.p.x, 6);
      expect(right.poses.worn.p.y).toBeCloseTo(left.poses.worn.p.y, 6);
    }
  });

  it('builds every piece into finite, non-empty geometry', () => {
    const bank = new MaterialBank();
    for (const p of pieces) {
      const built = p.build(bank, p.id);
      built.apply?.({ wings: 1, draw: 1 });
      built.root.updateMatrixWorld(true);
      let meshes = 0;
      built.root.traverse((o) => {
        if ((o as THREE.Mesh).isMesh) meshes++;
      });
      const box = new THREE.Box3().setFromObject(built.root);
      expect(meshes, p.id).toBeGreaterThan(0);
      expect(box.isEmpty(), p.id).toBe(false);
      expect(finite(box.min) && finite(box.max), p.id).toBe(true);
    }
    bank.dispose();
  });
});
