// The Pandora box that carries a cloth: a gold chest with a hinged lid and a front panel that
// drops open. It rises from the pedestal for the box form and sinks away for the others.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { circleShape, mat4, plate, polyline, tube } from './kit/geometry';
import { type MaterialBank, Rigid } from './materials';
import type { BoxParts } from './model';

export const BOX = { w: 0.62, h: 0.82, d: 0.46 };

export class PandoraBox {
  readonly root = new THREE.Group();
  private readonly lidPivot = new THREE.Group();
  private readonly frontPivot = new THREE.Group();
  private readonly body: THREE.Object3D;
  presence = 1;
  open = 0;
  explode = 0;
  private frontY = 0.04;

  constructor(bank: MaterialBank, emblem: THREE.BufferGeometry[], parts: BoxParts | null = null) {
    const { w, h, d } = BOX;
    if (parts) {
      for (const p of [parts.body, parts.lid, parts.front]) bank.adopt(p, 'box');
      this.body = parts.body;
      this.root.add(parts.body);
      this.lidPivot.position.set(0, h, -d / 2);
      this.lidPivot.add(parts.lid);
      this.root.add(this.lidPivot);
      this.frontPivot.position.set(0, 0.045, d / 2);
      this.frontY = 0.045;
      this.frontPivot.add(parts.front);
      this.root.add(this.frontPivot);
      this.update();
      return;
    }
    const t = 0.03;
    const slab = (x: number, y: number, z: number) => new RoundedBoxGeometry(x, y, z, 2, 0.008);

    const body = new Rigid();
    body.add(slab(w, 0.04, d), 'gold', mat4([0, 0.02, 0]));
    body.add(slab(w, h - 0.04, t), 'gold', mat4([0, h / 2, -d / 2 + t / 2]));
    for (const sx of [1, -1]) {
      body.add(slab(t, h - 0.04, d - t), 'gold', mat4([sx * (w / 2 - t / 2), h / 2, t / 2]));
      body.add(new THREE.TorusGeometry(0.06, 0.012, 10, 24), 'trim', mat4([sx * (w / 2 + 0.012), h * 0.62, 0], [0, 90, 0]));
      body.add(new THREE.CylinderGeometry(0.02, 0.02, 0.05, 12), 'trim', mat4([sx * (w / 2 + 0.008), h * 0.62 + 0.06, 0], [0, 0, 90]));
    }
    for (const [sx, sz] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) {
      body.add(new THREE.CylinderGeometry(0.022, 0.022, h, 12), 'trim', mat4([sx * w / 2, h / 2, sz * d / 2]));
      body.add(new THREE.SphereGeometry(0.03, 12, 10), 'pale', mat4([sx * w / 2, 0.02, sz * d / 2]));
    }
    const liner = new THREE.PlaneGeometry(1, 1);
    body.add(liner, 'dark', mat4([0, h / 2, -d / 2 + t + 0.002], [0, 0, 0], [w - 2 * t, h - 0.06, 1]));
    body.add(liner, 'dark', mat4([0, 0.042, t / 2], [-90, 0, 0], [w - 2 * t, d - t, 1]));
    for (const sx of [1, -1]) body.add(liner, 'dark', mat4([sx * (w / 2 - t - 0.002), h / 2, t / 2], [0, -sx * 90, 0], [d - t, h - 0.06, 1]));
    this.body = bank.make(body, 'box', 'corpo');
    this.root.add(this.body);

    const lid = new Rigid();
    lid.add(slab(w + 0.03, 0.05, d + 0.03), 'gold', mat4([0, 0.025, d / 2]));
    lid.add(slab(w * 0.72, 0.03, d * 0.66), 'trim', mat4([0, 0.06, d / 2]));
    lid.add(slab(w * 0.42, 0.03, d * 0.36), 'pale', mat4([0, 0.085, d / 2]));
    const rim = (sw: number, sd: number, y: number) => {
      const pts = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => new THREE.Vector3((a * sw) / 2, y, d / 2 + (b * sd) / 2));
      return tube(polyline(pts), 0.006, true, 6, 1);
    };
    lid.add(rim(w * 0.86, d * 0.82, 0.052), 'trim');
    this.lidPivot.position.set(0, h, -d / 2);
    this.lidPivot.add(bank.make(lid, 'box', 'tampa'));
    this.root.add(this.lidPivot);

    const front = new Rigid();
    const fh = h - 0.04;
    front.add(slab(w, fh, t), 'gold', mat4([0, fh / 2, -t / 2]));
    const frame = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => new THREE.Vector3(a * (w / 2 - 0.05), fh / 2 + b * (fh / 2 - 0.05), 0.004));
    front.add(tube(polyline(frame), 0.007, true, 6, 1), 'trim');
    front.add(plate(circleShape(0.17, 0.15), 0.02), 'trim', mat4([0, fh * 0.55, 0.008]));
    front.add(plate(circleShape(0.15), 0.01), 'gold', mat4([0, fh * 0.55, 0.004]));
    front.addAll(emblem, 'pale', mat4([0, fh * 0.55, 0.014]));
    for (const [sx, sy] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) {
      front.add(new THREE.SphereGeometry(0.016, 10, 8), 'pale', mat4([sx * (w / 2 - 0.05), fh / 2 + sy * (fh / 2 - 0.05), 0.006]));
    }
    this.frontPivot.position.set(0, this.frontY, d / 2);
    this.frontPivot.add(bank.make(front, 'box', 'frente'));
    this.root.add(this.frontPivot);
    this.update();
  }

  /** Interior centre, where the folded cloth waits. */
  get heart(): THREE.Vector3 {
    return new THREE.Vector3(0, BOX.h * 0.5, 0);
  }

  update() {
    const sink = 1 - this.presence;
    this.root.position.y = -sink * (BOX.h + 0.8);
    this.root.visible = this.presence > 0.005;
    const e = this.explode;
    this.lidPivot.rotation.x = -this.open * 1.95;
    this.lidPivot.position.y = BOX.h + e * 0.45;
    this.lidPivot.position.z = -BOX.d / 2 - e * 0.1;
    this.frontPivot.rotation.x = this.open * 1.4;
    this.frontPivot.position.z = BOX.d / 2 + e * 0.4;
    this.body.position.z = -e * 0.15;
  }
}
