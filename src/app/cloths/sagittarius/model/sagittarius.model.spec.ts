import * as THREE from 'three';
import { MaterialBank } from '../../../three/materials';
import { SAGITTARIUS_PIECES } from '../sagittarius.info';
import { SAGITTARIUS_MODEL, makeModel } from './sagittarius.model';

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
