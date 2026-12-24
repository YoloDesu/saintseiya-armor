import * as THREE from 'three';
import { MaterialBank } from '../../../three/materials';
import { SAGITTARIUS_PIECES } from '../sagittarius.info';
import {
  type Archer, BOW_SCALE, FOREARM, JOINTS, SAGITTARIUS_MODEL, UPPER_ARM, WORN_ARCHER, aim, elbowL, elbowR, grip, head as headCenter, makeModel,
  nock, shoulderL, shoulderR, wristL, wristR,
} from './sagittarius.model';
import { BOW } from './pieces';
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

  /** An archer at full draw, wherever it stands. */
  function expectFullDraw(a: Archer) {
    const reach = UPPER_ARM + FOREARM + 1e-6;
    expect(a.wristL.distanceTo(a.shoulderL), 'bow hand within reach').toBeLessThanOrEqual(reach);
    expect(a.wristL.distanceTo(a.grip), 'fist round the grip').toBeCloseTo(0.07, 6);
    expect(a.wristR.distanceTo(a.shoulderR), 'draw hand within reach').toBeLessThanOrEqual(reach);
    expect(a.elbowR.distanceTo(a.shoulderR)).toBeCloseTo(UPPER_ARM, 6);
    expect(a.elbowR.distanceTo(a.wristR)).toBeCloseTo(FOREARM, 6);
    expect(a.elbowL.distanceTo(a.shoulderL)).toBeCloseTo(UPPER_ARM, 6);
    expect(a.elbowL.distanceTo(a.wristL)).toBeCloseTo(FOREARM, 6);
    // The draw hand comes back beside the face, clear of the helmet, not behind it...
    const { head, aim } = a;
    const along = (v: THREE.Vector3) => v.clone().sub(head).dot(aim);
    const aside = (v: THREE.Vector3) => {
      const d = v.clone().sub(head);
      return d.addScaledVector(aim, -d.dot(aim)).length();
    };
    expect(along(a.wristR), 'draw hand not behind the head').toBeGreaterThan(-0.12);
    expect(aside(a.wristR), 'draw hand outside the helmet').toBeGreaterThan(0.12);
    // ...the arrow runs clear of the head...
    expect(aside(a.nock), 'arrow clear of the head').toBeGreaterThan(0.11);
    // ...and the draw elbow is straight behind the hand, at the arrow's height or a little above.
    const deg = (u: THREE.Vector3, v: THREE.Vector3) => THREE.MathUtils.radToDeg(u.angleTo(v));
    expect(along(a.elbowR), 'elbow behind the head').toBeLessThan(-0.12);
    expect(deg(a.wristR.clone().sub(a.elbowR), aim), 'forearm along the arrow').toBeLessThan(25);
    const arrowY = a.nock.y + aim.y * a.elbowR.clone().sub(a.nock).dot(aim);
    expect(a.elbowR.y - arrowY, 'elbow not dropped').toBeGreaterThan(-0.01);
    expect(a.elbowR.y - arrowY, 'elbow not over the head').toBeLessThan(0.1);
    // The bow arm is all but straight and the shoulders lie along the arrow.
    const bend = 180 - deg(a.shoulderL.clone().sub(a.elbowL), a.wristL.clone().sub(a.elbowL));
    expect(bend, 'bow arm extended, not locked').toBeGreaterThan(5);
    expect(bend, 'bow arm extended').toBeLessThan(25);
    expect(deg(a.shoulderL.clone().sub(a.shoulderR), aim), 'shoulders along the arrow').toBeLessThan(20);
    // The string at full draw is where the arrow's nock sits.
    expect(a.grip.clone().sub(a.nock).dot(aim)).toBeCloseTo((BOW.draw - BOW.rest) * a.bowScale, 3);
  }

  it('draws the bow like an archer in the object form', () => {
    expectFullDraw({ ...WORN_ARCHER, aim, grip, nock, head: headCenter, shoulderL, elbowL, wristL, shoulderR, elbowR, wristR, bowScale: BOW_SCALE });
  });

  it('draws the bow like an archer when worn, side-on with the chest to the front', () => {
    expectFullDraw(WORN_ARCHER);
    expect(WORN_ARCHER.aim.x, 'shoots to its left').toBeGreaterThan(0.99);
    const model = makeModel(true);
    const at = (id: string) => model.pieces.find((p) => p.id === id)!.poses.worn;
    expect(at('flecha').p.distanceTo(WORN_ARCHER.nock), 'arrow on the string').toBeLessThan(1e-9);
    expect(at('arco').p.distanceTo(WORN_ARCHER.grip), 'bow in the fist').toBeLessThan(1e-9);
    expect(at('manopla-e').p.distanceTo(WORN_ARCHER.wristL), 'bow fist on the wrist').toBeLessThan(1e-9);
    expect(at('bracelete-d').p.distanceTo(WORN_ARCHER.elbowR), 'draw forearm from the elbow').toBeLessThan(1e-9);
    // its legs stand as they always did, and the bow keeps above the plinth
    expect(at('perneira-e').p.y).toBeGreaterThan(0);
    expect(WORN_ARCHER.grip.y - BOW.tip * WORN_ARCHER.bowScale, 'bow tip above the ground').toBeGreaterThan(0.5);
  });

  it('can shoot from both forms, the draw hand riding the string when worn', () => {
    const model = makeModel(true);
    const ids = new Set(model.pieces.map((p) => p.id));
    for (const form of ['object', 'worn'] as const) {
      const shot = model.shots![form]!;
      expect(ids.has(shot.arrow) && ids.has(shot.bow), form).toBe(true);
      expect(Math.hypot(...shot.aim), `${form} aim`).toBeCloseTo(1, 6);
      // the arrow flies the way it points
      const arrow = model.pieces.find((p) => p.id === shot.arrow)!.poses[form];
      const along = new THREE.Vector3(0, 0, 1).applyQuaternion(arrow.q);
      expect(along.angleTo(new THREE.Vector3(...shot.aim)), `${form} arrow along the aim`).toBeLessThan(1e-6);
    }
    expect(model.shots!.object!.hand, 'the totem draws with the frame, not a hand').toBeUndefined();
    const hand = model.shots!.worn!.hand!;
    for (const [id, pose] of Object.entries(hand(1))) {
      const worn = model.pieces.find((p) => p.id === id)!.poses.worn;
      expect(pose.p.distanceTo(worn.p), `${id} at full draw`).toBeLessThan(1e-9);
      expect(pose.q.angleTo(worn.q), `${id} at full draw`).toBeLessThan(1e-6);
    }
    // it follows through past the jaw and reaches forward to meet the string, always within reach
    for (const pull of [1.16, 0.76]) {
      const wrist = hand(pull)['manopla-d'].p;
      expect(wrist.distanceTo(WORN_ARCHER.shoulderR), `pull ${pull}`).toBeLessThanOrEqual(UPPER_ARM + FOREARM);
      expect(wrist.distanceTo(WORN_ARCHER.wristR)).toBeCloseTo(Math.abs(1 - pull) * BOW.draw * WORN_ARCHER.bowScale, 6);
    }
  });

  it('bends the bow in the site as it is measured in the stance', () => {
    // frame.py reads the stance alone, so the two must agree on where the string and the arrow lie
    expect((BOW.draw - BOW.rest) * BOW_SCALE).toBeCloseTo(stance.draw, 4);
    expect(BOW.nock * BOW_SCALE).toBeCloseTo(stance.arrowRest, 4);
  });

  it('turns the waist little and stands on bent hind legs with one foreleg lifted', () => {
    expect(stance.hipTwist).toBeLessThanOrEqual(35);
    expect(stance.twist - stance.hipTwist).toBeLessThanOrEqual(35);
    for (const leg of [stance.legs.hindL, stance.legs.hindR]) {
      expect(leg.stifle[0], 'stifle ahead of the hip').toBeGreaterThan(leg.hip[0]);
      expect(leg.ankle[0], 'foot behind the stifle').toBeLessThan(leg.stifle[0] - 0.2);
    }
    expect(stance.legs.foreR.ankle[1], 'one foreleg lifted').toBeGreaterThan(0.4);
    expect(stance.legs.foreL.ankle[1], 'the other planted').toBeLessThan(0.12);
  });

  it('stands both hind boots flat on the ground', () => {
    const model = makeModel(true);
    for (const id of ['perneira-e', 'perneira-d']) {
      const { p, q, s } = model.pieces.find((piece) => piece.id === id)!.poses.object;
      const place = new THREE.Matrix4().compose(p, q, s);
      const { q: turn } = JOINTS[id].totem!['perneira_sapata'];
      // three points of the sole, 66 mm under the ankle (perneira_hybrid.py SOLE and limbs.py ANKLE)
      const sole = [[0, 0.18], [0, -0.07], [0.04, 0.05]].map(([x, z]) =>
        new THREE.Vector3(x, -0.066, z).applyQuaternion(turn).add(new THREE.Vector3(0, -0.42, 0)).applyMatrix4(place).y);
      for (const y of sole) expect(Math.abs(y), `${id} sole`).toBeLessThan(0.006);
    }
  });

  it('wears the classic helmet on the head at its own size', () => {
    for (const m of [SAGITTARIUS_MODEL, makeModel(true)]) {
      const helmet = m.pieces.find((p) => p.id === 'elmo')!;
      for (const form of ['object', 'worn'] as const) expect(helmet.poses[form].s.x, `elmo ${form}`).toBeCloseTo(1, 6);
    }
  });

  it('mirrors left and right pieces across the body, except the arms that draw the bow', () => {
    const archerArms = /^(ombreira|bracelete|manopla)-/;
    for (const left of pieces.filter((p) => p.id.endsWith('-e') && !archerArms.test(p.id))) {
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
      built.apply?.({ wings: 1, draw: 1, totem: 1, archer: 1 });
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
