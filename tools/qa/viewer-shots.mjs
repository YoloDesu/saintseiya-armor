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
  { name: 'objeto', form: 'objeto', keys: ['+', '+'] },
  { name: 'objeto-perto', form: 'objeto', keys: ['+', '+', '+', '+', '+', 'ArrowRight', 'ArrowRight', 'ArrowRight'] },
  { name: 'objeto-costas', form: 'objeto', keys: ['+', '+', ...Array(14).fill('ArrowLeft')] },
  { name: 'montada', form: 'montada', keys: ZOOM },
  { name: 'montada-perto', form: 'montada', keys: [...ZOOM, '+', '+', '+', 'ArrowUp', 'ArrowUp'] },
  { name: 'montada-costas', form: 'montada', keys: [...ZOOM, ...Array(22).fill('ArrowLeft')] },
  { name: 'polido', form: 'montada', finish: 'polido', keys: ZOOM },
  { name: 'envelhecido', form: 'montada', finish: 'envelhecido', keys: ZOOM },
  { name: 'anime', form: 'objeto', finish: 'anime', keys: ['+', '+'] },
  // technical drawing (cyan ink on navy): no gold to measure
  { name: 'desenho-tecnico', form: 'montada', click: 'detalhes técnicos', keys: ['+', '+'], minCloth: 0 },
  { name: 'leve-objeto', form: 'objeto', lod: 'lite', keys: ['+', '+'] },
  { name: 'leve-montada', form: 'montada', lod: 'lite', keys: ZOOM },
  { name: 'classica-objeto', form: 'objeto', version: 'classica', keys: ['+', '+'] },
  { name: 'classica-montada', form: 'montada', version: 'classica', keys: ZOOM },
  // the classic peitoral up close: the proof of concept of the close-up finish (kit.premium)
  { name: 'classica-perto', form: 'montada', version: 'classica', focus: 'peitoral', keys: ['ArrowUp'] },
  // The front view hides the outside of the forearm and the back of the glove.
  { name: 'classica-emblema', form: 'montada', version: 'classica', focus: 'peitoral', keys: ZOOM },
  { name: 'classica-punho', form: 'montada', version: 'classica', focus: 'bracelete-e', keys: Array(10).fill('ArrowRight') },
  { name: 'classica-dorso', form: 'montada', version: 'classica', focus: 'manopla-e', keys: Array(11).fill('ArrowRight') },
  ...['elmo', 'cinturao', 'saiote', 'ombreira-e', 'bracelete-e', 'manopla-e', 'coxal-e', 'perneira-e',
      'dorsal', 'asa-e'].map((focus) => ({
    name: 'classica-' + focus, form: 'montada', version: 'classica', focus,
    keys: ['dorsal', 'asa-e'].includes(focus) ? Array(22).fill('ArrowLeft') : [],
  })),
  { name: 'classica-inteira', form: 'montada', version: 'classica', keys: ['+'] },
  { name: 'classica-costas', form: 'montada', version: 'classica', keys: ['+', ...Array(32).fill('ArrowLeft')] },
  { name: 'classica-objeto-costas', form: 'objeto', version: 'classica', keys: ['+', ...Array(14).fill('ArrowLeft')] },
  { name: 'classica-leve', form: 'montada', version: 'classica', lod: 'lite', keys: ZOOM },
  // starts on the EX and switches to the classic in the page: the pieces are swapped in place
  { name: 'troca-versao', form: 'montada', click: 'clássica', clickWait: 7000, keys: ZOOM },
  // the page itself, controls included (version toggle, finish card)
  { name: 'interface', form: 'objeto', ui: true, minCloth: 0 },
];

const BROWSERS = [
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
];
const browserPath = process.env.BROWSER ?? BROWSERS.find((p) => existsSync(p));
if (!browserPath) throw new Error('No Edge/Chrome found; set BROWSER=/path/to/chrome');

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
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const i = ++id;
    pending.set(i, { resolve, reject });
    client.send(JSON.stringify({ id: i, method, params }));
  });
  const evaluate = async (expression) => (await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result.value;
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false });

  const only = process.env.SHOT_ONLY?.split(',').map((s) => s.trim()).filter(Boolean);
  for (const shot of only ? SHOTS.filter((s) => only.includes(s.name)) : SHOTS) {
    pageErrors.length = 0;
    const q = new URLSearchParams({ forma: shot.form, lod: shot.lod ?? 'full', intro: '0' });
    if (shot.finish) q.set('acabamento', shot.finish);
    if (shot.version) q.set('versao', shot.version);
    // focus: frame one piece with the debug panel's "focar componente" (?debug=1)
    if (shot.focus) q.set('debug', '1');
    const started = Date.now();
    await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/?${q}` });
    let ready = false;
    for (let n = 0; n < 150 && !ready; n++) {
      await sleep(300);
      ready = await evaluate(`!!document.querySelector('#stage[data-ready]')`).catch(() => false);
    }
    if (!ready) {
      failures.push(`${shot.name}: the stage never became ready`);
      continue;
    }
    const loadSeconds = (Date.now() - started) / 1000;
    await evaluate(`document.querySelector('dialog.notice[open]')?.close()`);
    await sleep(2500);
    if (shot.click) {
      const clicked = await evaluate(`(() => { const b = [...document.querySelectorAll('button, a, [role=button]')].find((e) => e.textContent.toLowerCase().includes(${JSON.stringify(shot.click)})); b?.click(); return !!b; })()`);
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
