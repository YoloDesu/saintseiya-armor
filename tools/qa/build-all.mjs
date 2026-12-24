// Builds the three levels of detail of the classic Sagittarius at once, each in a Blender of its own,
// into tmp/build/ (never straight into public/models: check-all.mjs --publish copies them after the
// checks). About 95 s on a 12-core machine instead of about 3 min one after the other.
//
//   node tools/qa/build-all.mjs [--out tmp/build] [--only full,medium,lite] [-- extra build arguments]
//
// Each build writes its log to <out>/build-<level>.log. The summary shows, per level, the exit code,
// the triangle total, the audit result and the size against the budget. Exits 1 if any build failed.
import { spawn } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { mkdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { blenderPath } from './blender-path.mjs';

const args = process.argv.slice(2);
const cut = args.indexOf('--');
const extra = cut >= 0 ? args.slice(cut + 1) : [];
const opt = (name, fallback) => {
  const i = args.indexOf(name);
  return i >= 0 && (cut < 0 || i < cut) ? args[i + 1] : fallback;
};
const out = path.resolve(opt('--out', 'tmp/build'));
const LEVELS = {
  full: ['--out', path.join(out, 'sagittarius-classic.glb')],
  medium: ['--medium', path.join(out, 'sagittarius-classic-medio.glb')],
  lite: ['--lite', path.join(out, 'sagittarius-classic-lite.glb')],
};
const only = opt('--only', 'full,medium,lite').split(',');
const blender = blenderPath();
await mkdir(out, { recursive: true });

const started = Date.now();
const results = await Promise.all(only.map((level) => new Promise((resolve) => {
  const log = path.join(out, `build-${level}.log`);
  const file = createWriteStream(log);
  const t0 = Date.now();
  const child = spawn(blender, ['-b', '--factory-startup', '--python-exit-code', '1', '-P', 'tools/blender/build_sagittarius.py', '--',
    ...LEVELS[level], ...extra], { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
  child.stdout.pipe(file);
  child.stderr.pipe(file);
  child.on('close', (code) => file.end(() => resolve({ level, code, log, seconds: (Date.now() - t0) / 1000 })));
})));

let failed = 0;
for (const { level, code, log, seconds } of results) {
  const text = await readFile(log, 'utf8');
  const pick = (re) => text.split(/\r?\n/).filter((l) => re.test(l));
  console.log(`== ${level}: exit ${code}, ${seconds.toFixed(0)} s (${path.relative(process.cwd(), log)})`);
  const errors = pick(/Traceback|Error:|FAIL=[1-9]/).filter((l) => !l.includes('CUEW'));  // CUEW: no CUDA here, not an error
  for (const line of [...pick(/^\[total\]/), ...pick(/\[audit:stage1-2\] result|\[audit:stage3\]\[geometry\] result|\[verify\]|\[budget:/), ...errors.slice(0, 5)]) {
    console.log('   ' + line.slice(0, 200));
  }
  if (code !== 0) failed++;
}
console.log(`${results.length} builds in ${((Date.now() - started) / 1000).toFixed(0)} s${failed ? `, ${failed} failed` : ''}`);
process.exit(failed ? 1 : 0);
