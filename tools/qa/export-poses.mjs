// Exports the site's poses (Object and Worn forms) to JSON, so Blender can assemble a whole form
// exactly as the viewer does: tools/blender/live.py assemble() and tools/blender/stance_check.py.
//
//   node tools/qa/export-poses.mjs [tmp/poses.json]
//
// Matrices are column-major three.js 4x4 (y up). Right-side parts ("-d") carry the mirror. The totem's
// turn toward the camera (FACING) is left out: in Blender the horse faces +x, as frame.py builds it.
import { build } from 'esbuild';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const out = resolve(process.argv[2] ?? 'tmp/poses.json');

const entry = `
import * as THREE from 'three';
import * as S from './src/app/cloths/sagittarius/model/sagittarius.model';
import { wingPose, jointDelta, FEATHERS, SECONDARIES } from './src/app/cloths/sagittarius/model/detailed';
import { BOW } from './src/app/cloths/sagittarius/model/pieces';

const model = S.makeModel(true);
const form = (mode) => {
  const ch = model.channels[mode];
  const { wings, draw } = ch;
  const arm = new THREE.Object3D();
  const primary = Array.from({ length: FEATHERS }, () => new THREE.Object3D());
  const secondary = Array.from({ length: SECONDARIES }, () => new THREE.Object3D());
  wingPose(arm, primary, secondary, wings);
  const matrix = (o) => { o.updateMatrix(); return o.matrix.toArray(); };
  const shown = model.pieces.filter((p) => !p.poses[mode].hidden);
  return {
    parts: shown.map(({ id, poses }) => {
      const { p, q, s } = poses[mode];
      const m = new THREE.Matrix4().compose(p, q, s);
      if (mode === 'object') m.premultiply(new THREE.Matrix4().makeRotationFromQuaternion(S.FACING.q).invert());
      if (id.endsWith('-d')) m.scale(new THREE.Vector3(-1, 1, 1));
      return [id, m.toArray()];
    }),
    wing: {
      asa_braco: matrix(arm),
      ...Object.fromEntries(primary.map((o, i) => ['asa_pena' + i, matrix(o)])),
      ...Object.fromEntries(secondary.map((o, i) => ['asa_sec' + i, matrix(o)])),
    },
    // each articulated child as the viewer drives it with this form's channels (detailed.ts jointed())
    joints: Object.fromEntries(Object.entries(S.JOINTS).map(([part, sets]) => {
      const names = [...new Set(Object.values(sets).flatMap((j) => Object.keys(j)))];
      return [part, Object.fromEntries(names.map((name) => {
        const { p, q } = jointDelta(sets, name, ch);
        const o = new THREE.Object3D();
        o.position.copy(p);
        o.quaternion.copy(q);
        return [name, matrix(o)];
      }))];
    })),
    string: [[0, BOW.tip, BOW.rest], [0, BOW.nock, BOW.rest - BOW.draw * draw], [0, -BOW.tip, BOW.rest]],
  };
};
const at = (v) => v.toArray();
export default {
  object: form('object'),
  worn: form('worn'),
  archer: {
    head: at(S.head), aim: at(S.aim), nock: at(S.nock), grip: at(S.grip),
    shoulderL: at(S.shoulderL), elbowL: at(S.elbowL), wristL: at(S.wristL),
    shoulderR: at(S.shoulderR), elbowR: at(S.elbowR), wristR: at(S.wristR),
  },
  wornArcher: Object.fromEntries(['head', 'aim', 'nock', 'grip', 'shoulderL', 'elbowL', 'wristL', 'handL', 'shoulderR', 'elbowR', 'wristR']
    .map((k) => [k, at(S.WORN_ARCHER[k])])),
  reach: [S.UPPER_ARM, S.FOREARM],
};
`;

const { outputFiles } = await build({
  stdin: { contents: entry, resolveDir: root, loader: 'ts' },
  bundle: true, write: false, platform: 'node', format: 'esm', logLevel: 'error',
});
const { default: poses } = await import(
  'data:text/javascript;base64,' + Buffer.from(outputFiles[0].contents).toString('base64'));
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify(poses));
console.log(`poses: ${poses.object.parts.length} object, ${poses.worn.parts.length} worn -> ${out}`);
