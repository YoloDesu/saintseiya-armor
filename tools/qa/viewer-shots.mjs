// Visual QA for the 3D viewer: serves the production build, drives headless Edge (or Chrome)
// through every form, finish and level of detail, saves a screenshot of each and fails when a
// frame shows rendering faults.
//
//   npm run build && node tools/qa/viewer-shots.mjs [outDir]
//
// Checks per shot:
//   - the stage reports ready and the page throws no errors;
//   - no "fireflies": isolated saturated green or red pixels, which is how NaN or overflowing
//     shading shows up once bloom spreads it (gold, blue sky and white highlights never do);
//   - the cloth is actually drawn (enough warm pixels in the frame).
// SHOT_GL=swiftshader forces software rendering when no GPU is available.
// SHOT_ONLY=name,name runs only those shots (e.g. SHOT_ONLY=classica-perto,classica-montada).
// SHOT_JOBS=n splits the shots among n browsers at once, each in a process of its own, and fails if
// any of them fails: the 44 shots take about 80 s with SHOT_JOBS=7 instead of 4 to 5 min in one. The
// frame rates measured that way are not comparable (docs/pipeline-das-armaduras.md, 8.2).
// A shot may set `viewport` ({ width, height, dpr, mobile }) to emulate a phone; `click` finds a
// control by its visible text or its aria-label; `shoot` presses "shoot the arrow" and takes the
// picture that many milliseconds later (the worn cloth taking up its bow, the arrow in flight, the
// next one forming: armor-viewer.ts STANCE and SHOT). `cloth` picks another cloth by its slug (virgem).
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const outDir = path.resolve(process.argv[2] ?? 'tmp/qa');
const ZOOM = ['+', '+', '+'];
const SHOTS = [
  { name: 'caixa', form: 'caixa', keys: ['+', '+'] },
  // the door relief up close (the debug panel frames pieces, and the box is not one)
  { name: 'caixa-perto', form: 'caixa', keys: [...Array(7).fill('+'), ...Array(4).fill('ArrowLeft')] },
  { name: 'objeto', form: 'objeto', keys: ['+', '+'] },
  { name: 'objeto-perto', form: 'objeto', keys: ['+', '+', '+', '+', '+', 'ArrowRight', 'ArrowRight', 'ArrowRight'] },
  // side view: the line of the back, the joints of the legs, the arrow over the forefeet
  { name: 'objeto-perfil', form: 'objeto', keys: ['+', '+', ...Array(9).fill('ArrowRight')] },
  { name: 'objeto-costas', form: 'objeto', keys: ['+', '+', ...Array(22).fill('ArrowRight')] },
  { name: 'montada', form: 'montada', keys: ZOOM },
  { name: 'montada-perto', form: 'montada', keys: [...ZOOM, '+', '+', '+', 'ArrowUp', 'ArrowUp'] },
  { name: 'montada-costas', form: 'montada', keys: [...ZOOM, ...Array(31).fill('ArrowLeft')] },
  // the exploded view: the drawn bow, the arrow and both arms clear of each other
  { name: 'montada-desmontada', form: 'montada', click: 'desmontar', clickWait: 2200, keys: ['+'] },
  { name: 'polido', form: 'montada', finish: 'polido', keys: ZOOM },
  { name: 'envelhecido', form: 'montada', finish: 'envelhecido', keys: ZOOM },
  { name: 'anime', form: 'objeto', finish: 'anime', keys: ['+', '+'] },
  // technical drawing (cyan ink on navy): no gold to measure
  { name: 'desenho-tecnico', form: 'montada', click: 'desenho técnico', keys: ['+', '+'], minCloth: 0 },
  { name: 'leve-objeto', form: 'objeto', lod: 'lite', keys: ['+', '+'] },
  { name: 'leve-montada', form: 'montada', lod: 'lite', keys: ZOOM },
  // the classic peitoral up close: the proof of concept of the close-up finish (kit.premium)
  { name: 'classica-perto', form: 'montada', focus: 'peitoral', keys: ['ArrowUp'] },
  // The front view hides the outside of the forearm and the back of the glove.
  { name: 'classica-emblema', form: 'montada', focus: 'peitoral', keys: ZOOM },
  { name: 'classica-punho', form: 'montada', focus: 'bracelete-e', keys: Array(10).fill('ArrowRight') },
  { name: 'classica-dorso', form: 'montada', focus: 'manopla-e', keys: Array(11).fill('ArrowRight') },
  ...['elmo', 'cinturao', 'saiote', 'ombreira-e', 'bracelete-e', 'manopla-e', 'coxal-e', 'perneira-e',
      'dorsal', 'asa-e'].map((focus) => ({
    name: 'classica-' + focus, form: 'montada', focus,
    keys: ['dorsal', 'asa-e'].includes(focus) ? Array(31).fill('ArrowLeft') : [],
  })),
  // the pieces that only exist (or only show) in the other two forms
  { name: 'classica-estrutura', form: 'objeto', focus: 'estrutura', keys: [] },
  { name: 'classica-arco', form: 'objeto', focus: 'arco', keys: [] },
  { name: 'classica-flecha', form: 'objeto', focus: 'flecha', keys: [] },
  { name: 'classica-inteira', form: 'montada', keys: ['+'] },
  { name: 'classica-costas', form: 'montada', keys: ['+', ...Array(32).fill('ArrowLeft')] },
  { name: 'classica-objeto-costas', form: 'objeto', keys: ['+', ...Array(19).fill('ArrowRight')] },
  // the shot: the worn cloth nocks with the bow held in, draws, lets the arrow fly with its trail and
  // lowers the bow as the next one forms in its hand; the totem lets go from its full draw
  { name: 'montada-encaixe', form: 'montada', keys: ['+'], shoot: 1050 },
  { name: 'montada-tensa', form: 'montada', keys: ['+'], shoot: 2250 },
  { name: 'montada-disparo', form: 'montada', keys: ['+'], shoot: 2560 },
  { name: 'montada-recarga', form: 'montada', keys: ['+'], shoot: 3950 },
  { name: 'objeto-disparo', form: 'objeto', keys: ['+'], shoot: 560 },
  // the page itself, controls included (finish card)
  { name: 'interface', form: 'objeto', ui: true, minCloth: 0 },
  { name: 'interface-montada', form: 'montada', ui: true, minCloth: 0 },
  // Virgo (?armadura=virgem): the box, the maiden kneeling in prayer, the worn cloth and its lite copy
  ...[
    { name: 'virgem-caixa', form: 'caixa', keys: ['+', '+'] },
    { name: 'virgem-objeto', form: 'objeto', keys: ['+', '+'] },
    { name: 'virgem-objeto-perfil', form: 'objeto', keys: ['+', '+', ...Array(9).fill('ArrowRight')] },
    { name: 'virgem-objeto-costas', form: 'objeto', keys: ['+', '+', ...Array(22).fill('ArrowRight')] },
    { name: 'virgem-montada', form: 'montada', keys: ZOOM },
    { name: 'virgem-montada-perto', form: 'montada', keys: [...ZOOM, '+', '+', '+', 'ArrowUp', 'ArrowUp'] },
    { name: 'virgem-montada-costas', form: 'montada', keys: [...ZOOM, ...Array(31).fill('ArrowLeft')] },
    { name: 'virgem-desmontada', form: 'montada', click: 'desmontar', clickWait: 2200, keys: ZOOM },
    { name: 'virgem-elmo', form: 'montada', focus: 'elmo', keys: [] },
    { name: 'virgem-leve-objeto', form: 'objeto', lod: 'lite', keys: ['+', '+'] },
    { name: 'virgem-leve-montada', form: 'montada', lod: 'lite', keys: ZOOM },
  ].map((shot) => ({ ...shot, cloth: 'virgem' })),
  // a phone held upright: the portrait layout (390 x 844 CSS px at 3x)
  { name: 'interface-retrato', form: 'objeto', ui: true, minCloth: 0, viewport: { width: 390, height: 844, dpr: 3, mobile: true } },
];

const BROWSERS = [
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
];
const browserPath = process.env.BROWSER ?? BROWSERS.find((p) => existsSync(p));
if (!browserPath) throw new Error('No Edge/Chrome found; set BROWSER=/path/to/chrome');

const jobs = Math.max(1, Math.min(Number(process.env.SHOT_JOBS) || 1, os.cpus().length));
if (jobs > 1) {
  const only = process.env.SHOT_ONLY?.split(',').map((s) => s.trim()).filter(Boolean);
  const names = (only ? SHOTS.filter((s) => only.includes(s.name)) : SHOTS).map((s) => s.name);
  const groups = Array.from({ length: Math.min(jobs, names.length) }, (_, k) => names.filter((_, i) => i % jobs === k));
  const codes = await Promise.all(groups.map((group, k) => new Promise((resolve) => {
    const child = spawn(process.execPath, [process.argv[1], outDir], {
      env: { ...process.env, SHOT_ONLY: group.join(','), SHOT_JOBS: '1' }, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true,
    });
    const tag = (stream, out) => stream.on('data', (d) => out.write(String(d).replace(/^(?=.)/gm, `[${k + 1}] `)));
    tag(child.stdout, process.stdout);
    tag(child.stderr, process.stderr);
    child.on('close', resolve);
  })));
  const failed = codes.filter((c) => c !== 0).length;
  console.log(failed ? `viewer QA: ${failed} of ${groups.length} browsers failed` : `viewer QA: OK (${names.length} shots in ${groups.length} browsers)`);
  process.exit(failed ? 1 : 0);
}

const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' };
const server = createServer(async (req, res) => {
  const file = new URL(req.url, 'http://localhost').pathname.slice(1) || 'index.html';
  const base = file.startsWith('models/') ? 'public' : 'dist/saintseiya-armor/browser';
  try {
    const data = await readFile(path.join(base, file));
    res.writeHead(200, { 'Content-Type': mime[path.extname(file)] ?? 'application/octet-stream' }).end(data);
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
await mkdir(outDir, { recursive: true });

const port = 15000 + (process.pid % 3000);
const gl = process.env.SHOT_GL === 'swiftshader'
  ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']
  : ['--enable-gpu', '--ignore-gpu-blocklist'];
const browser = spawn(browserPath, [
  '--headless=new', '--no-first-run', `--remote-debugging-port=${port}`, '--window-size=1600,1000', ...gl,
  `--user-data-dir=${path.join(os.tmpdir(), `viewer-qa-${process.pid}`)}`, 'about:blank',
], { windowsHide: true, stdio: 'ignore' });

let client;
const failures = [];
try {
  let target;
  for (let n = 0; n < 120 && !target; n++) {
    try {
      target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page');
    } catch {
      await sleep(150);
    }
  }
  if (!target) throw new Error('the browser did not expose DevTools');
  client = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { client.onopen = resolve; client.onerror = reject; });
  let id = 0;
  const pending = new Map();
  const pageErrors = [];
  client.onmessage = (event) => {
    const m = JSON.parse(event.data);
    const call = pending.get(m.id);
    if (call) {
      pending.delete(m.id);
      if (m.error) call.reject(new Error(JSON.stringify(m.error)));
      else call.resolve(m.result);
    }
    if (m.method === 'Runtime.exceptionThrown') pageErrors.push(m.params.exceptionDetails.text);
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') {
      pageErrors.push(m.params.args.map((a) => a.value ?? a.description).join(' '));
    }
  };
  // a page that stops drawing never answers a call that waits for a frame: give up after 30 s
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const i = ++id;
    const timer = setTimeout(() => {
      pending.delete(i);
      reject(new Error(`${method} got no answer in 30 s`));
    }, 30000);
    pending.set(i, { resolve: (v) => { clearTimeout(timer); resolve(v); }, reject: (e) => { clearTimeout(timer); reject(e); } });
    client.send(JSON.stringify({ id: i, method, params }));
  });
  const evaluate = async (expression) => (await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result.value;
  await send('Runtime.enable');
  const DESKTOP = { width: 1600, height: 1000, dpr: 1, mobile: false };

  const only = process.env.SHOT_ONLY?.split(',').map((s) => s.trim()).filter(Boolean);
  // a shot that fails to load or hangs is tried once more at the end (a GPU stall with several
  // browsers at once), then counted as a failure
  const queue = (only ? SHOTS.filter((s) => only.includes(s.name)) : SHOTS).map((shot) => [shot, 1]);
  while (queue.length) {
    const [shot, attempt] = queue.shift();
    try {
      pageErrors.length = 0;
      const vp = shot.viewport ?? DESKTOP;
      await send('Emulation.setDeviceMetricsOverride', { width: vp.width, height: vp.height, deviceScaleFactor: vp.dpr ?? 1, mobile: !!vp.mobile });
      await send('Emulation.setTouchEmulationEnabled', { enabled: !!vp.mobile });
      const q = new URLSearchParams({ forma: shot.form, lod: shot.lod ?? 'full', intro: '0' });
      if (shot.finish) q.set('acabamento', shot.finish);
      if (shot.cloth) q.set('armadura', shot.cloth);
      // focus: frame one piece with the debug panel's "focar componente" (?debug=1)
      if (shot.focus) q.set('debug', '1');
      const started = Date.now();
      await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/?${q}` });
      let ready = false;
      for (let n = 0; n < 150 && !ready; n++) {
        await sleep(300);
        ready = await evaluate(`!!document.querySelector('#stage[data-ready]')`).catch(() => false);
      }
      if (!ready) throw new Error('the stage never became ready');
      const loadSeconds = (Date.now() - started) / 1000;
      await evaluate(`document.querySelector('dialog.notice[open]')?.close()`);
      await sleep(2500);
      if (shot.click) {
        // a control by its visible text or its accessible name (icon buttons)
        const clicked = await evaluate(`(() => { const want = ${JSON.stringify(shot.click)}; const b = [...document.querySelectorAll('button, a, [role=button]')].find((e) => (e.textContent + ' ' + (e.getAttribute('aria-label') || '')).toLowerCase().includes(want)); b?.click(); return !!b; })()`);
        if (!clicked) failures.push(`${shot.name}: no control labelled "${shot.click}"`);
        await sleep(shot.clickWait ?? 1500);
      }
      if (shot.focus) {
        const focused = await evaluate(`(() => { const s = [...document.querySelectorAll('#armor-debug select')].find((e) => [...e.options].some((o) => o.value === ${JSON.stringify(shot.focus)})); if (!s) return false; s.value = ${JSON.stringify(shot.focus)}; s.dispatchEvent(new Event('change')); return true; })()`);
        if (!focused) failures.push(`${shot.name}: could not focus "${shot.focus}"`);
        await sleep(800);
      }
      if (!shot.ui) await evaluate(`(() => { const s = document.createElement('style'); s.textContent = 'body *:not(canvas){visibility:hidden !important} canvas{visibility:visible !important}'; document.head.append(s); })()`);
      for (const key of shot.keys ?? []) {
        await evaluate(`document.querySelector('canvas').dispatchEvent(new KeyboardEvent('keydown', { key: ${JSON.stringify(key)}, bubbles: true }))`);
        await sleep(key === '+' || key === '-' ? 650 : 60);
      }
      await sleep(1800);
      // frame rate while the camera slowly orbits (the stage keeps rendering)
      const { fps, turns } = await evaluate(`new Promise((resolve) => {
        const c = document.querySelector('canvas');
        let n = 0;
        let turns = 0;
        const t0 = performance.now();
        const step = () => {
          n++;
          if (n % 6 === 0) {
            c.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
            turns++;
          }
          if (performance.now() - t0 < 2000) requestAnimationFrame(step);
          else resolve({ fps: n / ((performance.now() - t0) / 1000), turns });
        };
        requestAnimationFrame(step);
      })`);
      for (let k = 0; k < turns; k++) {
        await evaluate(`document.querySelector('canvas').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true }))`);
      }
      await sleep(600);
      if (shot.shoot !== undefined) {
        const fired = await evaluate(`(() => { const b = document.querySelector('.shoot-btn'); if (!b || b.disabled) return false; b.click(); return true; })()`);
        if (!fired) failures.push(`${shot.name}: the shoot button is missing or disabled`);
        await sleep(shot.shoot);
      }
      const { data } = await send('Page.captureScreenshot', { format: 'png' });
      await writeFile(path.join(outDir, `${shot.name}.png`), Buffer.from(data, 'base64'));
      // Scan the screenshot in the page itself (no image library needed in Node).
      const stats = await evaluate(`new Promise((resolve) => {
        const img = new Image();
        img.onload = () => {
          const c = document.createElement('canvas');
          c.width = img.width; c.height = img.height;
          const g = c.getContext('2d');
          g.drawImage(img, 0, 0);
          const px = g.getImageData(0, 0, c.width, c.height).data;
          let fireflies = 0, warm = 0;
          for (let i = 0; i < px.length; i += 4) {
            const r = px[i], gr = px[i + 1], b = px[i + 2];
            if ((gr - r > 60 && gr > 90 && b < gr) || (r > 150 && gr < 60 && b < 60)) fireflies++;
            if (r > 90 && r > b + 40 && gr > b) warm++;
          }
          resolve({ fireflies, warm: warm / (c.width * c.height) });
        };
        img.src = 'data:image/png;base64,${data}';
      })`);
      const line = `${shot.name.padEnd(16)} fireflies ${String(stats.fireflies).padStart(4)}  cloth ${(stats.warm * 100).toFixed(1)}%  ${fps.toFixed(0)} fps  ready in ${loadSeconds.toFixed(1)} s`;
      console.log(line);
      if (stats.fireflies > 0) failures.push(`${shot.name}: ${stats.fireflies} firefly pixels`);
      if (stats.warm < (shot.minCloth ?? 0.02)) failures.push(`${shot.name}: the cloth covers only ${(stats.warm * 100).toFixed(1)}% of the frame`);
      for (const e of pageErrors) failures.push(`${shot.name}: page error ${e}`);
    } catch (e) {
      if (attempt < 2) {
        console.log(`${shot.name.padEnd(16)} ${e.message}: trying again`);
        queue.push([shot, attempt + 1]);
      } else {
        failures.push(`${shot.name}: ${e.message}`);
      }
    }
  }
} finally {
  client?.close();
  browser.kill();
  server.close();
}
console.log(`screenshots in ${outDir}`);
if (failures.length) {
  console.error(`\n${failures.length} problem(s):\n- ${failures.join('\n- ')}`);
  process.exit(1);
}
console.log('viewer QA: OK');
