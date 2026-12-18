// Performance & identical-camera visual benchmark harness for the Three.js Armor Viewer.
//
// Usage:
//   node tools/qa/perf-benchmark.mjs --label baseline --out tmp/opt-bench/baseline [--lod full|lite]
//   node tools/qa/perf-benchmark.mjs --label medium --out tmp/opt-bench/medium --lod medium --model-override tmp/medium.glb
//   node tools/qa/perf-benchmark.mjs --label optimized --out tmp/opt-bench/optimized --compare tmp/opt-bench/baseline
//   node tools/qa/perf-benchmark.mjs --label after --out tmp/after --shots-only --compare tmp/before   (cameras only)
//   node tools/qa/perf-benchmark.mjs --label motion --out tmp/motion --motion   (disassembly and reassembly)
//
// --motion drives the page's own form cards and Desmontar button through Montada, Objeto, Caixa
// and back to Montada, and fails (exit 1) unless, per form: every visible piece but the anchored
// frame moves out, all of them are caught mid-flight, no matrix in the scene becomes non-finite,
// every piece returns to its pose (within 1e-3) and, in the Caixa, the box opens and closes back.
//
// Profiles: full and lite are the GLBs the site ships (public/models). Medium (LOD1) is a
// generation profile the site does not ship, so --lod medium requires --model-override with a
// Medium GLB; it is served in the full slot. The override only replaces the slot of the chosen
// profile. Every load is checked against the expected file (name requested by the page, path
// served, SHA-256): any divergence stops the benchmark. The report records the effective
// profile, file, size, hash and triangle count.
//
// Measures:
//   - Load & Draco decompression timing (fetch ms, total ready ms, decode+setup ms)
//   - Exact Three.js scene vertices, triangles, unique BufferGeometries, draw calls, frame triangles
//   - Estimated CPU JS ArrayBuffer & GPU VRAM (VBO/IBO + RenderTargets + ShadowMap) consumption
//   - Mean, p50, p95, max frame time (ms) and FPS across multiple resolutions (720p, 1080p, 1440p, 4K HiDPI)
//   - Deterministic identical-camera screenshots (full views + close-ups) for visual inspection & pixel diff
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

function parseArgs(argv) {
  const out = { label: 'run', out: 'tmp/opt-bench/run', lod: 'full', compare: '', modelOverride: '', shotsOnly: false, motion: false };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--label') out.label = argv[++i];
    else if (k === '--out') out.out = argv[++i];
    else if (k === '--lod') out.lod = argv[++i];
    else if (k === '--compare') out.compare = argv[++i];
    else if (k === '--model-override') out.modelOverride = argv[++i];
    else if (k === '--shots-only') out.shotsOnly = true;
    else if (k === '--motion') out.motion = true;
  }
  return out;
}

const args = parseArgs(process.argv.slice(2));
const outDir = path.resolve(args.out);

// profile -> GLB slot the page requests, and the ?lod= that makes it request that slot
const PROFILES = {
  full: { slot: 'sagittarius-classic.glb', siteLod: 'full' },
  medium: { slot: 'sagittarius-classic.glb', siteLod: 'full' },
  lite: { slot: 'sagittarius-classic-lite.glb', siteLod: 'lite' },
};
const profile = PROFILES[args.lod];
if (!profile) throw new Error(`--lod must be one of ${Object.keys(PROFILES).join(', ')}`);
if (args.lod === 'medium' && !args.modelOverride) {
  throw new Error('Medium (LOD1) is not shipped with the site: pass --model-override <medium.glb> (build_sagittarius.py --medium)');
}
const expectedFile = path.resolve(args.modelOverride || path.join('public', 'models', profile.slot));
const expectedBytes = await readFile(expectedFile);
const glbTriangles = (b) => {
  const len = b.readUInt32LE(12);
  const doc = JSON.parse(b.subarray(20, 20 + len).toString('utf8'));
  return doc.meshes.flatMap((m) => m.primitives).reduce((n, p) => n + doc.accessors[p.indices].count / 3, 0);
};
const modelInfo = {
  profile: args.lod,
  siteLod: profile.siteLod,
  slot: profile.slot,
  file: path.relative(process.cwd(), expectedFile).replaceAll('\\', '/'),
  bytes: expectedBytes.length,
  sha256: createHash('sha256').update(expectedBytes).digest('hex'),
  triangles: glbTriangles(expectedBytes),
};
const served = [];
const shotsDir = path.join(outDir, 'shots');

const BROWSERS = [
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium',
];
const browserPath = process.env.BROWSER ?? BROWSERS.find((p) => existsSync(p));
if (!browserPath) throw new Error('No Edge/Chrome found; set BROWSER=/path/to/chrome');

const RESOLUTIONS = [
  { name: '720p', width: 1280, height: 720, dpr: 1 },
  { name: '1080p', width: 1920, height: 1080, dpr: 1 },
  { name: '1440p', width: 2560, height: 1440, dpr: 1 },
  { name: '4k_hidpi', width: 1920, height: 1080, dpr: 2 },
];

// Deterministic cameras (identical across before/after comparisons, zero drift!)
const CAM_SHOTS = [
  { name: 'montada-frente', form: 'montada', pos: [0.42, 1.18, 3.05], target: [0.0, 1.02, 0.0] },
  { name: 'montada-costas', form: 'montada', pos: [-0.45, 1.24, -3.15], target: [0.0, 1.05, 0.0] },
  { name: 'close-peitoral', form: 'montada', pos: [0.06, 1.38, 0.92], target: [0.0, 1.32, 0.06] },
  { name: 'close-elmo', form: 'montada', pos: [0.18, 1.78, 0.72], target: [0.0, 1.72, 0.02] },
  { name: 'close-asa', form: 'montada', pos: [0.78, 1.28, -1.48], target: [0.32, 1.16, -0.18] },
  { name: 'close-perneira', form: 'montada', pos: [0.44, 0.42, 0.98], target: [0.12, 0.34, 0.04] },
  { name: 'objeto-perfil', form: 'objeto', pos: [1.35, 1.25, 3.10], target: [0.05, 1.02, 0.0] },
  { name: 'close-estrutura', form: 'objeto', pos: [-0.25, 1.12, 1.62], target: [-0.15, 0.98, 0.0] },
  { name: 'caixa-frente', form: 'caixa', pos: [0.35, 0.62, 1.75], target: [0.0, 0.44, 0.0] },
];

const mime = {
  '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css',
  '.wasm': 'application/wasm', '.glb': 'model/gltf-binary', '.woff2': 'font/woff2', '.svg': 'image/svg+xml',
};
const server = createServer(async (req, res) => {
  const file = new URL(req.url, 'http://localhost').pathname.slice(1) || 'index.html';
  const base = file.startsWith('models/') ? 'public' : 'dist/saintseiya-armor/browser';
  const targetPath = (args.modelOverride && file === `models/${profile.slot}`)
    ? expectedFile
    : path.join(base, file);
  try {
    const data = await readFile(targetPath);
    if (/^models\/sagittarius-/.test(file)) {
      served.push({ file, path: path.resolve(targetPath), sha256: createHash('sha256').update(data).digest('hex') });
    }
    res.writeHead(200, { 'Content-Type': mime[path.extname(file)] ?? 'application/octet-stream', 'Cache-Control': 'no-store' }).end(data);
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
await mkdir(shotsDir, { recursive: true });

const port = 15200 + (process.pid % 2800);
const browser = spawn(browserPath, [
  '--headless=new', '--no-first-run', `--remote-debugging-port=${port}`, '--window-size=1920,1080',
  '--enable-gpu', '--ignore-gpu-blocklist', '--disable-gpu-vsync',
  `--user-data-dir=${path.join(os.tmpdir(), `perf-bench-${process.pid}`)}`, 'about:blank',
], { windowsHide: true, stdio: 'ignore' });

function pct(sorted, p) {
  if (!sorted.length) return 0;
  const idx = Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length));
  return sorted[idx];
}

let client;
try {
  let target;
  for (let n = 0; n < 120 && !target; n++) {
    try {
      target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page');
    } catch {
      await sleep(150);
    }
  }
  if (!target) throw new Error('Browser did not expose DevTools');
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
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const i = ++id;
    pending.set(i, { resolve, reject });
    client.send(JSON.stringify({ id: i, method, params }));
  });
  const evaluate = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.text);
    return r.result.value;
  };
  await send('Runtime.enable');
  await send('Network.enable');
  await send('Network.setCacheDisabled', { cacheDisabled: true });

  async function openForm(form, width = 1920, height = 1080, dpr = 1) {
    await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: dpr, mobile: false });
    const q = new URLSearchParams({ forma: form, lod: profile.siteLod, intro: '0', debug: '1' });
    served.length = 0;
    const url = `http://127.0.0.1:${server.address().port}/?${q}`;
    const tNav = Date.now();
    await send('Page.navigate', { url });
    let ready = false;
    for (let n = 0; n < 240 && !ready; n++) {
      await sleep(100);
      ready = await evaluate(`!!document.querySelector('#stage[data-ready]') && !!window.__armorDebug`).catch(() => false);
    }
    const readyMs = Date.now() - tNav;
    if (!ready) throw new Error(`Stage did not become ready for ${form}`);
    await evaluate(`document.querySelector('dialog.notice[open]')?.close()`);
    // Wait for thumbnails & initial settle
    await sleep(1800);
    // Extract exact resource fetch timing for the cloth GLB
    const loadInfo = await evaluate(`(() => {
      const entries = performance.getEntriesByType('resource').filter(e => e.name.endsWith('.glb'));
      return entries.map(e => ({
        url: e.name.split('/').pop(),
        fetchMs: Math.round((e.responseEnd - e.startTime) * 10) / 10,
        transferBytes: e.encodedBodySize || e.transferSize || 0,
      }));
    })()`);
    // the cloth the page loaded must be exactly the profile's file
    const cloth = served.filter((s) => s.file.startsWith('models/sagittarius-'));
    const wrong = cloth.filter((s) => s.file !== `models/${profile.slot}` || s.sha256 !== modelInfo.sha256);
    if (!cloth.length || wrong.length) {
      throw new Error(`profile ${args.lod}: expected ${modelInfo.file} (${modelInfo.sha256.slice(0, 12)}) in slot ${profile.slot}, `
        + `served ${JSON.stringify(cloth.map((s) => [s.file, path.relative(process.cwd(), s.path), s.sha256.slice(0, 12)]))}`);
    }
    return { readyMs, glbs: loadInfo };
  }

  async function measureSceneMemoryAndDraw() {
    return evaluate(`(() => {
      const dbg = window.__armorDebug;
      const info = dbg.info();
      const scene = dbg.handle.scene;
      const seenGeom = new Set();
      let uniqueVerts = 0, uniqueTris = 0, gpuGeomBytes = 0;
      let visibleMeshes = 0, visibleVerts = 0, visibleTris = 0;
      const isShown = (o) => {
        for (let cur = o; cur; cur = cur.parent) if (!cur.visible) return false;
        return true;
      };
      scene.traverse((o) => {
        if (!o.isMesh || !o.geometry) return;
        const g = o.geometry;
        const pos = g.attributes.position;
        if (!pos) return;
        const v = pos.count;
        const t = g.index ? Math.floor(g.index.count / 3) : Math.floor(v / 3);
        if (!seenGeom.has(g.uuid)) {
          seenGeom.add(g.uuid);
          uniqueVerts += v;
          uniqueTris += t;
          for (const k of Object.keys(g.attributes)) {
            const a = g.attributes[k];
            if (a && a.array) gpuGeomBytes += a.array.byteLength;
          }
          if (g.index && g.index.array) gpuGeomBytes += g.index.array.byteLength;
        }
        if (isShown(o)) {
          visibleMeshes++;
          visibleVerts += v;
          visibleTris += t;
        }
      });
      // RenderTarget + ShadowMap VRAM estimate based on active drawingBuffer & MSAA
      const [bw, bh] = info.drawingBuffer;
      const samples = info.sceneTarget.samples || 1;
      const bpp = info.sceneTarget.type === 'HalfFloat' ? 8 : 4;
      const mainRtBytes = bw * bh * (bpp + 4) * samples; // color + 32-bit depth/stencil
      const pingPongBloomBytes = bw * bh * bpp * 2.5;
      const gtaoBytes = info.gtao && info.gtao.enabled ? info.gtao.size[0] * info.gtao.size[1] * (8 + 4 + 4 + 4) : 0;
      const shadowBytes = info.shadow.size * info.shadow.size * 4;
      const rtTotalBytes = mainRtBytes + pingPongBloomBytes + gtaoBytes + shadowBytes;
      const jsHeapMB = performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576 * 10) / 10 : null;
      return {
        gpu: info.gpu,
        drawingBuffer: info.drawingBuffer,
        pixelRatio: info.pixelRatio,
        drawCalls: info.draw.calls,
        frameTriangles: info.draw.triangles,
        uniqueGeometries: seenGeom.size,
        uniqueVerts,
        uniqueTris,
        visibleMeshes,
        visibleVerts,
        visibleTris,
        gpuGeomMB: Math.round(gpuGeomBytes / 1048576 * 100) / 100,
        cpuPlusGpuGeomMB: Math.round(gpuGeomBytes * 2 / 1048576 * 100) / 100,
        renderTargetsMB: Math.round(rtTotalBytes / 1048576 * 100) / 100,
        estTotalVramMB: Math.round((gpuGeomBytes + rtTotalBytes) / 1048576 * 100) / 100,
        jsHeapMB,
      };
    })()`);
  }

  async function measureFrameTimes(durationMs = 2600) {
    // Warm up 20 frames then sample continuous orbiting frames
    const deltas = await evaluate(`new Promise((resolve) => {
      const dbg = window.__armorDebug;
      const ctrl = dbg.handle.controls;
      const cam = dbg.handle.camera;
      const origAuto = ctrl.autoRotate;
      ctrl.autoRotate = true;
      ctrl.autoRotateSpeed = 3.2;
      const samples = [];
      let warmup = 24;
      let last = performance.now();
      const startRef = { t: 0 };
      const step = (now) => {
        const dt = now - last;
        last = now;
        if (warmup > 0) {
          warmup--;
          if (warmup === 0) startRef.t = now;
        } else {
          samples.push(dt);
          if (now - startRef.t >= ${durationMs} && samples.length >= 40) {
            ctrl.autoRotate = origAuto;
            resolve(samples);
            return;
          }
        }
        requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    })`);
    const sorted = [...deltas].sort((a, b) => a - b);
    const mean = deltas.reduce((s, v) => s + v, 0) / Math.max(1, deltas.length);
    const p50 = pct(sorted, 50);
    const p95 = pct(sorted, 95);
    const p99 = pct(sorted, 99);
    const max = sorted[sorted.length - 1] ?? 0;
    return {
      frames: deltas.length,
      mean_ms: Math.round(mean * 100) / 100,
      p50_ms: Math.round(p50 * 100) / 100,
      p95_ms: Math.round(p95 * 100) / 100,
      p99_ms: Math.round(p99 * 100) / 100,
      max_ms: Math.round(max * 100) / 100,
      mean_fps: Math.round((1000 / Math.max(mean, 0.01)) * 10) / 10,
      p95_fps: Math.round((1000 / Math.max(p95, 0.01)) * 10) / 10,
    };
  }

  const report = {
    label: args.label,
    lod: args.lod,
    model: modelInfo,
    timestamp: new Date().toISOString(),
    load: {},
    forms: {},
    resolutions: {},
    shots: {},
    pageErrors: [],
  };

  if (args.motion) {
    await openForm('montada');
    report.motion = await evaluate(`(async () => {
      const h = window.__armorDebug.handle;
      const wait = (ms) => new Promise((r) => setTimeout(r, ms));
      const snap = () => Object.fromEntries(h.pieces().filter((p) => p.root.visible).map((p) => [p.id, p.root.matrixWorld.toArray()]));
      const nonFinite = () => { let bad = 0; h.scene.traverse((o) => { if (!o.matrixWorld.elements.every(Number.isFinite)) bad++; }); return bad; };
      const dist = (a, b, k) => Math.max(...a[k].map((v, i) => Math.abs(v - b[k][i])));
      const boxMats = () => { const m = []; h.box().traverse((o) => { if (o.isMesh) m.push(...o.matrixWorld.elements); }); return m; };
      const res = [];
      for (const form of ['montada', 'objeto', 'caixa', 'montada']) {
        const card = [...document.querySelectorAll('.form-card')].find((o) => o.innerText.toLowerCase().includes(form));
        if (!card) throw new Error('missing form ' + form);
        if (card.getAttribute('aria-checked') !== 'true') { card.click(); await wait(4600); }
        const btn = document.querySelector('.explode-btn');
        const anchors = h.pieces().filter((p) => p.anchor).map((p) => p.id);
        const a = snap(), x = boxMats();
        btn.click(); await wait(380);
        const b = snap(), bad1 = nonFinite();
        await wait(2200);
        const c = snap(), y = boxMats();
        btn.click(); await wait(3100);
        const d = snap(), z = boxMats();
        const ids = Object.keys(a), movers = ids.filter((k) => !anchors.includes(k));
        res.push({
          form, visible: ids.length, anchors: anchors.filter((k) => ids.includes(k)).length,
          moved: movers.filter((k) => dist(a, c, k) > 1e-3).length,
          midFlight: movers.filter((k) => dist(a, b, k) > 1e-3 && dist(b, c, k) > 1e-3).length,
          nonFinite: bad1 + nonFinite(),
          returnError: Math.max(0, ...ids.map((k) => dist(a, d, k))),
          boxMoved: x.length ? Math.max(...x.map((v, i) => Math.abs(y[i] - v))) : 0,
          boxReturnError: x.length ? Math.max(...x.map((v, i) => Math.abs(z[i] - v))) : 0,
          movers: movers.length,
        });
      }
      return res;
    })()`);
    const problems = [];
    for (const r of report.motion) {
      console.log(`[${args.label}] motion ${JSON.stringify(r)}`);
      if (r.nonFinite) problems.push(`${r.form}: ${r.nonFinite} non-finite matrices`);
      if (r.moved !== r.movers) problems.push(`${r.form}: ${r.movers - r.moved} pieces did not move out`);
      if (r.midFlight !== r.movers) problems.push(`${r.form}: ${r.movers - r.midFlight} pieces jumped instead of flying`);
      if (r.returnError > 1e-3) problems.push(`${r.form}: pieces did not return (error ${r.returnError})`);
      if (r.form === 'caixa' && (r.boxMoved < 0.1 || r.boxReturnError > 5e-3)) problems.push(`caixa: box moved ${r.boxMoved}, return error ${r.boxReturnError}`);
      if (r.form !== 'caixa' && r.visible === 0) problems.push(`${r.form}: no visible pieces`);
    }
    if (pageErrors.length) problems.push(`page errors: ${pageErrors.join(' | ')}`);
    report.motionProblems = problems;
    if (problems.length) process.exitCode = 1;
    console.log(problems.length ? `[${args.label}] MOTION FAIL: ${problems.join(' | ')}` : `[${args.label}] motion OK`);
  }

  // 1. Cold load + memory + draw calls per form (at 1080p dpr=1); --shots-only skips 1 and 2
  for (const form of args.shotsOnly || args.motion ? [] : ['montada', 'objeto', 'caixa']) {
    const ld = await openForm(form, 1920, 1080, 1);
    const mem = await measureSceneMemoryAndDraw();
    const ft = await measureFrameTimes(2400);
    report.load[form] = ld;
    report.forms[form] = { memory: mem, frameTime: ft };
    console.log(`[${args.label}] form=${form.padEnd(8)} ready=${ld.readyMs}ms calls=${mem.drawCalls} frameTris=${(mem.frameTriangles / 1e6).toFixed(2)}M mean=${ft.mean_ms}ms p95=${ft.p95_ms}ms (${ft.mean_fps} fps) VRAM~${mem.estTotalVramMB}MB`);
  }

  // 2. Multi-resolution performance matrix on Montada & Objeto
  for (const form of args.shotsOnly || args.motion ? [] : ['montada', 'objeto']) {
    report.resolutions[form] = {};
    for (const r of RESOLUTIONS) {
      await openForm(form, r.width, r.height, r.dpr);
      const mem = await measureSceneMemoryAndDraw();
      const ft = await measureFrameTimes(2400);
      report.resolutions[form][r.name] = {
        viewport: `${r.width}x${r.height}@${r.dpr}x`,
        drawingBuffer: mem.drawingBuffer,
        drawCalls: mem.drawCalls,
        frameTriangles: mem.frameTriangles,
        estTotalVramMB: mem.estTotalVramMB,
        ...ft,
      };
      console.log(`[${args.label}] ${form.padEnd(7)} ${r.name.padEnd(8)} buf=${mem.drawingBuffer.join('x').padEnd(9)} mean=${ft.mean_ms.toFixed(2)}ms p95=${ft.p95_ms.toFixed(2)}ms fps=${ft.mean_fps} VRAM~${mem.estTotalVramMB}MB`);
    }
  }

  // 3. Deterministic identical-camera visual shots (1600x1000, dpr=1, UI hidden)
  const byForm = {};
  for (const s of args.motion ? [] : CAM_SHOTS) {
    (byForm[s.form] ??= []).push(s);
  }
  for (const [form, list] of Object.entries(byForm)) {
    await openForm(form, 1600, 1000, 1);
    await evaluate(`(() => {
      const st = document.createElement('style');
      st.textContent = 'body *:not(canvas){visibility:hidden !important} canvas{visibility:visible !important}';
      document.head.append(st);
      const dbg = window.__armorDebug;
      dbg.handle.controls.autoRotate = false;
    })()`);
    for (const s of list) {
      await evaluate(`(() => {
        const dbg = window.__armorDebug;
        dbg.handle.stopGlide();
        dbg.setCamera(${JSON.stringify(s.pos)}, ${JSON.stringify(s.target)});
      })()`);
      await sleep(550);
      const { data } = await send('Page.captureScreenshot', { format: 'png' });
      const file = path.join(shotsDir, `${s.name}.png`);
      await writeFile(file, Buffer.from(data, 'base64'));
      report.shots[s.name] = file;
      console.log(`[${args.label}] shot ${s.name} -> ${path.relative(process.cwd(), file)}`);
    }
  }

  // 4. Optional identical-camera pixel diff against --compare directory (in-browser canvas decode, 0 deps)
  if (args.compare) {
    const refShots = path.join(path.resolve(args.compare), 'shots');
    report.visualDiff = {};
    for (const s of CAM_SHOTS) {
      const fBefore = path.join(refShots, `${s.name}.png`);
      const fAfter = report.shots[s.name];
      if (!existsSync(fBefore) || !existsSync(fAfter)) continue;
      const b64A = (await readFile(fBefore)).toString('base64');
      const b64B = (await readFile(fAfter)).toString('base64');
      const diff = await evaluate(`new Promise((resolve, reject) => {
        const load = (src) => new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = src; });
        Promise.all([load('data:image/png;base64,${b64A}'), load('data:image/png;base64,${b64B}')]).then(([ia, ib]) => {
          const w = ia.width, h = ia.height;
          const ca = document.createElement('canvas'); ca.width = w; ca.height = h;
          const ga = ca.getContext('2d'); ga.drawImage(ia, 0, 0);
          const da = ga.getImageData(0, 0, w, h).data;
          const cb = document.createElement('canvas'); cb.width = w; cb.height = h;
          const gb = cb.getContext('2d'); gb.drawImage(ib, 0, 0);
          const db = gb.getImageData(0, 0, w, h).data;
          let sumAbs = 0, sumSq = 0, gt3 = 0, gt10 = 0;
          const n = w * h;
          for (let i = 0; i < da.length; i += 4) {
            const dr = Math.abs(da[i] - db[i]);
            const dg = Math.abs(da[i + 1] - db[i + 1]);
            const db_ = Math.abs(da[i + 2] - db[i + 2]);
            const m = Math.max(dr, dg, db_);
            sumAbs += (dr + dg + db_) / 3;
            sumSq += (dr * dr + dg * dg + db_ * db_) / 3;
            if (m > 3) gt3++;
            if (m > 10) gt10++;
          }
          const mse = sumSq / n;
          const psnr = mse < 1e-9 ? 99.9 : Math.round((10 * Math.log10((255 * 255) / mse)) * 100) / 100;
          resolve({
            psnr_db: psnr,
            mean_abs_rgb: Math.round((sumAbs / n) * 1000) / 1000,
            pct_diff_gt3: Math.round((gt3 * 100 / n) * 1000) / 1000,
            pct_diff_gt10: Math.round((gt10 * 100 / n) * 1000) / 1000,
          });
        }).catch(reject);
      })`);
      report.visualDiff[s.name] = diff;
      console.log(`[diff] ${s.name.padEnd(16)} PSNR=${diff.psnr_db}dB meanAbs=${diff.mean_abs_rgb} >3:${diff.pct_diff_gt3}% >10:${diff.pct_diff_gt10}%`);
    }
  }

  report.pageErrors = pageErrors;
  const outJson = path.join(outDir, 'benchmark.json');
  await writeFile(outJson, JSON.stringify(report, null, 2));
  console.log(`Saved benchmark -> ${outJson}`);
} finally {
  client?.close();
  browser.kill();
  server.close();
}
