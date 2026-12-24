// Procedural geometry vocabulary shared by every cloth: elliptic lathe shells, extruded plates,
// tubes along surfaces and a few 2D shapes. Units are metres; +y is up, +z is the front.
import * as THREE from 'three';

export const DEG = Math.PI / 180;
export type V3 = [number, number, number];

export function mat4(p: V3 = [0, 0, 0], rDeg: V3 = [0, 0, 0], s: number | V3 = 1): THREE.Matrix4 {
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(rDeg[0] * DEG, rDeg[1] * DEG, rDeg[2] * DEG));
  const sc = typeof s === 'number' ? new THREE.Vector3(s, s, s) : new THREE.Vector3(...s);
  return new THREE.Matrix4().compose(new THREE.Vector3(...p), q, sc);
}

// ---------- shells ----------

export interface ShellOpts {
  /** [y, radius] pairs, listed bottom to top. */
  profile: Array<[number, number]>;
  rx?: number;
  rz?: number;
  /** Angle range in degrees around +y; 0 faces +z, 90 faces +x. */
  t0?: number;
  t1?: number;
  seg?: number;
  sub?: number;
  deform?: (p: THREE.Vector3, u: number, v: number) => void;
}

export interface Shell {
  geo: THREE.BufferGeometry;
  /** Point on the surface at (u, v), pushed `lift` metres along the outward normal. */
  at(u: number, v: number, lift?: number): THREE.Vector3;
}

export function shell(o: ShellOpts): Shell {
  const rx = o.rx ?? 1;
  const rz = o.rz ?? 1;
  const t0 = (o.t0 ?? -180) * DEG;
  const t1 = (o.t1 ?? 180) * DEG;
  const seg = o.seg ?? 40;
  const sub = o.sub ?? 24;
  const closed = Math.abs(t1 - t0) >= Math.PI * 2 - 1e-6;
  const curve = new THREE.SplineCurve(o.profile.map(([y, r]) => new THREE.Vector2(r, y)));

  const point = (u: number, v: number, out = new THREE.Vector3()) => {
    const pr = curve.getPoint(Math.min(1, Math.max(0, v)));
    const th = t0 + (t1 - t0) * u;
    out.set(pr.x * rx * Math.sin(th), pr.y, pr.x * rz * Math.cos(th));
    o.deform?.(out, u, v);
    return out;
  };

  const pos: number[] = [];
  const uv: number[] = [];
  const idx: number[] = [];
  const tmp = new THREE.Vector3();
  for (let i = 0; i <= sub; i++) {
    for (let j = 0; j <= seg; j++) {
      point(j / seg, i / sub, tmp);
      pos.push(tmp.x, tmp.y, tmp.z);
      uv.push(j / seg, i / sub);
    }
  }
  for (let i = 0; i < sub; i++) {
    for (let j = 0; j < seg; j++) {
      const a = i * (seg + 1) + j;
      const b = a + 1;
      const c = a + seg + 1;
      const d = c + 1;
      idx.push(a, b, d, a, d, c);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx);
  geo.computeVertexNormals();

  // Outward orientation: compare a middle normal with the radial direction.
  const mid = Math.floor(sub / 2) * (seg + 1) + Math.floor(seg / 2);
  const n = new THREE.Vector3().fromBufferAttribute(geo.getAttribute('normal') as THREE.BufferAttribute, mid);
  const p = new THREE.Vector3().fromBufferAttribute(geo.getAttribute('position') as THREE.BufferAttribute, mid);
  const sign = n.x * p.x + n.z * p.z < 0 ? -1 : 1;
  if (sign < 0) {
    for (let k = 0; k < idx.length; k += 3) [idx[k + 1], idx[k + 2]] = [idx[k + 2], idx[k + 1]];
    geo.setIndex(idx);
    geo.computeVertexNormals();
  }
  if (closed) averageSeam(geo, seg, sub);

  const at = (u: number, v: number, lift = 0) => {
    const e = 1e-3;
    const p0 = point(u, v);
    if (!lift) return p0;
    const du = point(Math.min(1, u + e), v).sub(point(Math.max(0, u - e), v));
    const dv = point(u, Math.min(1, v + e)).sub(point(u, Math.max(0, v - e)));
    const nn = du.cross(dv).normalize().multiplyScalar(sign * lift);
    return p0.add(nn);
  };
  return { geo, at };
}

function averageSeam(geo: THREE.BufferGeometry, seg: number, sub: number) {
  const nrm = geo.getAttribute('normal') as THREE.BufferAttribute;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  for (let i = 0; i <= sub; i++) {
    const i0 = i * (seg + 1);
    const i1 = i0 + seg;
    a.fromBufferAttribute(nrm, i0);
    b.fromBufferAttribute(nrm, i1);
    a.add(b).normalize();
    nrm.setXYZ(i0, a.x, a.y, a.z);
    nrm.setXYZ(i1, a.x, a.y, a.z);
  }
  nrm.needsUpdate = true;
}

// ---------- tubes ----------

export function tube(points: THREE.Vector3[], r: number, closed = false, radial = 6, smooth = 3): THREE.BufferGeometry {
  const curve = new THREE.CatmullRomCurve3(points, closed, 'centripetal');
  return new THREE.TubeGeometry(curve, Math.max(8, points.length * smooth), r, radial, closed);
}

/** Densifies a polyline so a Catmull-Rom tube through it keeps straight edges. */
export function polyline(corners: THREE.Vector3[], closed = true, perEdge = 10): THREE.Vector3[] {
  const out: THREE.Vector3[] = [];
  const n = corners.length;
  const edges = closed ? n : n - 1;
  for (let i = 0; i < edges; i++) {
    const a = corners[i];
    const b = corners[(i + 1) % n];
    for (let k = 0; k < perEdge; k++) out.push(a.clone().lerp(b, k / perEdge));
  }
  if (!closed) out.push(corners[n - 1].clone());
  return out;
}

/** Raised line following a shell along a list of (u, v) points. */
export function groove(s: Shell, uv: Array<[number, number]>, r = 0.0035, lift = 0.002): THREE.BufferGeometry {
  return tube(uv.map(([u, v]) => s.at(u, v, lift + r * 0.5)), r, false, 5, 4);
}

/** Rim along a constant-v row (0 = bottom edge, 1 = top edge). */
export function rimRow(s: Shell, v: number, r = 0.006, u0 = 0, u1 = 1, n = 40): THREE.BufferGeometry {
  const pts: THREE.Vector3[] = [];
  for (let i = 0; i <= n; i++) pts.push(s.at(u0 + ((u1 - u0) * i) / n, v));
  const closed = u0 === 0 && u1 === 1 && pts[0].distanceTo(pts[n]) < 1e-4;
  if (closed) pts.pop();
  return tube(pts, r, closed, 6, 2);
}

/** Rim along a constant-u column (side edge). */
export function rimCol(s: Shell, u: number, r = 0.006, v0 = 0, v1 = 1, n = 20): THREE.BufferGeometry {
  const pts: THREE.Vector3[] = [];
  for (let i = 0; i <= n; i++) pts.push(s.at(u, v0 + ((v1 - v0) * i) / n));
  return tube(pts, r, false, 6, 2);
}

// ---------- plates ----------

export function plate(shape: THREE.Shape, depth: number, bevel = Math.min(0.005, depth * 0.45), curveSegments = 10): THREE.BufferGeometry {
  const g = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: bevel > 0,
    bevelThickness: bevel,
    bevelSize: bevel * 0.8,
    bevelSegments: 2,
    curveSegments,
  });
  g.translate(0, 0, -depth / 2);
  g.clearGroups();
  return g;
}

/** Wraps a flat plate (in xy, thickness z) around a vertical cylinder of radius R behind it. */
export function bendY(geo: THREE.BufferGeometry, R: number): THREE.BufferGeometry {
  const p = geo.getAttribute('position') as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i);
    const z = p.getZ(i);
    const a = x / R;
    p.setXYZ(i, (R + z) * Math.sin(a), p.getY(i), (R + z) * Math.cos(a) - R);
  }
  p.needsUpdate = true;
  geo.computeVertexNormals();
  return geo;
}

/** Curls a plate along its length (y) around a horizontal axis of radius R behind it. */
export function bendX(geo: THREE.BufferGeometry, R: number): THREE.BufferGeometry {
  const p = geo.getAttribute('position') as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i);
    const z = p.getZ(i);
    const a = y / R;
    p.setXYZ(i, p.getX(i), (R + z) * Math.sin(a), (R + z) * Math.cos(a) - R);
  }
  p.needsUpdate = true;
  geo.computeVertexNormals();
  return geo;
}

/** Mirrors across x = 0, keeping faces wound outward. */
export function mirrorX(geo: THREE.BufferGeometry): THREE.BufferGeometry {
  const g = geo.index ? geo.toNonIndexed() : geo.clone();
  g.applyMatrix4(new THREE.Matrix4().makeScale(-1, 1, 1));
  for (const name of Object.keys(g.attributes)) {
    const a = g.getAttribute(name) as THREE.BufferAttribute;
    const n = a.itemSize;
    const arr = a.array as Float32Array;
    for (let t = 0; t < a.count; t += 3) {
      for (let k = 0; k < n; k++) {
        const i1 = (t + 1) * n + k;
        const i2 = (t + 2) * n + k;
        [arr[i1], arr[i2]] = [arr[i2], arr[i1]];
      }
    }
    a.needsUpdate = true;
  }
  return g;
}

// ---------- shapes (2D, built pointing +y) ----------

export function leafShape(len: number, w: number, root = 0.4): THREE.Shape {
  const s = new THREE.Shape();
  s.moveTo(-w * root, 0);
  s.quadraticCurveTo(-w * 0.62, len * 0.42, -w * 0.38, len * 0.78);
  s.quadraticCurveTo(-w * 0.18, len * 0.96, 0, len);
  s.quadraticCurveTo(w * 0.26, len * 0.86, w * 0.5, len * 0.55);
  s.quadraticCurveTo(w * 0.6, len * 0.2, w * root, 0);
  s.lineTo(-w * root, 0);
  return s;
}

/** Pointed fin with concave flanks (helmet crests, flares). */
export function bladeShape(len: number, w: number): THREE.Shape {
  const s = new THREE.Shape();
  s.moveTo(-w / 2, 0);
  s.quadraticCurveTo(-w * 0.12, len * 0.35, 0, len);
  s.quadraticCurveTo(w * 0.12, len * 0.35, w / 2, 0);
  s.quadraticCurveTo(0, len * 0.08, -w / 2, 0);
  return s;
}

export function arrowheadShape(len: number, w: number): THREE.Shape {
  const s = new THREE.Shape();
  s.moveTo(0, 0);
  s.lineTo(-w / 2, len * 0.28);
  s.quadraticCurveTo(-w * 0.12, len * 0.6, 0, len);
  s.quadraticCurveTo(w * 0.12, len * 0.6, w / 2, len * 0.28);
  s.lineTo(0, 0);
  return s;
}

export function polyShape(pts: Array<[number, number]>, smooth = false): THREE.Shape {
  const s = new THREE.Shape();
  if (smooth) {
    s.moveTo(pts[0][0], pts[0][1]);
    s.splineThru(pts.slice(1).map(([x, y]) => new THREE.Vector2(x, y)));
    s.closePath();
  } else {
    pts.forEach(([x, y], i) => (i ? s.lineTo(x, y) : s.moveTo(x, y)));
    s.closePath();
  }
  return s;
}

export function circleShape(r: number, holeR = 0): THREE.Shape {
  const s = new THREE.Shape();
  s.absarc(0, 0, r, 0, Math.PI * 2, false);
  if (holeR > 0) {
    const h = new THREE.Path();
    h.absarc(0, 0, holeR, 0, Math.PI * 2, true);
    s.holes.push(h);
  }
  return s;
}

/** Sagittarius glyph (arrow with a crossbar) as a set of thin bars, for reliefs. */
export function sagittariusGlyph(size: number, depth: number, bar = 0.11): THREE.BufferGeometry[] {
  const w = size * bar;
  const out: THREE.BufferGeometry[] = [];
  const shaft = plate(polyShape([[-w / 2, 0], [w / 2, 0], [w / 2, size], [-w / 2, size]]), depth, depth * 0.3);
  shaft.applyMatrix4(mat4([0, 0, 0], [0, 0, -45]).premultiply(mat4([-size * 0.32, -size * 0.32, 0])));
  out.push(shaft);
  const head = plate(arrowheadShape(size * 0.42, size * 0.42), depth, depth * 0.3);
  head.applyMatrix4(mat4([size * 0.2, size * 0.2, 0], [0, 0, -45]));
  out.push(head);
  const cross = plate(polyShape([[-size * 0.28, -w / 2], [size * 0.28, -w / 2], [size * 0.28, w / 2], [-size * 0.28, w / 2]]), depth, depth * 0.3);
  cross.applyMatrix4(mat4([-size * 0.06, -size * 0.06, 0], [0, 0, 45]));
  out.push(cross);
  return out;
}

/** Virgo glyph (an m whose last stem ends in a loop crossing it), as tubes, for reliefs. */
export function virgoGlyph(size: number, depth: number, bar = 0.075): THREE.BufferGeometry[] {
  const r = size * bar * 0.5;
  const at = (pts: Array<[number, number]>) => pts.map(([x, y]) => new THREE.Vector3(x * size, y * size, depth * 0.5));
  const arch = (x0: number, x1: number, top: number, bottom: number, n = 10): Array<[number, number]> => {
    const out: Array<[number, number]> = [[x0, bottom]];
    for (let i = 0; i <= n; i++) {
      const a = Math.PI * (1 - i / n);
      out.push([(x0 + x1) / 2 + ((x1 - x0) / 2) * Math.cos(a), top + ((x1 - x0) / 2) * Math.sin(a) * 0.9]);
    }
    return out;
  };
  const stems = [
    at([[-0.42, -0.42], [-0.42, 0.2]]),
    at([...arch(-0.42, -0.14, 0.2, 0.2).slice(1), [-0.14, -0.42]]),
    at([...arch(-0.14, 0.14, 0.2, 0.2).slice(1), [0.14, -0.3], [0.17, -0.42], [0.3, -0.48]]),
    // the loop: off the last stem, out to the right and back across it
    at([[0.14, -0.1], [0.3, 0.02], [0.42, -0.08], [0.34, -0.26], [0.12, -0.36], [-0.02, -0.5]]),
  ];
  return stems.map((p) => tube(p, r, false, 8, 6));
}
