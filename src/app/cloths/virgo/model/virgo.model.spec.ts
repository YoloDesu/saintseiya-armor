import * as THREE from 'three';
import shapes from '../../../../../tools/blender/virgo/shapes.json';
import { VIRGO_INFO } from '../virgo.info';
import body from './body.json';
import { JOINTS, OBJECT, OBJECT_FRAMES, VIRGO_MODEL, WORN, WORN_FRAMES, makeModel } from './virgo.model';

const v = (a: number[]) => new THREE.Vector3(...a);
const bone = (j: Record<string, number[]>, a: string, b: string) => v(j[a]).distanceTo(v(j[b]));

describe('Virgo model', () => {
  it('wears the pieces on the joints they were measured on', () => {
    // body.json's worn joints are the ones tools/blender/virgo/measure.py measured the plates around
    for (const k of ['waist', 'chest', 'neck', 'shoulder', 'elbow', 'wrist', 'hand', 'hip'] as const) {
      expect(v(WORN[k]).distanceTo(v(shapes.joints[k]))).toBeLessThan(1e-4);
    }
    expect(v(WORN.head).distanceTo(v(shapes.surfaces.cabeca.origin))).toBeLessThan(1e-4);
    // the legs turned out `spread` degrees about the hips (tools/blender/virgo/body.py)
    const out = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), body.spread * Math.PI / 180);
    for (const k of ['knee', 'ankle'] as const) {
      const measured = v(shapes.joints[k]).sub(v(WORN.hip)).applyQuaternion(out).add(v(WORN.hip));
      expect(v(WORN[k]).distanceTo(measured)).toBeLessThan(1e-4);
    }
    expect(WORN.knee[0] - 0.065).toBeGreaterThan(0.005);
  });

  it('keeps every bone length in the kneeling maiden', () => {
    for (const [a, b] of [['hip', 'knee'], ['knee', 'ankle'], ['shoulder', 'elbow'], ['elbow', 'wrist'], ['wrist', 'hand'], ['neck', 'head']]) {
      expect(Math.abs(bone(body.object, a, b) - bone(body.worn, a, b))).toBeLessThan(5e-4);
    }
  });

  it('kneels upright on the knees with the shins flat behind and the hands joined before the face', () => {
    expect(OBJECT.knee[1]).toBeLessThan(0.12);
    expect(Math.abs(OBJECT.ankle[1] - OBJECT.knee[1])).toBeLessThan(0.05);
    expect(OBJECT.ankle[2]).toBeLessThan(OBJECT.knee[2] - 0.5);
    expect(OBJECT.hip[1] - OBJECT.knee[1]).toBeGreaterThan(0.38);
    // the right hand mirrors the left: the joined hands stand upright near the middle, before the chin
    expect(OBJECT.wrist[0]).toBeLessThan(0.1);
    expect(OBJECT.hand[0]).toBeLessThan(OBJECT.wrist[0]);
    expect(OBJECT.wrist[2]).toBeGreaterThan(OBJECT.chest[2] + 0.15);
    expect(OBJECT.hand[1] - OBJECT.wrist[1]).toBeGreaterThan(0.07);
    expect(OBJECT.hand[1]).toBeGreaterThan(OBJECT.neck[1] - 0.05);
  });

  it('aims each limb guard down its bone in both forms', () => {
    const down = new THREE.Vector3(0, -1, 0);
    for (const [frames, j] of [[WORN_FRAMES, WORN], [OBJECT_FRAMES, OBJECT]] as const) {
      for (const [k, a, b] of [['upperArm', 'shoulder', 'elbow'], ['forearm', 'elbow', 'wrist'], ['thigh', 'hip', 'knee'], ['shin', 'knee', 'ankle']] as const) {
        const along = down.clone().applyQuaternion(frames[k].q);
        expect(along.angleTo(v(j[b]).sub(v(j[a])))).toBeLessThan(1e-3);
        expect(frames[k].p.distanceTo(v(j[a]))).toBeLessThan(1e-6);
      }
    }
  });

  it('has a pose in both forms for every piece the info lists, and the boot joint only in the object form', () => {
    const model = makeModel(true);
    const ids = model.pieces.map((p) => p.id).sort();
    expect(ids).toEqual(VIRGO_INFO.pieces.map((p) => p.id).sort());
    for (const p of model.pieces) {
      expect(p.poses.worn).toBeDefined();
      expect(p.poses.object).toBeDefined();
    }
    expect(model.pieces.find((p) => p.id === 'estrutura')!.poses.worn.hidden).toBe(true);
    expect(VIRGO_MODEL.pieces.some((p) => p.id === 'estrutura')).toBe(false);
    expect(model.channels.object.totem).toBe(1);
    expect(model.channels.worn.totem).toBe(0);
    expect(Object.keys(JOINTS)).toEqual(['perneira-e', 'perneira-d']);
  });

  it('mirrors the right-side pieces across x', () => {
    const model = makeModel(true);
    for (const id of ['ombreira', 'bracal', 'bracelete', 'manopla', 'coxal', 'perneira']) {
      for (const form of ['worn', 'object'] as const) {
        const l = model.pieces.find((p) => p.id === `${id}-e`)!.poses[form];
        const r = model.pieces.find((p) => p.id === `${id}-d`)!.poses[form];
        expect(r.p.x).toBeCloseTo(-l.p.x, 6);
        expect(r.p.y).toBeCloseTo(l.p.y, 6);
        expect(r.p.z).toBeCloseTo(l.p.z, 6);
      }
    }
  });
});
