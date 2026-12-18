// Decodes every primitive of a GLB with the site's own Draco decoder (public/draco) and reports,
// per node and primitive: whether it is Draco-compressed, the quantization of POSITION, NORMAL and
// COLOR_0 read from the Draco stream (bits, origin and range: the proof of compression and the
// exact grid step), vertex and triangle counts, and the stored normals that are zero, short or
// not finite. Uncompressed primitives are read straight from their accessors.
//
//   node tools/qa/glb_decode_check.cjs <file.glb>      -> JSON on stdout
//
// Used by tools/blender/armorkit/glb_audit.py (stage 3 of the audit): Blender's importer replaces
// zero normals with face normals, so they can only be seen in the file itself.
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..', '..');
const decoderFactory = require(path.join(root, 'public', 'draco', 'draco_wasm_wrapper.js'));

function readGlb(file) {
  const b = fs.readFileSync(file);
  if (b.readUInt32LE(0) !== 0x46546c67) throw new Error(`${file}: not a GLB`);
  const jsonLen = b.readUInt32LE(12);
  const json = JSON.parse(b.subarray(20, 20 + jsonLen).toString('utf8'));
  const binStart = 20 + jsonLen + 8;
  return { b, json, binStart };
}

const COMPONENTS = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };
const ARRAYS = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const NORM = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };

function readAccessor({ b, json, binStart }, index) {
  const a = json.accessors[index];
  const v = json.bufferViews[a.bufferView];
  const n = COMPONENTS[a.type];
  const T = ARRAYS[a.componentType];
  const stride = v.byteStride || T.BYTES_PER_ELEMENT * n;
  const base = binStart + (v.byteOffset || 0) + (a.byteOffset || 0);
  const out = new Float64Array(a.count * n);
  const dv = new DataView(b.buffer, b.byteOffset);
  for (let i = 0; i < a.count; i++) {
    for (let k = 0; k < n; k++) {
      const off = base + i * stride + k * T.BYTES_PER_ELEMENT;
      let x;
      switch (a.componentType) {
        case 5126: x = dv.getFloat32(off, true); break;
        case 5125: x = dv.getUint32(off, true); break;
        case 5123: x = dv.getUint16(off, true); break;
        case 5122: x = dv.getInt16(off, true); break;
        case 5121: x = dv.getUint8(off); break;
        default: x = dv.getInt8(off);
      }
      out[i * n + k] = a.normalized && NORM[a.componentType] ? x / NORM[a.componentType] : x;
    }
  }
  return { data: out, n, count: a.count };
}

function normalStats(data, n) {
  let zero = 0, short = 0, nonfinite = 0;
  for (let i = 0; i < data.length; i += n) {
    const x = data[i], y = data[i + 1], z = data[i + 2];
    if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) { nonfinite++; continue; }
    const l2 = x * x + y * y + z * z;
    if (l2 < 1e-12) zero++;
    else if (l2 < 0.25) short++;
  }
  return { zero, short, nonfinite };
}

decoderFactory({ wasmBinary: fs.readFileSync(path.join(root, 'public', 'draco', 'draco_decoder.wasm')) }).then((m) => {
  const file = process.argv[2];
  const glb = readGlb(file);
  const { json } = glb;
  const out = { file: path.basename(file), nodes: {} };
  for (const node of json.nodes || []) {
    if (node.mesh == null) continue;
    const prims = [];
    for (const p of json.meshes[node.mesh].primitives) {
      const material = p.material != null ? json.materials[p.material].name : null;
      const ext = p.extensions && p.extensions.KHR_draco_mesh_compression;
      const rec = { material, draco: !!ext, quant: {}, verts: 0, tris: 0, normals: null };
      if (!ext) {
        const pos = readAccessor(glb, p.attributes.POSITION);
        rec.verts = pos.count;
        rec.tris = p.indices != null ? json.accessors[p.indices].count / 3 : pos.count / 3;
        if (p.attributes.NORMAL != null) {
          const nrm = readAccessor(glb, p.attributes.NORMAL);
          rec.normals = normalStats(nrm.data, nrm.n);
        }
        prims.push(rec);
        continue;
      }
      const view = json.bufferViews[ext.bufferView];
      const start = glb.binStart + (view.byteOffset || 0);
      const bytes = new Int8Array(glb.b.buffer, glb.b.byteOffset + start, view.byteLength);
      for (const skip of [true, false]) {
        const d = new m.Decoder();
        const geo = new m.Mesh();
        if (skip) for (const t of [m.POSITION, m.NORMAL, m.COLOR, m.GENERIC]) d.SkipAttributeTransform(t);
        const status = d.DecodeArrayToMesh(bytes, bytes.length, geo);
        if (!status.ok()) throw new Error(`${node.name}: Draco decode failed: ${status.error_msg()}`);
        rec.verts = geo.num_points();
        rec.tris = geo.num_faces();
        for (const key of Object.keys(ext.attributes)) {
          const att = d.GetAttributeByUniqueId(geo, ext.attributes[key]);
          if (skip) {
            if (key === 'NORMAL') {
              const t = new m.AttributeOctahedronTransform();
              if (t.InitFromAttribute(att)) rec.quant[key] = { bits: t.quantization_bits(), encoding: 'octahedron' };
              m.destroy(t);
            } else {
              const t = new m.AttributeQuantizationTransform();
              if (t.InitFromAttribute(att)) {
                const nc = att.num_components();
                const min = [];
                for (let k = 0; k < nc; k++) min.push(t.min_value(k));
                rec.quant[key] = { bits: t.quantization_bits(), min, range: t.range() };
              }
              m.destroy(t);
            }
          } else if (key === 'NORMAL') {
            const nc = att.num_components();
            const size = rec.verts * nc * 4;
            const ptr = m._malloc(size);
            d.GetAttributeDataArrayForAllPoints(geo, att, m.DT_FLOAT32, size, ptr);
            const arr = new Float64Array(new Float32Array(m.HEAPF32.buffer, ptr, size / 4));
            m._free(ptr);
            rec.normals = normalStats(arr, nc);
          }
        }
        m.destroy(geo);
        m.destroy(d);
      }
      prims.push(rec);
    }
    out.nodes[node.name] = prims;
  }
  process.stdout.write(JSON.stringify(out));
});
