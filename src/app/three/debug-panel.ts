// Temporary diagnostics panel for the renderer audit, opened with ?debug=1 and loaded only then.
// It changes rendering state only (shadows, materials, passes, resolution, depth range and
// visibility) and never the geometry, so every artefact can be traced either to the renderer or
// to the mesh. window.__armorDebug exposes the same controls to scripts (tools/qa).
import * as THREE from 'three';
import type { ViewerDebugHandle } from './armor-viewer';
import { OCCLUSION } from './materials';

type Value = boolean | number | string;
type Wireable = THREE.Material & { wireframe: boolean };
interface Control {
  get(): Value;
  set(v: Value): void;
  sync(): void;
}
interface Component {
  key: string;
  label: string;
  group: string;
  objects(): THREE.Object3D[];
}

const MAP_KEYS = [
  'map', 'normalMap', 'bumpMap', 'displacementMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap', 'alphaMap',
  'lightMap', 'clearcoatMap', 'clearcoatNormalMap', 'clearcoatRoughnessMap', 'specularIntensityMap', 'specularColorMap',
  'sheenColorMap', 'sheenRoughnessMap', 'transmissionMap', 'thicknessMap', 'iridescenceMap', 'iridescenceThicknessMap',
  'anisotropyMap',
] as const;

const SHADING = { original: 'Original', grey: 'Cinza fosco', normals: 'Normais (vértice)', faces: 'Normais (face plana)', deviation: 'Desvio vértice × face' } as const;
type Shading = keyof typeof SHADING;

/** Normals of the surface: per-vertex, per-face (screen derivatives) or the angle between them. */
function normalMaterial(): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    name: 'debug-normals',
    uniforms: { uMode: { value: 0 }, uBack: { value: 1 } },
    side: THREE.DoubleSide,
    clipping: true,
    vertexShader: /* glsl */ `
#include <common>
#include <clipping_planes_pars_vertex>
varying vec3 vN;
varying vec3 vViewPos;
void main() {
  #include <begin_vertex>
  #include <project_vertex>
  #include <clipping_planes_vertex>
  vN = normalMatrix * normal;
  vViewPos = mvPosition.xyz;
}`,
    fragmentShader: /* glsl */ `
#include <common>
#include <clipping_planes_pars_fragment>
uniform int uMode;
uniform float uBack;
varying vec3 vN;
varying vec3 vViewPos;
vec3 heat(float t) {
  return clamp(vec3(1.5 - abs(4.0 * t - 3.0), 1.5 - abs(4.0 * t - 2.0), 1.5 - abs(4.0 * t - 1.0)), 0.0, 1.0);
}
void main() {
  #include <clipping_planes_fragment>
  vec3 toCam = normalize(-vViewPos);
  vec3 nf = normalize(cross(dFdx(vViewPos), dFdy(vViewPos)));
  if (dot(nf, toCam) < 0.0) nf = -nf;
  float len = length(vN);
  vec3 nv = len > 1e-6 ? vN / len : nf;
  if (!gl_FrontFacing) nv = -nv;
  vec3 col;
  if (uMode == 0) col = nv * 0.5 + 0.5;
  else if (uMode == 1) col = nf * 0.5 + 0.5;
  else {
    // 0 deg blue, 22 deg green, 45 deg or more red; a normal facing away from the camera is white
    float a = degrees(acos(clamp(dot(nv, nf), -1.0, 1.0)));
    col = dot(nv, toCam) < -0.05 ? vec3(1.0) : heat(clamp(a / 45.0, 0.0, 1.0));
    if (len <= 1e-6) col = vec3(0.0, 1.0, 0.0);
  }
  // back faces (the inside of a shell, or a face wound the wrong way) in magenta
  if (!gl_FrontFacing) col = mix(col, vec3(1.0, 0.0, 0.8), 0.75 * uBack);
  gl_FragColor = vec4(col, 1.0);
}`,
  });
}

const CSS = `
#armor-debug { position: fixed; top: 8px; right: 8px; z-index: 100000; width: 340px; max-height: calc(100vh - 16px); overflow: auto;
  background: rgba(7, 10, 17, 0.94); color: #d7deea; font: 11.5px/1.35 ui-monospace, Consolas, monospace; border: 1px solid #2c3a52;
  border-radius: 6px; box-shadow: 0 6px 30px rgba(0,0,0,.6); }
#armor-debug.min > :not(header) { display: none; }
#armor-debug header { position: sticky; top: 0; display: flex; justify-content: space-between; align-items: center; padding: 7px 10px;
  background: #101827; border-bottom: 1px solid #2c3a52; font-weight: 700; color: #ffd36b; }
#armor-debug header button { background: none; border: 1px solid #3a4a66; color: #d7deea; border-radius: 4px; cursor: pointer; font: inherit; padding: 0 6px; }
#armor-debug details { border-bottom: 1px solid #1d2638; padding: 4px 10px 6px; }
#armor-debug summary { cursor: pointer; color: #8fb6ff; font-weight: 700; padding: 3px 0; }
#armor-debug label { display: flex; align-items: center; gap: 6px; padding: 2px 0; cursor: pointer; }
#armor-debug label.row { justify-content: space-between; }
#armor-debug label.sub { padding-left: 14px; }
#armor-debug input[type=range] { flex: 1; min-width: 90px; }
#armor-debug select, #armor-debug input[type=text] { background: #0d1422; color: #d7deea; border: 1px solid #33425c; border-radius: 3px; font: inherit; }
#armor-debug input[type=text] { width: 100%; box-sizing: border-box; margin-top: 3px; }
#armor-debug .val { min-width: 62px; text-align: right; color: #ffd36b; }
#armor-debug .grp { color: #7d8aa3; margin-top: 4px; }
#armor-debug pre { margin: 2px 0; white-space: pre-wrap; color: #b9c6dc; font: inherit; }
#armor-debug .btns { display: flex; flex-wrap: wrap; gap: 4px; margin: 4px 0; }
#armor-debug .btns button { background: #16213a; border: 1px solid #33425c; color: #d7deea; border-radius: 3px; cursor: pointer; font: inherit; padding: 2px 6px; }
#armor-debug .note { color: #7d8aa3; font-size: 10.5px; }
`;

export function mountDebugPanel(h: ViewerDebugHandle): () => void {
  const { renderer, scene, camera, controls, composer, bloom, gtao, stage } = h;
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const key = stage.key;

  // ------------------------------------------------------------------ state
  const defaults = {
    occ: { near: OCCLUSION.uOccNear.value, far: OCCLUSION.uOccFar.value, edge: OCCLUSION.uEdge.value, back: OCCLUSION.uBackDim.value },
    bias: key.shadow.bias,
    normalBias: key.shadow.normalBias,
    radius: key.shadow.radius,
    mapSize: key.shadow.mapSize.x,
    near: camera.near,
    env: scene.environment,
    toneMapping: renderer.toneMapping,
    zoom: { min: controls.minDistance, max: controls.maxDistance, polar: controls.maxPolarAngle },
    samples: composer.renderTarget1.samples,
  };
  const st = {
    shadowMap: true,
    gtao: !!gtao,
    baked: true,
    backDim: true,
    shadowEveryFrame: false,
    shadowHelper: false,
    shading: 'original' as Shading,
    wireframe: false,
    textures: true,
    polish: true,
    env: true,
    bloom: true,
    pixelRatio: 'auto',
    freeZoom: true,
  };
  let autoPR = renderer.getPixelRatio();
  const hidden = new Set<string>();
  const prevVisible = new Map<THREE.Object3D, boolean>();
  const original = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>();
  const wired = new Set<THREE.Material>();
  const strippedMaps = new Map<THREE.Material, Partial<Record<(typeof MAP_KEYS)[number], THREE.Texture>>>();
  const grey = new THREE.MeshStandardMaterial({ name: 'debug-grey', color: '#8f8f8f', roughness: 0.92, metalness: 0, side: THREE.DoubleSide });
  const normals = normalMaterial();
  const debugMats = new Set<THREE.Material>([grey, normals]);
  const helper = new THREE.CameraHelper(key.shadow.camera);
  helper.visible = false;
  scene.add(helper);
  let meshes: THREE.Mesh[] = [];
  let frame = 0;
  let fps = 0;
  let fpsFrames = 0;
  let fpsClock = performance.now();
  let shadowDirty = true;
  // renderer.info is reset by every pass; count whole frames instead (scene, GTAO, ink, shadows)
  renderer.info.autoReset = false;
  const frameStats = { calls: 0, triangles: 0, points: 0, lines: 0 };

  // ------------------------------------------------------------------ scene inventory
  const matsOf = (m: THREE.Mesh): THREE.Material[] => (Array.isArray(m.material) ? m.material : [m.material]);
  const isOverlay = (mat: THREE.Material) => mat === h.bank.outlineMat || mat.blending === THREE.AdditiveBlending;

  function collect(): THREE.Mesh[] {
    const out: THREE.Mesh[] = [];
    const roots = [...h.pieces().map((p) => p.root), h.box(), stage.pedestal].filter((r): r is THREE.Object3D => !!r);
    for (const r of roots) {
      r.traverse((o) => {
        const m = o as THREE.Mesh;
        if (!m.isMesh) return;
        const mat = original.get(m) ?? m.material;
        if ((Array.isArray(mat) ? mat : [mat]).some(isOverlay)) return;
        out.push(m);
      });
    }
    return out;
  }

  function components(): Component[] {
    const list: Component[] = [];
    for (const p of h.pieces()) {
      list.push({ key: `peca:${p.id}`, label: p.id, group: 'Peças', objects: () => [p.root] });
      const seen = new Set<string>();
      p.root.traverse((o) => {
        if (o === p.root || !o.name || o.name === p.id || /_\d+$/.test(o.name) || seen.has(o.name)) return;
        seen.add(o.name);
        const name = o.name;
        list.push({ key: `no:${p.id}/${name}`, label: `${p.id} › ${name}`, group: 'Sub-nós', objects: () => {
          const found: THREE.Object3D[] = [];
          p.root.traverse((c) => c.name === name && found.push(c));
          return found;
        } });
      });
    }
    const slots = ['gold', 'trim', 'pale', 'dark', 'gem', 'inner'];
    for (const s of slots) {
      list.push({ key: `slot:${s}`, label: `material ${s}`, group: 'Slots de material', objects: () => h.bank.debugEntries().filter((e) => e.slot === s).map((e) => e.mesh) });
    }
    const box = h.box();
    if (box) list.push({ key: 'cena:caixa', label: 'caixa de Pandora', group: 'Cena', objects: () => [box] });
    list.push(
      { key: 'cena:pedestal', label: 'pedestal', group: 'Cena', objects: () => [stage.pedestal] },
      { key: 'cena:ceu', label: 'céu (cúpula)', group: 'Cena', objects: () => [stage.sky.dome] },
      { key: 'cena:estrelas', label: 'estrelas', group: 'Cena', objects: () => [stage.stars] },
      { key: 'cena:brilho', label: 'brilho do piso', group: 'Cena', objects: () => [stage.glow] },
      { key: 'cena:cosmo', label: 'partículas do cosmo', group: 'Cena', objects: () => [h.cosmo] },
    );
    return list;
  }

  // ------------------------------------------------------------------ appliers
  function applyShadowMap() {
    key.castShadow = st.shadowMap;
    shadowDirty = true;
  }
  function applyBaked() {
    OCCLUSION.uOccNear.value = st.baked ? defaults.occ.near : 0;
    OCCLUSION.uOccFar.value = st.baked ? defaults.occ.far : 0;
    OCCLUSION.uEdge.value = st.baked ? defaults.occ.edge : 0;
  }
  function applyBackDim() {
    OCCLUSION.uBackDim.value = st.backDim ? defaults.occ.back : 1;
  }
  function applyEnv() {
    scene.environment = st.env ? defaults.env : null;
  }
  function applyTextures() {
    if (!st.textures) {
      for (const m of meshes) for (const mat of matsOf(m)) {
        if (debugMats.has(mat) || strippedMaps.has(mat)) continue;
        const saved: Partial<Record<(typeof MAP_KEYS)[number], THREE.Texture>> = {};
        const rec = mat as unknown as Record<string, THREE.Texture | null>;
        for (const k of MAP_KEYS) if (rec[k]) {
          saved[k] = rec[k]!;
          rec[k] = null;
        }
        strippedMaps.set(mat, saved);
        if (Object.keys(saved).length) mat.needsUpdate = true;
      }
    } else {
      for (const [mat, saved] of strippedMaps) {
        const rec = mat as unknown as Record<string, THREE.Texture | null>;
        for (const [k, t] of Object.entries(saved)) rec[k] = t;
        if (Object.keys(saved).length) mat.needsUpdate = true;
      }
      strippedMaps.clear();
    }
  }
  function texturesFound(): number {
    let n = 0;
    const seen = new Set<THREE.Material>();
    for (const m of meshes) for (const mat of [...matsOf(m), ...(original.has(m) ? [original.get(m)].flat() as THREE.Material[] : [])]) {
      if (seen.has(mat)) continue;
      seen.add(mat);
      const rec = mat as unknown as Record<string, THREE.Texture | null>;
      for (const k of MAP_KEYS) if (rec[k]) n++;
      const saved = strippedMaps.get(mat);
      if (saved) n += Object.keys(saved).length;
    }
    return n;
  }
  function applyPixelRatio(force = false) {
    const w = Math.max(1, renderer.domElement.clientWidth);
    const hgt = Math.max(1, renderer.domElement.clientHeight);
    const pr = st.pixelRatio === 'auto' ? autoPR : Number(st.pixelRatio);
    // the composer's targets must follow too, or later frames stay supersampled
    if (!force && Math.abs(renderer.getPixelRatio() - pr) < 1e-6 && composer.renderTarget1.width === Math.floor(w * pr)) return;
    renderer.setPixelRatio(pr);
    renderer.setSize(w, hgt, false);
    composer.setPixelRatio(pr);
    composer.setSize(w, hgt);
    bloom.resolution.set(w * pr * 0.5, hgt * pr * 0.5);
  }
  function applySamples(n: number) {
    for (const rt of [composer.renderTarget1, composer.renderTarget2]) {
      rt.samples = n;
      rt.dispose();
    }
  }
  function applyZoom() {
    controls.minDistance = st.freeZoom ? 0.02 : defaults.zoom.min;
    controls.maxDistance = st.freeZoom ? 40 : defaults.zoom.max;
    controls.maxPolarAngle = st.freeZoom ? Math.PI : defaults.zoom.polar;
  }
  function setHidden(k: string, on: boolean) {
    if (on) hidden.add(k);
    else {
      hidden.delete(k);
      const comp = comps.find((c) => c.key === k);
      for (const o of comp?.objects() ?? []) {
        const v = prevVisible.get(o);
        if (v !== undefined) o.visible = v;
        prevVisible.delete(o);
      }
    }
    shadowDirty = true;
  }

  // ------------------------------------------------------------------ per frame
  h.setHook(() => {
    frame++;
    Object.assign(frameStats, { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, points: renderer.info.render.points, lines: renderer.info.render.lines });
    renderer.info.reset();
    if (frame % 30 === 1) meshes = collect();
    // shading override (the bank may swap materials on a finish change; keep the override on top)
    const want = st.shading === 'original' ? null : st.shading === 'grey' ? grey : normals;
    normals.uniforms['uMode'].value = st.shading === 'faces' ? 1 : st.shading === 'deviation' ? 2 : 0;
    for (const m of meshes) {
      if (want) {
        if (m.material !== want) {
          if (!debugMats.has(m.material as THREE.Material)) original.set(m, m.material);
          m.material = want;
        }
      } else {
        const o = original.get(m);
        if (o) {
          m.material = o;
          original.delete(m);
        }
      }
    }
    if (st.wireframe) {
      for (const m of meshes) for (const mat of matsOf(m) as Wireable[]) if (!mat.wireframe) {
        mat.wireframe = true;
        wired.add(mat);
      }
    } else if (wired.size) {
      for (const mat of wired) (mat as Wireable).wireframe = false;
      wired.clear();
    }
    if (!st.textures) applyTextures();
    // passes: the viewer re-enables some every frame, so the panel wins here
    const analytic = st.shading === 'normals' || st.shading === 'faces' || st.shading === 'deviation';
    if (gtao) gtao.enabled = gtao.enabled && st.gtao && !analytic;
    bloom.enabled = st.bloom && !analytic;
    renderer.toneMapping = analytic ? THREE.NoToneMapping : defaults.toneMapping;
    // visibility
    for (const k of hidden) {
      const comp = comps.find((c) => c.key === k);
      for (const o of comp?.objects() ?? []) {
        if (!prevVisible.has(o)) prevVisible.set(o, o.visible);
        o.visible = false;
      }
    }
    // resolution
    if (st.pixelRatio === 'auto') autoPR = renderer.getPixelRatio();
    else applyPixelRatio();
    // shadows
    helper.visible = st.shadowHelper;
    if (st.shadowHelper) helper.update();
    if (shadowDirty || st.shadowEveryFrame) {
      renderer.shadowMap.needsUpdate = true;
      shadowDirty = false;
    }
    fpsFrames++;
    const now = performance.now();
    if (now - fpsClock > 500) {
      fps = (fpsFrames * 1000) / (now - fpsClock);
      fpsFrames = 0;
      fpsClock = now;
    }
  });

  // ------------------------------------------------------------------ DOM
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.append(style);
  const root = document.createElement('div');
  root.id = 'armor-debug';
  root.innerHTML = '<header><span>Diagnóstico do renderizador</span><button type="button" title="Recolher">–</button></header>';
  root.querySelector('header button')!.addEventListener('click', () => root.classList.toggle('min'));
  document.body.append(root);
  // keys typed in the panel must not reach the viewer's shortcuts
  root.addEventListener('keydown', (e) => e.stopPropagation());

  const controlsById = new Map<string, Control>();
  const section = (title: string, open = true) => {
    const d = document.createElement('details');
    d.open = open;
    d.innerHTML = `<summary>${title}</summary>`;
    root.append(d);
    return d;
  };
  const text = (parent: HTMLElement, html: string, cls = 'note') => {
    const p = document.createElement('div');
    p.className = cls;
    p.innerHTML = html;
    parent.append(p);
    return p;
  };
  function check(parent: HTMLElement, id: string, label: string, get: () => boolean, set: (v: boolean) => void, cls = '') {
    const l = document.createElement('label');
    if (cls) l.className = cls;
    const i = document.createElement('input');
    i.type = 'checkbox';
    l.append(i, document.createTextNode(label));
    parent.append(l);
    const c: Control = { get, set: (v) => set(!!v), sync: () => (i.checked = get()) };
    i.addEventListener('change', () => {
      set(i.checked);
      syncAll();
    });
    controlsById.set(id, c);
    c.sync();
    return c;
  }
  function select(parent: HTMLElement, id: string, label: string, options: Record<string, string>, get: () => string, set: (v: string) => void) {
    const l = document.createElement('label');
    l.className = 'row';
    const s = document.createElement('select');
    for (const [v, t] of Object.entries(options)) s.append(new Option(t, v));
    l.append(document.createTextNode(label), s);
    parent.append(l);
    const c: Control = { get, set: (v) => set(String(v)), sync: () => (s.value = get()) };
    s.addEventListener('change', () => {
      set(s.value);
      syncAll();
    });
    controlsById.set(id, c);
    c.sync();
    return c;
  }
  function range(parent: HTMLElement, id: string, label: string, min: number, max: number, step: number, get: () => number, set: (v: number) => void, fmt: (v: number) => string) {
    const l = document.createElement('label');
    l.className = 'row';
    const i = document.createElement('input');
    i.type = 'range';
    Object.assign(i, { min: String(min), max: String(max), step: String(step) });
    const v = document.createElement('span');
    v.className = 'val';
    l.append(document.createTextNode(label), i, v);
    parent.append(l);
    const c: Control = { get, set: (x) => set(Number(x)), sync: () => {
      i.value = String(get());
      v.textContent = fmt(get());
    } };
    i.addEventListener('input', () => {
      set(Number(i.value));
      c.sync();
    });
    controlsById.set(id, c);
    c.sync();
    return c;
  }
  const syncAll = () => controlsById.forEach((c) => c.sync());

  // --- shadows
  const sh = section('Sombras');
  check(sh, 'shadowsAll', 'Todas as sombras', () => st.shadowMap && st.gtao && st.baked && st.backDim, (v) => {
    st.shadowMap = st.gtao = st.baked = st.backDim = v;
    if (!gtao) st.gtao = false;
    applyShadowMap();
    applyBaked();
    applyBackDim();
  });
  check(sh, 'shadowMap', 'Mapa de sombra (luz principal)', () => st.shadowMap, (v) => {
    st.shadowMap = v;
    applyShadowMap();
  }, 'sub');
  check(sh, 'gtao', gtao ? 'Sombra de contato em tela (GTAO)' : 'GTAO (inativo neste aparelho)', () => st.gtao, (v) => (st.gtao = v && !!gtao), 'sub');
  check(sh, 'baked', 'Oclusão assada nos vértices (COLOR_0)', () => st.baked, (v) => {
    st.baked = v;
    applyBaked();
  }, 'sub');
  check(sh, 'backDim', 'Escurecer faces internas (×0,3)', () => st.backDim, (v) => {
    st.backDim = v;
    applyBackDim();
  }, 'sub');
  select(sh, 'mapSize', 'Resolução do mapa', { 1024: '1024', 2048: '2048', 4096: '4096' }, () => String(key.shadow.mapSize.x), (v) => {
    key.shadow.mapSize.set(Number(v), Number(v));
    shadowDirty = true;
  });
  select(sh, 'shadowType', 'Filtro', { [THREE.BasicShadowMap]: 'Basic (sem filtro)', [THREE.PCFShadowMap]: 'PCF', [THREE.VSMShadowMap]: 'VSM' },
    () => String(renderer.shadowMap.type), (v) => {
      renderer.shadowMap.type = Number(v) as THREE.ShadowMapType;
      shadowDirty = true;
    });
  range(sh, 'bias', 'bias', -0.005, 0.005, 0.0001, () => key.shadow.bias, (v) => (key.shadow.bias = v), (v) => v.toFixed(4));
  range(sh, 'normalBias', 'normalBias', 0, 0.1, 0.001, () => key.shadow.normalBias, (v) => (key.shadow.normalBias = v), (v) => v.toFixed(3));
  range(sh, 'radius', 'raio PCF', 0, 8, 0.1, () => key.shadow.radius, (v) => (key.shadow.radius = v), (v) => v.toFixed(1));
  check(sh, 'shadowEveryFrame', 'Redesenhar o mapa a cada quadro', () => st.shadowEveryFrame, (v) => (st.shadowEveryFrame = v));
  check(sh, 'shadowHelper', 'Mostrar o volume da câmera de sombra', () => st.shadowHelper, (v) => (st.shadowHelper = v));
  const shadowInfo = text(sh, '');
  const shBtns = document.createElement('div');
  shBtns.className = 'btns';
  const resetShadow = document.createElement('button');
  resetShadow.textContent = 'valores do site';
  resetShadow.addEventListener('click', () => {
    key.shadow.bias = defaults.bias;
    key.shadow.normalBias = defaults.normalBias;
    key.shadow.radius = defaults.radius;
    key.shadow.mapSize.set(defaults.mapSize, defaults.mapSize);
    renderer.shadowMap.type = THREE.PCFShadowMap;
    shadowDirty = true;
    syncAll();
  });
  shBtns.append(resetShadow);
  sh.append(shBtns);

  // --- materials
  const ma = section('Materiais');
  select(ma, 'shading', 'Sombreamento', SHADING, () => st.shading, (v) => (st.shading = v as Shading));
  text(ma, 'Normais: cor = direção (espaço da câmera). Magenta = face de trás visível (interior de casca aberta ou face invertida). Desvio: azul 0°, verde 22°, vermelho ≥45°; branco = normal apontando para longe da câmera; verde puro = normal nula.');
  check(ma, 'wireframe', 'Wireframe (pesado no modelo completo)', () => st.wireframe, (v) => (st.wireframe = v));
  check(ma, 'textures', 'Texturas e normal maps', () => st.textures, (v) => {
    st.textures = v;
    applyTextures();
  });
  const texInfo = text(ma, '');
  check(ma, 'polish', 'Variação procedural de polimento', () => st.polish, (v) => {
    st.polish = v;
    OCCLUSION.uPolish.value = v ? 1 : 0;
  });
  check(ma, 'env', 'Reflexo do estúdio (environment)', () => st.env, (v) => {
    st.env = v;
    applyEnv();
  });

  // --- render
  const re = section('Renderizador');
  check(re, 'bloom', 'Bloom', () => st.bloom, (v) => (st.bloom = v));
  const maxSamples = renderer.capabilities.maxSamples;
  select(re, 'msaa', 'MSAA da cena', Object.fromEntries([0, 2, 4, 8].filter((n) => n <= maxSamples).map((n) => [n, n ? `${n}×` : 'desligado'])),
    () => String(composer.renderTarget1.samples), (v) => applySamples(Number(v)));
  select(re, 'pixelRatio', 'Resolução interna', { auto: 'automática (site)', 0.5: '0,5×', 0.75: '0,75×', 1: '1×', 1.5: '1,5×', 2: '2×', 3: '3×' },
    () => st.pixelRatio, (v) => {
      st.pixelRatio = v;
      applyPixelRatio(true);
    });
  select(re, 'near', 'Plano near da câmera', { 0.001: '0,001 m', 0.005: '0,005 m', 0.01: '0,01 m', 0.05: '0,05 m', 0.1: '0,1 m (site)', 0.25: '0,25 m', 0.5: '0,5 m' },
    () => String(camera.near), (v) => {
      camera.near = Number(v);
      camera.updateProjectionMatrix();
    });
  const renderInfo = document.createElement('pre');
  re.append(renderInfo);

  // --- camera
  const ca = section('Câmera');
  check(ca, 'freeZoom', 'Zoom livre (sem os limites do site)', () => st.freeZoom, (v) => {
    st.freeZoom = v;
    applyZoom();
  });
  const camInfo = document.createElement('pre');
  ca.append(camInfo);
  const camBtns = document.createElement('div');
  camBtns.className = 'btns';
  const copy = document.createElement('button');
  copy.textContent = 'copiar câmera';
  copy.addEventListener('click', () => void navigator.clipboard?.writeText(JSON.stringify(cameraState())));
  const camInput = document.createElement('input');
  camInput.type = 'text';
  camInput.placeholder = '{"position":[x,y,z],"target":[x,y,z]} + Enter';
  camInput.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    try {
      const c = JSON.parse(camInput.value) as { position: number[]; target: number[] };
      setCamera(c.position, c.target);
    } catch {
      camInput.value = '';
    }
  });
  camBtns.append(copy);
  ca.append(camBtns, camInput);
  const focusSel = document.createElement('select');
  focusSel.append(new Option('focar componente…', ''));
  for (const p of h.pieces()) focusSel.append(new Option(p.id, p.id));
  focusSel.addEventListener('change', () => {
    if (focusSel.value) focus(focusSel.value);
    focusSel.value = '';
  });
  const fl = document.createElement('label');
  fl.className = 'row';
  fl.append(focusSel);
  ca.append(fl);

  // --- inspection
  const ins = section('Inspecionar (Alt + clique)');
  const pickInfo = document.createElement('pre');
  pickInfo.textContent = 'Alt + clique na armadura: peça, sub-nó, slot, normal e distância.';
  ins.append(pickInfo);
  const onPick = (e: PointerEvent) => {
    if (!e.altKey) return;
    e.stopPropagation();
    const r = pick(e.clientX, e.clientY);
    pickInfo.textContent = r ? JSON.stringify(r, null, 1).replace(/[{}"]/g, '').trim() : 'nada sob o cursor';
    console.info('[armor-debug] pick', r);
  };
  renderer.domElement.addEventListener('pointerdown', onPick, true);

  // --- components
  const co = section('Componentes', false);
  const coBtns = document.createElement('div');
  coBtns.className = 'btns';
  co.append(coBtns);
  const comps = components();
  let group = '';
  for (const c of comps) {
    if (c.group !== group) {
      group = c.group;
      text(co, group, 'grp');
    }
    check(co, `hide:${c.key}`, c.label, () => !hidden.has(c.key), (v) => setHidden(c.key, !v), c.group === 'Sub-nós' ? 'sub' : '');
  }
  const isolate = (keys: string[], on: boolean) => {
    for (const k of keys) setHidden(k, on);
    syncAll();
  };
  const sceneKeys = ['cena:pedestal', 'cena:ceu', 'cena:estrelas', 'cena:brilho', 'cena:cosmo'];
  for (const [label, fn] of [
    ['só a armadura', () => isolate(sceneKeys, true)],
    ['mostrar tudo', () => isolate(comps.map((c) => c.key), false)],
  ] as Array<[string, () => void]>) {
    const b = document.createElement('button');
    b.textContent = label;
    b.addEventListener('click', fn);
    coBtns.append(b);
  }

  // ------------------------------------------------------------------ inspection
  function cameraState() {
    const r = (v: THREE.Vector3) => v.toArray().map((x) => Math.round(x * 10000) / 10000);
    return { position: r(camera.position), target: r(controls.target) };
  }
  function setCamera(position: number[], target: number[]) {
    h.stopGlide();
    camera.position.set(position[0], position[1], position[2]);
    controls.target.set(target[0], target[1], target[2]);
    camera.lookAt(controls.target);
    controls.update();
  }
  /** What lies under a viewport point (CSS pixels): piece, sub-node, slot, face side and normal. */
  function pick(clientX: number, clientY: number) {
    const rect = renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2(((clientX - rect.left) / rect.width) * 2 - 1, -((clientY - rect.top) / rect.height) * 2 + 1);
    const ray = new THREE.Raycaster();
    ray.setFromCamera(ndc, camera);
    const roots = [...h.pieces().map((p) => p.root), h.box()].filter((o): o is THREE.Object3D => !!o && o.visible);
    const hit = ray.intersectObjects(roots, true).find((x) => {
      let o: THREE.Object3D | null = x.object;
      while (o) {
        if (!o.visible) return false;
        o = o.parent;
      }
      return true;
    });
    if (!hit) return null;
    const mesh = hit.object as THREE.Mesh;
    const entry = h.bank.debugEntries().find((e) => e.mesh === mesh);
    const names: string[] = [];
    for (let o: THREE.Object3D | null = mesh; o; o = o.parent) if (o.name) names.unshift(o.name);
    const r3 = (v: THREE.Vector3) => v.toArray().map((x) => Math.round(x * 10000) / 10000);
    const worldNormal = hit.face ? hit.face.normal.clone().transformDirection(mesh.matrixWorld) : null;
    const toCam = camera.position.clone().sub(hit.point).normalize();
    return {
      piece: entry?.owner ?? String(mesh.userData['piece'] ?? '?'),
      node: names.join(' › '),
      slot: entry?.slot ?? '?',
      point: r3(hit.point),
      distance: Math.round(hit.distance * 1000) / 1000,
      // winding as stored: the geometric normal of the triangle, not the smoothed one
      faceNormal: worldNormal ? r3(worldNormal) : null,
      // three.js flips the front face of mirrored meshes, so a locally front triangle stays front
      facesCamera: worldNormal ? worldNormal.dot(toCam) > 0 : null,
      triangle: hit.faceIndex ?? null,
    };
  }

  /** World bounds of every visible piece (and of the named sub-nodes when asked). */
  function bounds(sub = false) {
    const out: Record<string, { min: number[]; max: number[]; center: number[] }> = {};
    const add = (name: string, o: THREE.Object3D) => {
      const b = new THREE.Box3().setFromObject(o);
      if (b.isEmpty()) return;
      const r = (v: THREE.Vector3) => v.toArray().map((x) => Math.round(x * 1000) / 1000);
      out[name] = { min: r(b.min), max: r(b.max), center: r(b.getCenter(new THREE.Vector3())) };
    };
    for (const p of h.pieces()) {
      if (!p.root.visible) continue;
      add(p.id, p.root);
      if (sub) p.root.traverse((o) => {
        if (o !== p.root && o.name && !/_\d+$/.test(o.name)) add(`${p.id}/${o.name}`, o);
      });
    }
    return out;
  }
  /** Frames a piece from the current viewing direction. */
  function focus(id: string) {
    const p = h.pieces().find((x) => x.id === id);
    if (!p) return;
    const b = new THREE.Box3().setFromObject(p.root);
    if (b.isEmpty()) return;
    const c = b.getCenter(new THREE.Vector3());
    const r = b.getSize(new THREE.Vector3()).length() * 0.5;
    const dir = camera.position.clone().sub(controls.target).normalize();
    const d = r / Math.sin(THREE.MathUtils.degToRad(camera.fov * 0.5)) * 0.9;
    setCamera(c.clone().addScaledVector(dir, d).toArray(), c.toArray());
  }

  /** Depth step of a 24-bit perspective buffer at distance d (metres). */
  const depthStep = (d: number, bits = 24) => (d * d * (camera.far - camera.near)) / (camera.far * camera.near * 2 ** bits);
  function sceneDepthBits(): string {
    try {
      const props = renderer.properties.get(composer.renderTarget1) as Record<string, unknown>;
      const rb = (props['__webglDepthRenderbuffer'] ?? props['__webglDepthbuffer']) as WebGLRenderbuffer | WebGLRenderbuffer[] | undefined;
      const one = Array.isArray(rb) ? rb[0] : rb;
      if (!one) return 'renderbuffer não exposto';
      gl.bindRenderbuffer(gl.RENDERBUFFER, one);
      const bits = gl.getRenderbufferParameter(gl.RENDERBUFFER, gl.RENDERBUFFER_DEPTH_SIZE) as number;
      const samples = gl.getRenderbufferParameter(gl.RENDERBUFFER, gl.RENDERBUFFER_SAMPLES) as number;
      gl.bindRenderbuffer(gl.RENDERBUFFER, null);
      return `${bits} bits, ${samples} amostras`;
    } catch {
      return 'indisponível';
    }
  }
  function info() {
    const canvas = renderer.domElement;
    const rect = canvas.getBoundingClientRect();
    const buf = renderer.getDrawingBufferSize(new THREE.Vector2());
    const native = rect.width * devicePixelRatio;
    const attrs = gl.getContextAttributes();
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    const gpu = dbg ? String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) : String(gl.getParameter(gl.RENDERER));
    const cam = key.shadow.camera;
    const sw = cam.right - cam.left;
    const shgt = cam.top - cam.bottom;
    const size = key.shadow.mapSize.x;
    const texel = Math.max(sw, shgt) / size;
    const dist = camera.position.distanceTo(controls.target);
    const ri = renderer.info;
    return {
      gpu,
      fps: Math.round(fps),
      canvasCss: [canvas.clientWidth, canvas.clientHeight],
      onScreenPx: [Math.round(rect.width * devicePixelRatio), Math.round(rect.height * devicePixelRatio)],
      drawingBuffer: [buf.x, buf.y],
      pixelRatio: renderer.getPixelRatio(),
      internalVsNative: buf.x / native,
      contextAntialias: attrs?.antialias ?? null,
      contextDepth: attrs?.depth ?? null,
      sceneTarget: { samples: composer.renderTarget1.samples, type: composer.renderTarget1.texture.type === THREE.HalfFloatType ? 'HalfFloat' : String(composer.renderTarget1.texture.type), depth: sceneDepthBits() },
      gtao: gtao ? { enabled: gtao.enabled, size: [gtao.width, gtao.height] } : null,
      bloom: { enabled: bloom.enabled, size: [Math.round(bloom.resolution.x), Math.round(bloom.resolution.y)] },
      camera: { near: camera.near, far: camera.far, ratio: camera.far / camera.near, logDepth: renderer.capabilities.logarithmicDepthBuffer, reversedDepth: renderer.capabilities.reversedDepthBuffer, distance: dist },
      depthStepAtTarget_mm: depthStep(dist) * 1000,
      depthStepAt1m_mm: depthStep(1) * 1000,
      shadow: { size, type: renderer.shadowMap.type, frustum: [sw, shgt], texel_mm: texel * 1000, bias: key.shadow.bias, normalBias: key.shadow.normalBias, normalBiasTexels: key.shadow.normalBias / texel, radius: key.shadow.radius, depthStep_um: ((cam.far - cam.near) / 2 ** 24) * 1e6 },
      draw: { calls: frameStats.calls, triangles: frameStats.triangles, lines: frameStats.lines, programs: ri.programs?.length ?? 0, geometries: ri.memory.geometries, textures: ri.memory.textures },
      texturesOnCloth: texturesFound(),
      cameraState: cameraState(),
    };
  }
  const n = (x: number, d = 2) => x.toLocaleString('pt-BR', { maximumFractionDigits: d, minimumFractionDigits: d });
  function paintInfo() {
    const i = info();
    renderInfo.textContent = [
      `GPU      ${i.gpu}`,
      `quadro   ${i.fps} fps · ${i.draw.calls} chamadas · ${(i.draw.triangles / 1e6).toFixed(2)} M tri (todos os passes)`,
      `canvas   ${i.canvasCss.join('×')} px de projeto`,
      `na tela  ${i.onScreenPx.join('×')} px físicos`,
      `buffer   ${i.drawingBuffer.join('×')} (pixelRatio ${n(i.pixelRatio)})`,
      `interno  ${n(i.internalVsNative * 100, 0)}% da resolução nativa`,
      `AA       contexto ${i.contextAntialias ? 'sim' : 'não'} · cena MSAA ${i.sceneTarget.samples}× (${i.sceneTarget.type})`,
      `depth    cena ${i.sceneTarget.depth}`,
      `câmera   near ${i.camera.near} · far ${i.camera.far} · far/near ${n(i.camera.ratio, 0)}`,
      `         log ${i.camera.logDepth ? 'sim' : 'não'} · reverso ${i.camera.reversedDepth ? 'sim' : 'não'}`,
      `passo z  ${n(i.depthStepAtTarget_mm, 4)} mm no alvo (${n(i.camera.distance)} m) · ${n(i.depthStepAt1m_mm, 4)} mm a 1 m`,
      `GTAO     ${i.gtao ? `${i.gtao.enabled ? 'ligado' : 'desligado'} ${i.gtao.size.join('×')}` : 'ausente'}`,
      `bloom    ${i.bloom.enabled ? 'ligado' : 'desligado'} ${i.bloom.size.join('×')}`,
    ].join('\n');
    shadowInfo.innerHTML = `Volume ${n(i.shadow.frustum[0])}×${n(i.shadow.frustum[1])} m em ${i.shadow.size}² → texel de ${n(i.shadow.texel_mm)} mm. ` +
      `normalBias = ${n(i.shadow.normalBiasTexels, 1)} texels. Passo de profundidade ${n(i.shadow.depthStep_um, 2)} µm.`;
    texInfo.textContent = `${i.texturesOnCloth} mapas de textura nos materiais da armadura, caixa e pedestal.`;
    const c = i.cameraState;
    camInfo.textContent = `posição ${c.position.join(', ')}\nalvo    ${c.target.join(', ')}\ndist.   ${n(i.camera.distance, 3)} m`;
  }
  const timer = window.setInterval(paintInfo, 500);
  applyZoom();
  meshes = collect();
  paintInfo();

  const api = {
    set(id: string, v: Value) {
      const c = controlsById.get(id);
      if (!c) throw new Error(`controle desconhecido: ${id}`);
      c.set(v);
      syncAll();
    },
    get: (id: string) => controlsById.get(id)?.get(),
    ids: () => [...controlsById.keys()],
    info,
    camera: cameraState,
    setCamera,
    bounds,
    focus,
    pick,
    /** The viewer internals, for one-off measurements from scripts. */
    handle: h,
    components: () => comps.map((c) => c.key),
    resetAll() {
      for (const k of [...hidden]) setHidden(k, false);
      Object.assign(st, { shadowMap: true, gtao: !!gtao, baked: true, backDim: true, shadowEveryFrame: false, shadowHelper: false, shading: 'original', wireframe: false, polish: true, env: true, bloom: true });
      if (!st.textures) {
        st.textures = true;
        applyTextures();
      }
      applyShadowMap();
      applyBaked();
      applyBackDim();
      applyEnv();
      OCCLUSION.uPolish.value = 1;
      key.shadow.bias = defaults.bias;
      key.shadow.normalBias = defaults.normalBias;
      key.shadow.radius = defaults.radius;
      key.shadow.mapSize.set(defaults.mapSize, defaults.mapSize);
      renderer.shadowMap.type = THREE.PCFShadowMap;
      applySamples(defaults.samples);
      st.pixelRatio = 'auto';
      applyPixelRatio(true);
      camera.near = defaults.near;
      camera.updateProjectionMatrix();
      shadowDirty = true;
      syncAll();
    },
  };
  (window as unknown as { __armorDebug?: typeof api }).__armorDebug = api;

  return () => {
    api.resetAll();
    h.setHook(null);
    renderer.info.autoReset = true;
    renderer.domElement.removeEventListener('pointerdown', onPick, true);
    window.clearInterval(timer);
    scene.remove(helper);
    helper.dispose();
    grey.dispose();
    normals.dispose();
    root.remove();
    style.remove();
    st.freeZoom = false;
    applyZoom();
    delete (window as unknown as { __armorDebug?: unknown }).__armorDebug;
  };
}
