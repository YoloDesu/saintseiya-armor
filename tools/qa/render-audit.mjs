// Comparative captures for the renderer audit: opens the production build with ?debug=1 in
// headless Edge/Chrome, places the camera exactly, flips the diagnostics panel's controls
// (window.__armorDebug) and captures every variant of each region from the same viewpoint.
//
//   npm run build && node tools/qa/render-audit.mjs <plan.json> [outDir]
//
// plan.json:
//   { "size": [1600, 1000],
//     "shots": [ { "name": "asa", "form": "objeto", "lod": "full", "version": "ex",          // version: ex or classica
//                  "camera": { "position": [x, y, z], "target": [x, y, z] },
//                  "base": { "shadowMap": true },                 // applied to every variant
//                  "variants": { "padrao": {}, "sem-sombra": { "shadowMap": false } },
//                  "clip": [x, y, w, h],                         // optional crop, in CSS px
//                  "eval": "window.__armorDebug.bounds()" } ] }  // optional, stored in the report;
//                                                                  // "variants": null skips the captures
// Writes <outDir>/<shot>--<variant>.png plus report.json (renderer info per shot).
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const plan = JSON.parse(await readFile(process.argv[2], 'utf8'));
const outDir = path.resolve(process.argv[3] ?? 'tmp/render-audit');
const [W, H] = plan.size ?? [1600, 1000];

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
    res.writeHead(200, { 'Content-Type': mime[path.extname(file)] ?? 'application/octet-stream' }).end(await readFile(path.join(base, file)));
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
await mkdir(outDir, { recursive: true });

const port = 16000 + (process.pid % 3000);
const browser = spawn(browserPath, [
  '--headless=new', '--no-first-run', `--remote-debugging-port=${port}`, `--window-size=${W},${H}`, '--enable-gpu', '--ignore-gpu-blocklist',
  `--user-data-dir=${path.join(os.tmpdir(), `render-audit-${process.pid}`)}`, 'about:blank',
], { windowsHide: true, stdio: 'ignore' });

let client;
const report = [];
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
  const errors = [];
  client.onmessage = (event) => {
    const m = JSON.parse(event.data);
    const call = pending.get(m.id);
    if (call) {
      pending.delete(m.id);
      if (m.error) call.reject(new Error(JSON.stringify(m.error)));
      else call.resolve(m.result);
    }
    if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const i = ++id;
    pending.set(i, { resolve, reject });
    client.send(JSON.stringify({ id: i, method, params }));
  });
  const evaluate = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
    return r.result.value;
  };
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });

  let loaded = '';
  let defaultCamera = null;
  for (const shot of plan.shots) {
    const q = new URLSearchParams({ forma: shot.form ?? 'objeto', lod: shot.lod ?? 'full', versao: shot.version ?? 'ex', intro: '0', debug: '1' });
    if (shot.finish) q.set('acabamento', shot.finish);
    if (q.toString() !== loaded) {
      loaded = q.toString();
      await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/?${q}` });
      let ok = false;
      for (let n = 0; n < 200 && !ok; n++) {
        await sleep(250);
        ok = await evaluate(`!!document.querySelector('#stage[data-ready]') && !!window.__armorDebug`).catch(() => false);
      }
      if (!ok) throw new Error(`stage or debug panel not ready for ${shot.name}`);
      await evaluate(`document.querySelector('dialog.notice[open]')?.close()`);
      await sleep(2500); // let the pedestal and the first shadow map land
      // shots without a camera use the form's default framing, not whatever the previous shot left
      defaultCamera = await evaluate('window.__armorDebug.camera()');
    }
    await evaluate(`(() => { let s = document.getElementById('audit-hide'); if (!s) { s = document.createElement('style'); s.id = 'audit-hide'; document.head.append(s); }
      s.textContent = ${JSON.stringify(shot.showUi ? '' : 'body *:not(canvas):not(#stage):not(#stage *){visibility:hidden !important} #stage *:not(canvas){visibility:hidden !important} canvas{visibility:visible !important}')};
      document.getElementById('armor-debug').style.display = ${JSON.stringify(shot.showPanel ? '' : 'none')}; })()`);
    const entry = { name: shot.name, camera: shot.camera, variants: {} };
    if (shot.eval) entry.eval = await evaluate(shot.eval);
    if (shot.variants === null) {
      report.push(entry);
      continue;
    }
    for (const [variant, settings] of Object.entries(shot.variants ?? { padrao: {} })) {
      await evaluate('window.__armorDebug.resetAll()');
      for (const [k, v] of Object.entries({ ...(plan.base ?? {}), ...(shot.base ?? {}), ...settings })) {
        await evaluate(`window.__armorDebug.set(${JSON.stringify(k)}, ${JSON.stringify(v)})`);
      }
      const cam = shot.camera ?? defaultCamera;
      await evaluate(`window.__armorDebug.setCamera(${JSON.stringify(cam.position)}, ${JSON.stringify(cam.target)})`);
      await sleep(shot.settle ?? 1400);
      await evaluate(`window.__armorDebug.setCamera(${JSON.stringify(cam.position)}, ${JSON.stringify(cam.target)})`);
      await sleep(250);
      const params = { format: 'png' };
      if (shot.clip) params.clip = { x: shot.clip[0], y: shot.clip[1], width: shot.clip[2], height: shot.clip[3], scale: 1 };
      const png = await send('Page.captureScreenshot', params);
      const file = path.join(outDir, `${shot.name}--${variant}.png`);
      await writeFile(file, Buffer.from(png.data, 'base64'));
      const info = await evaluate('window.__armorDebug.info()');
      entry.variants[variant] = { file: path.basename(file), settings, info };
      console.log(`${shot.name.padEnd(24)} ${variant.padEnd(18)} ${info.fps} fps  ${(info.draw.triangles / 1e6).toFixed(2)} M tri  pr ${info.pixelRatio}`);
    }
    report.push(entry);
  }
  await writeFile(path.join(outDir, 'report.json'), JSON.stringify({ size: [W, H], errors, shots: report }, null, 2));
  if (errors.length) console.log('page errors:', errors);
} finally {
  client?.close();
  browser.kill();
  server.close();
}
