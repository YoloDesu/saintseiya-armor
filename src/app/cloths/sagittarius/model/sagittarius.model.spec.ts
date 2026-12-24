import * as THREE from 'three';
import { MaterialBank } from '../../../three/materials';
import { SAGITTARIUS_PIECES } from '../sagittarius.info';
import {
  type Archer, BOW_SCALE, FOREARM, JOINTS, NOCKING, RIG, SAGITTARIUS_MODEL, SHOT_BODY, UPPER_ARM, WORN_ARCHER, aim, elbowL, elbowR, grip,
  head as headCenter, makeModel, nock, shoulderL, shoulderR, shotBody, wornArms, wristL, wristR,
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

  it('stands at rest when worn, the bow in the left hand and the arrow in the right', () => {
    const model = makeModel(true);
    const at = (id: string) => model.pieces.find((p) => p.id === id)!.poses.worn;
    expect(model.channels.worn.draw, 'the string slack').toBe(0);
    expect(at('arco').p.distanceTo(at('manopla-e').p), 'bow in the left fist').toBeLessThan(0.25);
    expect(at('flecha').p.distanceTo(at('manopla-d').p), 'arrow in the right fist').toBeLessThan(0.35);
    expect(at('elmo').q.angleTo(new THREE.Quaternion()), 'looking ahead').toBeLessThan(1e-9);
    for (const id of ['manopla-e', 'manopla-d']) expect(at(id).p.y, `${id} hangs`).toBeLessThan(1.1);
  });

  it('draws the bow like an archer when worn, side-on with the chest to the front', () => {
    expectFullDraw(WORN_ARCHER);
    expect(WORN_ARCHER.aim.x, 'shoots to its left').toBeGreaterThan(0.99);
    // the arms, in the frame of the chest at rest
    const { poses } = wornArms(true)(1, 1, 1);
    expect(poses['flecha'].p.distanceTo(WORN_ARCHER.nock), 'arrow on the string').toBeLessThan(1e-9);
    expect(poses['arco'].p.distanceTo(WORN_ARCHER.grip), 'bow in the fist').toBeLessThan(1e-9);
    expect(poses['manopla-e'].p.distanceTo(WORN_ARCHER.wristL), 'bow fist on the wrist').toBeLessThan(1e-9);
    expect(poses['bracelete-d'].p.distanceTo(WORN_ARCHER.elbowR), 'draw forearm from the elbow').toBeLessThan(1e-9);
    expect(poses['elmo'].q.angleTo(WORN_ARCHER.helmetQ), 'looking at the target').toBeLessThan(1e-6);
    expect(WORN_ARCHER.grip.y - BOW.tip * WORN_ARCHER.bowScale, 'bow tip above the ground').toBeGreaterThan(0.5);
  });

  it('can shoot from both forms, the totem from its full draw', () => {
    const model = makeModel(true);
    const ids = new Set(model.pieces.map((p) => p.id));
    for (const form of ['object', 'worn'] as const) {
      const shot = model.shots![form]!;
      expect(ids.has(shot.arrow) && ids.has(shot.bow), form).toBe(true);
      expect(Math.hypot(...shot.aim), `${form} aim`).toBeCloseTo(1, 6);
      // the arrow flies the way it points at full draw
      const arrow = shot.stance ? shot.stance(1, 1, 1).poses[shot.arrow] : model.pieces.find((p) => p.id === shot.arrow)!.poses[form];
      const along = new THREE.Vector3(0, 0, 1).applyQuaternion(arrow.q);
      expect(along.angleTo(new THREE.Vector3(...shot.aim)), `${form} arrow along the aim`).toBeLessThan(1e-6);
    }
    expect(model.shots!.object!.stance, 'the totem stands at full draw').toBeUndefined();
  });

  it('takes the worn cloth from its rest to full draw and back without a jump', () => {
    const model = makeModel(true);
    const stanceOf = model.shots!.worn!.stance!;
    const rest = stanceOf(0, 0, 0);
    for (const [id, pose] of Object.entries(rest.poses)) {
      const worn = model.pieces.find((p) => p.id === id)!.poses.worn;
      expect(pose.p.distanceTo(worn.p), `${id} at rest`).toBeLessThan(1e-9);
      expect(pose.q.angleTo(worn.q), `${id} at rest`).toBeLessThan(1e-6);
      expect(pose.s.distanceTo(worn.s), `${id} at rest`).toBeLessThan(1e-9);
    }
    for (const plates of Object.values(rest.joints)) {
      for (const [name, j] of Object.entries(plates)) expect(j.p.length() + j.q.angleTo(new THREE.Quaternion()), name).toBeLessThan(1e-9);
    }
    // along the way the arms stay whole and within reach, and nothing leaps between two frames
    const sides = [['bracelete-e', 'manopla-e', WORN_ARCHER.shoulderL], ['bracelete-d', 'manopla-d', WORN_ARCHER.shoulderR]] as const;
    let last: Record<string, THREE.Vector3> | null = null;
    for (let i = 0; i <= 240; i++) {
      const k = i / 240;
      // ready over the first third, then the draw with the bow arm pushing out
      const ready = Math.min(1, k * 3);
      const drawn = Math.max(0, (k - 1 / 3) * 1.5);
      const { poses } = stanceOf(ready, drawn, drawn);
      const arms = wornArms(true)(ready, drawn, drawn).poses;
      for (const [bracer, glove, shoulder] of sides) {
        const [elbow, wrist] = [arms[bracer].p, arms[glove].p];
        // (the rest pose was drawn by eye, its arms 5 mm longer than the two bones)
        expect(wrist.distanceTo(shoulder), `${glove} within reach at ${k}`).toBeLessThanOrEqual(UPPER_ARM + FOREARM + 0.006);
        expect(Math.abs(elbow.distanceTo(wrist) - FOREARM), `${bracer} forearm at ${k}`).toBeLessThan(0.012);
        expect(Math.abs(elbow.distanceTo(shoulder) - UPPER_ARM), `${bracer} upper arm at ${k}`).toBeLessThan(0.012);
      }
      const now = Object.fromEntries(Object.entries(poses).map(([id, p]) => [id, p.p.clone()]));
      if (last) for (const id of Object.keys(now)) expect(now[id].distanceTo(last[id]), `${id} at ${k}`).toBeLessThan(0.025);
      last = now;
    }
  });

  it('keeps the worn arrow on the string while it draws, the bow pushed out to the aim as the string comes back', () => {
    const a = WORN_ARCHER;
    const stanceOf = wornArms(true);
    for (const [pull, reach] of [[0, 0], [0.5, 0.6], [1, 1], [1.16, 1]]) {
      const { poses } = stanceOf(1, pull, reach);
      const onString = poses['arco'].p.clone().add(a.nock.clone().sub(a.grip)).addScaledVector(a.aim, BOW.draw * a.bowScale * (1 - pull));
      expect(poses['flecha'].p.distanceTo(onString), `arrow nocked at pull ${pull}`).toBeLessThan(1e-6);
      expect(poses['arco'].p.distanceTo(a.grip.clone().addScaledVector(NOCKING, 1 - reach)), `bow at reach ${reach}`).toBeLessThan(1e-9);
    }
  });

  it('moves the whole worn body through the shot, carrying the arms and keeping the feet planted', () => {
    const model = makeModel(true);
    const stanceOf = model.shots!.worn!.stance!;
    const worn = (id: string) => model.pieces.find((p) => p.id === id)!.poses.worn;
    for (const [ready, pull, reach] of [[0.5, 0, 0], [1, 0.5, 0.6], [1, 1.03, 1], [1, 1.16, 1], [0.5, 1.16, 1]]) {
      const { poses, channels } = stanceOf(ready, pull, reach);
      const arms = wornArms(true)(ready, pull, reach).poses;
      // the arms and what they hold ride the chest rigidly: the bow keeps its place on the fist
      const fist = (o: typeof poses) => o['arco'].p.distanceTo(o['manopla-e'].p);
      expect(Math.abs(fist(poses) - fist(arms)), `bow on the fist at ${ready}, ${pull}`).toBeLessThan(1e-9);
      // each leg keeps its bones' lengths from the hip to the knee and down to the ankle
      for (const side of ['e', 'd']) {
        const [thigh, greave] = [poses[`coxal-${side}`], poses[`perneira-${side}`]];
        const rest = [worn(`coxal-${side}`), worn(`perneira-${side}`)];
        expect(Math.abs(thigh.p.distanceTo(greave.p) - rest[0].p.distanceTo(rest[1].p)), `thigh ${side}`).toBeLessThan(1e-6);
      }
      // the right foot stays put; the left steps toward the target
      const shin = new THREE.Vector3(...RIG.bones.ankle).distanceTo(new THREE.Vector3(...RIG.bones.knee));
      const sole = (pose: { p: THREE.Vector3; q: THREE.Quaternion; s: THREE.Vector3 }) =>
        new THREE.Vector3(0, -shin / pose.s.y, 0).multiply(pose.s).applyQuaternion(pose.q).add(pose.p);
      expect(sole(poses['perneira-d']).distanceTo(sole(worn('perneira-d'))), `right foot at ${ready}`).toBeLessThan(1e-6);
      expect(sole(poses['perneira-e']).x - sole(worn('perneira-e')).x, `left step at ${ready}`).toBeCloseTo(SHOT_BODY.step * ready, 6);
      expect(channels?.wings, 'wings flare only after the release').toBeCloseTo(model.channels.worn.wings + SHOT_BODY.fan * shotBody(ready, pull).flare, 9);
    }
    expect(shotBody(1, 1).flare, 'no flare before the release').toBe(0);
    expect(shotBody(1, 1.16).flare, 'full flare at the follow-through').toBeCloseTo(1, 9);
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

  it('mirrors left and right pieces across the body at rest', () => {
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
      built.apply?.({ wings: 1, draw: 1, totem: 1 });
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
