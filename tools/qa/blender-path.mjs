// Where Blender and its bundled Python are, for the scripts that start it (build-all.mjs, check-all.mjs).
// BLENDER=/path/to/blender overrides the search.
import { existsSync, readdirSync } from 'node:fs';
import path from 'node:path';

const CANDIDATES = [
  'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe',
  '/Applications/Blender.app/Contents/MacOS/Blender',
  '/usr/bin/blender', '/usr/local/bin/blender', '/snap/bin/blender',
];

export function blenderPath() {
  if (process.env.BLENDER) return process.env.BLENDER;
  const found = CANDIDATES.find((p) => existsSync(p));
  if (found) return found;
  const root = 'C:/Program Files/Blender Foundation';
  if (existsSync(root)) {
    const newest = readdirSync(root).filter((d) => existsSync(path.join(root, d, 'blender.exe'))).sort().pop();
    if (newest) return path.join(root, newest, 'blender.exe');
  }
  return 'blender';  // on the PATH
}

/** The Python that ships with Blender (it has numpy), used to run the GLB tools outside Blender. */
export function blenderPython(blender = blenderPath()) {
  const dir = path.dirname(blender);
  for (const version of existsSync(dir) ? readdirSync(dir).filter((d) => /^\d+\.\d+$/.test(d)).sort().reverse() : []) {
    for (const exe of ['python/bin/python.exe', 'python/bin/python3', 'python/bin/python3.13', 'python/bin/python3.11']) {
      const p = path.join(dir, version, exe);
      if (existsSync(p)) return p;
    }
  }
  return 'python';
}
