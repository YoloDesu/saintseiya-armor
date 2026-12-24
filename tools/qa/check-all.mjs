// Every check that needs no browser, at the same time: about 90 s instead of 4 min one after the other.
//
//   node tools/qa/check-all.mjs [--publish] [--from tmp/build]
//        [--base <old full.glb> [--expect node,node]] [--base-lite <old lite.glb> [--expect-lite node,node]]
//
//   --publish    copies the full and lite GLBs of --from (build-all.mjs) into public/models first
//   --base       compares the published full GLB with an older one (tools/qa/glb_diff.py): the nodes
//                outside --expect must not change. Keep the old one with
//                git show HEAD:public/models/sagittarius-classic.glb > tmp/build/head.glb
//
// Always: the poses are exported (tmp/poses.json), then the totem's stance (stance_check.py), the
// auditor's and the kit's tests, the unit tests and the site build run side by side. Logs go to
// tmp/check/<name>.log. Exits 1 if any check fails. The visual QA (viewer-shots.mjs) needs the site
// build and runs after this one.
import { spawn } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { copyFile, mkdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { blenderPath, blenderPython } from './blender-path.mjs';

const args = process.argv.slice(2);
const opt = (name, fallback) => (args.includes(name) ? args[args.indexOf(name) + 1] : fallback);
const from = opt('--from', 'tmp/build');
const logs = path.resolve('tmp/check');
const FULL = 'public/models/sagittarius-classic.glb';
const LITE = 'public/models/sagittarius-classic-lite.glb';
const blender = blenderPath();
const BL = (script, ...rest) => [blender, ['-b', '--factory-startup', '--python-exit-code', '1', '-P', script, ...(rest.length ? ['--', ...rest] : [])]];
await mkdir(logs, { recursive: true });

function run(name, [cmd, argv], shell = false) {
  return new Promise((resolve) => {
    const log = path.join(logs, `${name}.log`);
    const file = createWriteStream(log);
    const t0 = Date.now();
    // a shell command goes as one string: Node refuses to pass separate arguments to a shell
    const child = shell ? spawn([cmd, ...argv].join(' '), { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true, shell })
      : spawn(cmd, argv, { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
    child.stdout.pipe(file);
    child.stderr.pipe(file);
    child.on('error', (e) => file.write(String(e)));
    child.on('close', (code) => file.end(() => resolve({ name, code: code ?? 1, log, seconds: (Date.now() - t0) / 1000 })));
  });
}

if (args.includes('--publish')) {
  for (const target of [FULL, LITE]) await copyFile(path.join(from, path.basename(target)), target);
  console.log(`published ${FULL} and ${LITE} from ${from}`);
}
const poses = await run('poses', [process.execPath, ['tools/qa/export-poses.mjs', 'tmp/poses.json']]);
if (poses.code !== 0) {
  console.error(`exporting the poses failed: see ${poses.log}`);
  process.exit(1);
}

const jobs = [];
const python = blenderPython(blender);
if (args.includes('--base')) {
  jobs.push(run('diff-full', [python, ['-I', 'tools/qa/glb_diff.py', opt('--base'), FULL, '--expect', opt('--expect', '')]]));
}
if (args.includes('--base-lite')) {
  jobs.push(run('diff-lite', [python, ['-I', 'tools/qa/glb_diff.py', opt('--base-lite'), LITE, '--expect', opt('--expect-lite', opt('--expect', ''))]]));
}
jobs.push(
  run('stance', BL('tools/blender/stance_check.py', LITE, 'tmp/poses.json')),
  run('audit-tests', BL('tools/blender/tests/test_audit.py')),
  run('kit-tests', BL('tools/blender/tests/test_kit.py')),
  run('unit-tests', ['npx', ['ng', 'test', '--watch=false']], true),
  run('site-build', ['npm', ['run', 'build']], true),
);
const results = await Promise.all(jobs);

const KEY = /\[stance\]|^Ran |^OK|FAILED|Tests\s|changed nodes|total triangles|unexpected|Application bundle|error/i;
let failed = 0;
for (const { name, code, log, seconds } of results) {
  const lines = (await readFile(log, 'utf8')).replace(/\x1b\[[0-9;]*m/g, '').split(/\r?\n/).filter((l) => KEY.test(l));
  console.log(`${code === 0 ? 'ok  ' : 'FAIL'} ${name.padEnd(12)} ${seconds.toFixed(0).padStart(4)} s  ${lines.slice(-2).map((l) => l.trim().slice(0, 110)).join(' | ')}`);
  if (code !== 0) failed++;
}
console.log(failed ? `${failed} check(s) failed: logs in ${path.relative(process.cwd(), logs)}` : 'all checks passed');
process.exit(failed ? 1 : 0);
