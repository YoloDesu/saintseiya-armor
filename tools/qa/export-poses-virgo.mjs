// Exports the classic Virgo's poses (Object and Worn forms) to JSON, as export-poses.mjs does for
// Sagittarius, so Blender assembles a whole form exactly as the viewer does (tools/blender/live.py
// assemble(), qa_crossings.py --build build_virgo).
//
//   node tools/qa/export-poses-virgo.mjs [tmp/poses-virgo.json]
//
// Matrices are column-major three.js 4x4 (y up). Right-side parts ("-d") carry the mirror.
import { build } from 'esbuild';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const out = resolve(process.argv[2] ?? 'tmp/poses-virgo.json');

const entry = `
import * as THREE from 'three';
import * as V from './src/app/cloths/virgo/model/virgo.model';
import { jointDelta } from './src/app/three/glb-library';

const model = V.makeModel(true);
const form = (mode) => {
  const ch = model.channels[mode];
  const matrix = (o) => { o.updateMatrix(); return o.matrix.toArray(); };
  return {
    parts: model.pieces.filter((p) => !p.poses[mode].hidden).map(({ id, poses }) => {
      const { p, q, s } = poses[mode];
      const m = new THREE.Matrix4().compose(p, q, s);
      if (id.endsWith('-d')) m.scale(new THREE.Vector3(-1, 1, 1));
      return [id, m.toArray()];
    }),
    // each articulated child as the viewer drives it with this form's channels (glb-library.ts jointed())
    joints: Object.fromEntries(Object.entries(V.JOINTS).map(([part, sets]) => {
      const names = [...new Set(Object.values(sets).flatMap((j) => Object.keys(j)))];
      return [part, Object.fromEntries(names.map((name) => {
        const { p, q } = jointDelta(sets, name, ch);
        const o = new THREE.Object3D();
        o.position.copy(p);
        o.quaternion.copy(q);
        return [name, matrix(o)];
      }))];
    })),
  };
};
export default { object: form('object'), worn: form('worn') };
`;

const { outputFiles } = await build({
  stdin: { contents: entry, resolveDir: root, loader: 'ts' },
  bundle: true, write: false, platform: 'node', format: 'esm', logLevel: 'error',
});
// from a file, not a data: URL: three's DRACOLoader resolves its decoder paths against import.meta.url
mkdirSync(dirname(out), { recursive: true });
const bundle = resolve(dirname(out), '.export-poses-virgo.mjs');
writeFileSync(bundle, outputFiles[0].contents);
const { default: poses } = await import(pathToFileURL(bundle).href);
rmSync(bundle);
writeFileSync(out, JSON.stringify(poses));
console.log(`poses: ${poses.object.parts.length} object, ${poses.worn.parts.length} worn -> ${out}`);
