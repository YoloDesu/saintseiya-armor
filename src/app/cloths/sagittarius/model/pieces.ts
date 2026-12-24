// Procedural builders for the 19 pieces of the Sagittarius Gold Cloth. Each piece is modelled in
// its own local frame (metres, +y up, +z front, character's left on +x); poses.ts places them.
import * as THREE from 'three';
import {
  DEG, arrowheadShape, bendX, bendY, bladeShape, circleShape, groove, leafShape, mat4, plate,
  polyShape, rimCol, rimRow, sagittariusGlyph, shell, tube,
} from '../../../three/kit/geometry';
import { type MaterialBank, Rigid } from '../../../three/materials';
import type { BuiltPiece, Channels } from '../../../three/model';

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const lerp = THREE.MathUtils.lerp;
type UV = Array<[number, number]>;
const flipU = (pts: UV): UV => pts.map(([u, v]) => [1 - u, v]);

/** Right-side twins reuse the left geometry mirrored on local x. */
function sided(group: THREE.Object3D, side: 1 | -1): THREE.Object3D {
  const root = new THREE.Group();
  group.scale.x = side;
  root.add(group);
  return root;
}

// ---------- torso ----------

const CHEST: Array<[number, number]> = [
  [-0.25, 0.15], [-0.17, 0.158], [-0.07, 0.172], [0.03, 0.188], [0.1, 0.186], [0.15, 0.162], [0.185, 0.118],
];

export function buildChest(bank: MaterialBank, owner: string): BuiltPiece {
  const r = new Rigid();
  const pecs = (p: THREE.Vector3) => {
    if (p.z <= 0) return;
    for (const sx of [-1, 1]) {
      const dx = p.x - sx * 0.085;
      const dy = p.y - 0.045;
      p.z += 0.034 * Math.exp(-(dx * dx) / 0.0045 - (dy * dy) / 0.0032);
    }
  };
  const s = shell({ profile: CHEST, rz: 0.64, t0: -106, t1: 106, seg: 60, sub: 32, deform: pecs });
  r.add(s.geo, 'gold');
  r.add(rimRow(s, 1, 0.0075), 'trim').add(rimRow(s, 0, 0.0075), 'trim');
  r.add(rimCol(s, 0, 0.006), 'trim').add(rimCol(s, 1, 0.006), 'trim');
  const pec: UV = [[0.52, 0.64], [0.54, 0.47], [0.62, 0.41], [0.71, 0.45], [0.77, 0.6], [0.74, 0.7]];
  r.add(groove(s, pec, 0.0042), 'trim').add(groove(s, flipU(pec), 0.0042), 'trim');
  r.add(groove(s, [[0.5, 0.04], [0.5, 0.42]], 0.0038), 'trim');
  for (const v of [0.18, 0.31]) {
    const arc: UV = [[0.37, v + 0.035], [0.43, v + 0.005], [0.5, v - 0.008], [0.57, v + 0.005], [0.63, v + 0.035]];
    r.add(groove(s, arc, 0.0032), 'trim');
  }
  const swirl: UV = [[0.83, 0.16], [0.79, 0.3], [0.84, 0.46], [0.91, 0.42], [0.9, 0.3], [0.86, 0.3]];
  r.add(groove(s, swirl, 0.0032), 'trim').add(groove(s, flipU(swirl), 0.0032), 'trim');
  const at = s.at(0.5, 0.73, 0.006);
  r.add(plate(arrowheadShape(0.075, 0.055), 0.012), 'pale', mat4([at.x, at.y - 0.035, at.z]));
  return { root: bank.make(r, owner, 'peitoral') };
}

export function buildBack(bank: MaterialBank, owner: string): BuiltPiece {
  const r = new Rigid();
  const blades = (p: THREE.Vector3) => {
    if (p.z >= 0) return;
    for (const sx of [-1, 1]) {
      const dx = p.x - sx * 0.08;
      const dy = p.y - 0.06;
      p.z -= 0.02 * Math.exp(-(dx * dx) / 0.006 - (dy * dy) / 0.006);
    }
  };
  const s = shell({ profile: CHEST, rz: 0.64, t0: 110, t1: 250, seg: 44, sub: 32, deform: blades });
  r.add(s.geo, 'gold');
  r.add(rimRow(s, 1, 0.0075), 'trim').add(rimRow(s, 0, 0.0075), 'trim');
  r.add(rimCol(s, 0, 0.006), 'trim').add(rimCol(s, 1, 0.006), 'trim');
  r.add(rimCol(s, 0.5, 0.009, 0.04, 0.9), 'trim');
  for (const u of [0.29, 0.71]) {
    const p = s.at(u, 0.62, 0.012);
    r.add(new THREE.CylinderGeometry(0.03, 0.038, 0.05, 20), 'trim', mat4([p.x, p.y, p.z - 0.012], [90, 0, 0]));
    r.add(plate(circleShape(0.055, 0.032), 0.01), 'pale', mat4([p.x, p.y, p.z + 0.004]));
  }
  const rib: UV = [[0.18, 0.12], [0.3, 0.2], [0.42, 0.16]];
  r.add(groove(s, rib, 0.0032), 'trim').add(groove(s, flipU(rib), 0.0032), 'trim');
  return { root: bank.make(r, owner, 'dorsal') };
}

export function buildHelmet(bank: MaterialBank, owner: string): BuiltPiece {
  const r = new Rigid();
  const crown = shell({ profile: [[0.04, 0.118], [0.09, 0.112], [0.13, 0.085], [0.155, 0.045], [0.166, 0.0]], rz: 1.12, seg: 40, sub: 16 });
  r.add(crown.geo, 'gold');
  const guard = shell({ profile: [[-0.11, 0.098], [-0.06, 0.114], [0.0, 0.121], [0.05, 0.119]], rz: 1.12, t0: 58, t1: 302, seg: 36, sub: 12 });
  r.add(guard.geo, 'gold');
  r.add(rimRow(guard, 0, 0.006), 'trim').add(rimCol(guard, 0, 0.006), 'trim').add(rimCol(guard, 1, 0.006), 'trim');
  const brow = shell({ profile: [[0.03, 0.126], [0.082, 0.122]], rz: 1.13, t0: -82, t1: 82, seg: 32, sub: 4 });
  r.add(brow.geo, 'trim');
  r.add(rimRow(brow, 0, 0.005), 'pale').add(rimRow(brow, 1, 0.005), 'pale');
  r.add(plate(bladeShape(0.27, 0.075), 0.018), 'trim', mat4([0, 0.06, 0.128], [-14, 0, 0]));
  r.add(plate(circleShape(0.022), 0.01), 'pale', mat4([0, 0.055, 0.14]));
  for (const sx of [1, -1]) {
    r.add(plate(bladeShape(0.18, 0.055), 0.014), 'gold', mat4([sx * 0.055, 0.075, 0.112], [-18, sx * 18, -sx * 22]));
    r.add(plate(bladeShape(0.13, 0.05), 0.012), 'gold', mat4([sx * 0.095, 0.06, 0.075], [-20, sx * 40, -sx * 42]));
    for (let k = 0; k < 3; k++) {
      r.add(plate(leafShape(0.14 - k * 0.025, 0.042), 0.008), 'pale', mat4([sx * 0.124, 0.005 + k * 0.022, -0.02 - k * 0.025], [-(62 + k * 12), sx * 90, 0]));
    }
    const cheek = bendY(plate(polyShape([[-0.035, 0], [0.035, 0], [0.028, -0.07], [-0.008, -0.095], [-0.035, -0.06]], true), 0.008), 0.12);
    r.add(cheek, 'gold', mat4([sx * 0.112, -0.02, 0.03], [0, sx * 78, 0]));
  }
  return { root: bank.make(r, owner, 'elmo') };
}

// ---------- arms ----------

export function buildShoulder(bank: MaterialBank, owner: string, side: 1 | -1): BuiltPiece {
  const r = new Rigid();
  const cap = shell({ profile: [[0, 0.105], [0.035, 0.098], [0.065, 0.074], [0.085, 0.038], [0.092, 0.0]], rz: 1.22, seg: 36, sub: 14 });
  const mCap = mat4([0.035, 0.02, 0], [0, 0, -58]);
  r.add(cap.geo, 'gold', mCap).add(rimRow(cap, 0, 0.0075), 'trim', mCap);
  r.add(groove(cap, [[0.05, 0.5], [0.25, 0.55], [0.5, 0.5], [0.75, 0.55], [0.95, 0.5]], 0.0032), 'trim', mCap);
  for (let k = 0; k < 2; k++) {
    const lame = shell({ profile: [[0, 0.08 - k * 0.006], [0.03, 0.074 - k * 0.006]], rz: 1.1, t0: -60, t1: 240, seg: 30, sub: 3 });
    const m = mat4([0.03 + k * 0.014, -0.065 - k * 0.04, 0], [0, 0, 20]);
    r.add(lame.geo, k ? 'gold' : 'pale', m).add(rimRow(lame, 0, 0.005), 'trim', m);
  }
  r.add(plate(bladeShape(0.18, 0.09), 0.014), 'trim', mat4([0.06, 0.07, 0], [0, 0, -28]));
  r.add(plate(bladeShape(0.12, 0.06), 0.012), 'gold', mat4([0.03, 0.085, 0.05], [-22, 0, -16]));
  r.add(plate(bladeShape(0.12, 0.06), 0.012), 'gold', mat4([0.03, 0.085, -0.05], [22, 0, -16]));
  return { root: sided(bank.make(r, owner, 'ombreira'), side) };
}

export function buildBracer(bank: MaterialBank, owner: string, side: 1 | -1): BuiltPiece {
  const r = new Rigid();
  const s = shell({ profile: [[-0.26, 0.043], [-0.2, 0.047], [-0.12, 0.053], [-0.04, 0.056], [0.01, 0.051]], rz: 0.92, t0: -50, t1: 230, seg: 36, sub: 16 });
  r.add(s.geo, 'gold');
  r.add(rimRow(s, 0, 0.006), 'trim').add(rimRow(s, 1, 0.006), 'trim');
  r.add(rimCol(s, 0, 0.005), 'trim').add(rimCol(s, 1, 0.005), 'trim');
  r.add(groove(s, [[0.06, 0.48], [0.3, 0.54], [0.55, 0.48], [0.8, 0.54], [0.94, 0.48]], 0.003), 'trim');
  const cop = shell({ profile: [[0, 0.04], [0.02, 0.036], [0.035, 0.02], [0.042, 0]], seg: 24, sub: 8 });
  r.add(cop.geo, 'trim', mat4([0, -0.005, -0.04], [-90, 0, 0]));
  r.add(plate(bladeShape(0.16, 0.055), 0.012), 'trim', mat4([0.06, -0.18, 0], [0, 0, 6]));
  return { root: sided(bank.make(r, owner, 'bracelete'), side) };
}

export function buildGauntlet(bank: MaterialBank, owner: string, side: 1 | -1): BuiltPiece {
  const r = new Rigid();
  const cuff = shell({ profile: [[-0.035, 0.043], [0.0, 0.046]], rz: 0.95, seg: 28, sub: 3 });
  r.add(cuff.geo, 'trim').add(rimRow(cuff, 0, 0.004), 'pale').add(rimRow(cuff, 1, 0.004), 'pale');
  const back = shell({ profile: [[-0.112, 0.034], [-0.07, 0.044], [-0.03, 0.047], [-0.005, 0.045]], rz: 1.15, t0: 25, t1: 155, seg: 20, sub: 10 });
  r.add(back.geo, 'gold').add(rimRow(back, 0, 0.004), 'trim');
  const finger = new THREE.CapsuleGeometry(0.0105, 0.05, 4, 8);
  for (let k = 0; k < 4; k++) r.add(finger, 'gold', mat4([0.012, -0.145, -0.03 + k * 0.02], [0, 0, -12]));
  r.add(finger, 'gold', mat4([0.0, -0.075, 0.042], [35, 0, 0]));
  return { root: sided(bank.make(r, owner, 'manopla'), side) };
}

// ---------- waist ----------

export function buildBelt(bank: MaterialBank, owner: string): BuiltPiece {
  const r = new Rigid();
  const s = shell({ profile: [[-0.035, 0.169], [0.0, 0.166], [0.035, 0.162]], rz: 0.69, seg: 72, sub: 4 });
  r.add(s.geo, 'gold').add(rimRow(s, 0, 0.0065), 'trim').add(rimRow(s, 1, 0.0065), 'trim');
  r.add(plate(circleShape(0.048), 0.014), 'trim', mat4([0, 0, 0.122]));
  r.add(plate(circleShape(0.036, 0.028), 0.008), 'pale', mat4([0, 0, 0.131]));
  r.addAll(sagittariusGlyph(0.05, 0.006), 'pale', mat4([0, 0, 0.134]));
  for (const sx of [1, -1]) r.add(new THREE.SphereGeometry(0.014, 12, 8), 'trim', mat4([sx * 0.168, 0, 0]));
  return { root: bank.make(r, owner, 'cinturao') };
}

function insetOutline(shape: THREE.Shape, k: number, cy: number, z: number): THREE.Vector3[] {
  return shape.getPoints(24).map((p) => V(p.x * k, cy + (p.y - cy) * k, z));
}

export function buildSkirt(bank: MaterialBank, owner: string): BuiltPiece {
  const r = new Rigid();
  const front = polyShape([[-0.13, 0], [0.13, 0], [0.12, -0.12], [0.06, -0.27], [0, -0.33], [-0.06, -0.27], [-0.12, -0.12]], true);
  for (const sx of [1, -1]) {
    const h = new THREE.Path();
    h.moveTo(sx * 0.025, -0.085);
    h.quadraticCurveTo(sx * 0.08, -0.095, sx * 0.065, -0.165);
    h.quadraticCurveTo(sx * 0.04, -0.205, sx * 0.025, -0.085);
    front.holes.push(h);
  }
  const mFront = mat4([0, -0.03, 0.125], [-8, 0, 0]);
  r.add(bendY(plate(front, 0.012), 0.22), 'pale', mFront);
  r.add(bendY(tube(insetOutline(front, 0.84, -0.15, 0.009), 0.0035, true), 0.22), 'trim', mFront);
  r.add(bendY(tube([V(0, -0.02, 0.009), V(0, -0.1, 0.009), V(0, -0.2, 0.009), V(0, -0.28, 0.009)], 0.003), 0.22), 'trim', mFront);
  const tasset = polyShape([[-0.065, 0], [0.065, 0], [0.062, -0.15], [0.0, -0.205], [-0.062, -0.15]], true);
  for (const sx of [1, -1]) {
    const m = mat4([sx * 0.158, -0.03, 0.045], [-6, sx * 68, sx * 8]);
    r.add(bendY(plate(tasset, 0.01), 0.2), 'gold', m);
    r.add(bendY(tube(insetOutline(tasset, 0.8, -0.1, 0.008), 0.003, true), 0.2), 'trim', m);
  }
  const mBack = mat4([0, -0.03, -0.122], [6, 180, 0]);
  r.add(bendY(plate(tasset, 0.01), 0.2), 'gold', mBack.clone().multiply(mat4([0, 0, 0], [0, 0, 0], [1.3, 0.85, 1])));
  return { root: bank.make(r, owner, 'saiote') };
}

// ---------- legs ----------

export function buildThigh(bank: MaterialBank, owner: string, side: 1 | -1): BuiltPiece {
  const r = new Rigid();
  const s = shell({ profile: [[-0.38, 0.064], [-0.3, 0.071], [-0.18, 0.08], [-0.06, 0.086], [0.0, 0.083]], t0: -75, t1: 155, seg: 32, sub: 16 });
  r.add(s.geo, 'gold');
  r.add(rimRow(s, 0, 0.0065), 'trim').add(rimRow(s, 1, 0.0065), 'trim');
  r.add(rimCol(s, 0, 0.0055), 'trim').add(rimCol(s, 1, 0.0055), 'trim');
  r.add(groove(s, [[0.15, 0.3], [0.3, 0.55], [0.5, 0.62], [0.7, 0.55], [0.82, 0.35]], 0.0032), 'trim');
  const knee = shell({ profile: [[0, 0.056], [0.02, 0.051], [0.04, 0.03], [0.05, 0]], seg: 24, sub: 8 });
  r.add(knee.geo, 'trim', mat4([0, -0.43, 0.035], [90, 0, 0]));
  r.add(plate(bladeShape(0.13, 0.075), 0.012), 'gold', mat4([0, -0.4, 0.085], [-8, 0, 0]));
  r.add(plate(bladeShape(0.12, 0.05), 0.01), 'pale', mat4([0.085, -0.04, 0.0], [0, 90, -12]));
  return { root: sided(bank.make(r, owner, 'coxal'), side) };
}

export function buildGreave(bank: MaterialBank, owner: string, side: 1 | -1): BuiltPiece {
  const r = new Rigid();
  const s = shell({ profile: [[-0.42, 0.052], [-0.36, 0.05], [-0.26, 0.058], [-0.15, 0.063], [-0.05, 0.058], [0.0, 0.055]], rz: 0.95, t0: -160, t1: 160, seg: 36, sub: 18 });
  r.add(s.geo, 'gold');
  r.add(rimRow(s, 0, 0.006), 'trim').add(rimRow(s, 1, 0.006), 'trim');
  r.add(rimCol(s, 0, 0.005), 'trim').add(rimCol(s, 1, 0.005), 'trim');
  r.add(groove(s, [[0.36, 0.2], [0.45, 0.45], [0.5, 0.75], [0.55, 0.45], [0.64, 0.2]], 0.0032), 'trim');
  r.add(plate(bladeShape(0.14, 0.095), 0.013), 'trim', mat4([0, -0.07, 0.062], [-12, 0, 0]));
  const foot = new THREE.SphereGeometry(1, 28, 14, 0, Math.PI * 2, 0, Math.PI / 2);
  r.add(foot, 'gold', mat4([0, -0.47, 0.05], [0, 0, 0], [0.056, 0.065, 0.135]));
  r.add(new THREE.BoxGeometry(0.115, 0.018, 0.28), 'dark', mat4([0, -0.479, 0.05]));
  r.add(tube([V(-0.05, -0.45, 0.16), V(0, -0.425, 0.17), V(0.05, -0.45, 0.16)], 0.004), 'trim');
  r.add(plate(leafShape(0.11, 0.04), 0.008), 'pale', mat4([0.058, -0.4, -0.01], [-60, 90, 0]));
  return { root: sided(bank.make(r, owner, 'perneira'), side) };
}

// ---------- wings ----------

export const WING_FEATHERS = 8;

export function buildWing(bank: MaterialBank, owner: string, side: 1 | -1): BuiltPiece {
  const inner = new THREE.Group();
  const base = new Rigid().add(new THREE.SphereGeometry(0.036, 16, 10), 'trim');
  inner.add(bank.make(base, owner, 'raiz'));

  const armR = new Rigid();
  const armShape = polyShape([[0, -0.035], [0.18, -0.05], [0.36, -0.042], [0.5, -0.016], [0.57, 0.022], [0.48, 0.036], [0.3, 0.046], [0.12, 0.052], [0, 0.04]], true);
  armR.add(plate(armShape, 0.022), 'trim');
  armR.add(tube([V(0.02, 0.012, 0.013), V(0.2, 0.01, 0.014), V(0.4, 0.002, 0.013), V(0.53, 0.012, 0.012)], 0.004), 'pale');
  const arm = bank.make(armR, owner, 'braco');
  inner.add(arm);

  const feathers: THREE.Object3D[] = [];
  for (let i = 0; i < WING_FEATHERS; i++) {
    const t = i / (WING_FEATHERS - 1);
    const len = 0.3 + 0.52 * Math.pow(t, 1.1);
    const w = 0.085 + 0.02 * t;
    const fr = new Rigid();
    fr.add(bendX(plate(leafShape(len, w), 0.011), 2.5), i % 2 ? 'gold' : 'pale');
    fr.add(bendX(tube([V(0, 0.02, 0.008), V(0, len * 0.45, 0.009), V(0, len * 0.86, 0.007)], 0.0028), 2.5), 'trim');
    const f = bank.make(fr, owner, 'pena');
    inner.add(f);
    feathers.push(f);
  }

  const apply = (ch: Channels) => {
    const w = ch.wings;
    const a = lerp(-62, 30, w) * DEG;
    arm.rotation.z = a;
    const ca = Math.cos(a);
    const sa = Math.sin(a);
    feathers.forEach((f, i) => {
      const t = i / (WING_FEATHERS - 1);
      const px = 0.05 + 0.46 * t;
      f.position.set(px * ca + 0.02 * sa, px * sa - 0.02 * ca, -0.007 * i);
      const phi = lerp(-93 + i * 1.6, -108 + t * 128, w);
      f.rotation.set(0, (i - 3) * 1.2 * DEG, (phi - 90) * DEG);
    });
  };
  apply({ wings: 0, draw: 0, totem: 0, archer: 0 });
  return { root: sided(inner, side), apply };
}

// ---------- weapons ----------

export const BOW = { rest: -0.16, draw: 0.55, tip: 0.62, nock: 0.058 };

export function buildBow(bank: MaterialBank, owner: string): BuiltPiece {
  const r = new Rigid();
  for (const sy of [1, -1]) {
    const limb = [V(0, 0.06 * sy, 0.012), V(0, 0.22 * sy, 0.046), V(0, 0.4 * sy, 0.03), V(0, 0.54 * sy, -0.05), V(0, 0.6 * sy, -0.13), V(0, BOW.tip * sy, BOW.rest)];
    r.add(tube(limb, 0.012, false, 8, 6), 'pale');
    for (let k = 0; k < 3; k++) {
      const rx = 32 + k * 16;
      r.add(plate(leafShape(0.2 - k * 0.04, 0.056), 0.008), k ? 'gold' : 'trim', mat4([0, sy * (0.09 + k * 0.07), 0.05 + k * 0.006], [sy > 0 ? rx : 180 - rx, 90, 0]));
    }
    r.add(new THREE.SphereGeometry(0.017, 12, 8), 'trim', mat4([0, sy * BOW.tip, BOW.rest]));
  }
  r.add(new THREE.CylinderGeometry(0.02, 0.02, 0.13, 16), 'trim');
  const ring = new THREE.TorusGeometry(0.022, 0.005, 8, 20);
  r.add(ring, 'pale', mat4([0, 0.066, 0], [90, 0, 0])).add(ring, 'pale', mat4([0, -0.066, 0], [90, 0, 0]));
  r.add(plate(circleShape(0.036, 0.018), 0.01), 'pale', mat4([0, 0, 0.03], [0, 90, 0]));

  const root = new THREE.Group();
  root.add(bank.make(r, owner, 'arco'));
  const sg = new THREE.BufferGeometry();
  sg.setAttribute('position', new THREE.Float32BufferAttribute([0, BOW.tip, BOW.rest, 0, BOW.nock, BOW.rest, 0, -BOW.tip, BOW.rest], 3));
  const string = new THREE.Line(sg, new THREE.LineBasicMaterial({ color: '#fff3c9' }));
  string.raycast = () => undefined;
  root.add(string);
  const pos = sg.getAttribute('position') as THREE.BufferAttribute;
  const apply = (ch: Channels) => {
    pos.setZ(1, BOW.rest - BOW.draw * ch.draw);
    pos.needsUpdate = true;
  };
  return { root, apply };
}

export function buildArrow(bank: MaterialBank, owner: string): BuiltPiece {
  const r = new Rigid();
  r.add(new THREE.CylinderGeometry(0.0065, 0.0065, 0.84, 10), 'trim', mat4([0, 0, 0.44], [90, 0, 0]));
  const head = plate(arrowheadShape(0.13, 0.056), 0.008);
  const toZ = mat4([0, 0, 0], [90, 0, 0]);
  r.add(head, 'pale', mat4([0, 0, 0.84]).multiply(toZ));
  r.add(head, 'pale', mat4([0, 0, 0.84], [0, 0, 90]).multiply(toZ));
  r.add(new THREE.TorusGeometry(0.011, 0.004, 8, 16), 'gold', mat4([0, 0, 0.8]));
  r.add(new THREE.TorusGeometry(0.009, 0.003, 8, 16), 'gold', mat4([0, 0, 0.06]));
  for (let k = 0; k < 3; k++) {
    r.add(plate(leafShape(0.11, 0.036), 0.004), 'gold', mat4([0, 0, 0], [0, 0, k * 120]).multiply(mat4([0.017, 0, 0.03])).multiply(toZ));
  }
  r.add(new THREE.SphereGeometry(0.009, 10, 8), 'trim');
  return { root: bank.make(r, owner, 'flecha') };
}
