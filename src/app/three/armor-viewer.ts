// The 3D stage. Knows only the ClothModel contract: builds the pieces, flies them between the
// box, object and worn forms, and reports back what the UI needs (pins, dims, thumbnails).
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import type { BlueprintDims, FinishId, FormId } from '../core/state/viewer-state';
import { Cosmo } from './cosmo';
import { createStage, type Stage } from './environment';
import { InkPass } from './ink-pass';
import { MaterialBank } from './materials';
import type { BodyForm, BuiltPiece, Channels, ClothModel, PieceModel } from './model';
import { PandoraBox } from './pandora-box';
import { type Flight, type Pose, clonePose, evalFlight, flightProgress } from './pose';

export interface ViewerEvents {
  transition(active: boolean): void;
  land(id: string): void;
  select(id: string | null): void;
  dims(d: BlueprintDims | null): void;
  thumbs(forms: Partial<Record<FormId, string>>): void;
  height(h: number): void;
}

/** Internals handed to the ?debug=1 diagnostics panel (debug-panel.ts). */
export interface ViewerDebugHandle {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  composer: EffectComposer;
  gtao: GTAOPass | null;
  bloom: UnrealBloomPass;
  ink: InkPass;
  stage: Stage;
  bank: MaterialBank;
  cosmo: THREE.Points;
  pieces(): Array<{ id: string; root: THREE.Object3D }>;
  box(): THREE.Object3D | null;
  /** Called every frame right before the composer renders, after the viewer's own updates. */
  setHook(fn: ((dt: number) => void) | null): void;
  /** Cancels a scripted camera glide, so the panel can place the camera. */
  stopGlide(): void;
}

export interface ScreenPoint {
  x: number;
  y: number;
  visible: boolean;
}

interface Runtime {
  model: PieceModel;
  built: BuiltPiece;
  base: Pose;
  off: THREE.Vector3;
  flight: Flight | null;
  hot: THREE.Vector3;
}

interface Scheduled {
  at: number;
  fn: () => void;
  done: boolean;
}

interface CamGoal {
  t: number;
  dur: number;
  fromTarget: THREE.Vector3;
  toTarget: THREE.Vector3;
  fromSph: THREE.Spherical;
  toSph: THREE.Spherical;
}

export const BOX_PIECE = 'caixa';
const FOV = 30;
/** Depth range: precision grows with near; nothing comes closer than 0.1 m within the zoom limits. */
const NEAR = 0.1;
const FAR = 90;
/** Upper bound of the internal resolution; the frame-rate governor lowers it on slow machines. */
const MAX_PIXEL_RATIO_RICH = 2.5;
const MAX_PIXEL_RATIO_LITE = 1.75;
const DEFAULT_AZIMUTH = 0.62;
const DEFAULT_POLAR = 1.36;
const tmpV = new THREE.Vector3();
const tmpBox = new THREE.Box3();

export class ArmorViewer {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene = new THREE.Scene();
  private readonly camera = new THREE.PerspectiveCamera(FOV, 16 / 9, NEAR, FAR);
  private readonly controls: OrbitControls;
  private readonly composer: EffectComposer;
  private readonly bloom: UnrealBloomPass;
  /** Screen-space contact shadows between pieces; only on capable desktops. */
  private readonly gtao: GTAOPass | null = null;
  /** Ink lines for the anime finish and the technical drawing. */
  private readonly ink: InkPass;
  private readonly bank = new MaterialBank();
  private readonly stage: Stage;
  private readonly cosmo = new Cosmo();
  private readonly timer = new THREE.Timer();
  private readonly reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

  private model: ClothModel | null = null;
  private box: PandoraBox | null = null;
  private pieces: Runtime[] = [];
  private pickables: THREE.Object3D[] = [];
  private offsets: Record<FormId, Map<string, THREE.Vector3>> = { box: new Map(), object: new Map(), worn: new Map() };

  private form: FormId = 'box';
  private time = 0;
  private tTrans = 0;
  private transitioning = false;
  private schedule: Scheduled[] = [];
  private ch: Channels = { wings: 0, draw: 0 };
  private chTarget: Channels = { wings: 0, draw: 0 };
  private explode = 0;
  private explodeTarget = 0;
  private boxOpenTarget = 0;
  private boxPresenceTarget = 1;
  private cosmoLevel = 0;
  private cosmoTarget = 0;
  private selected: string | null = null;
  private finish: FinishId = 'classic';
  private blueprint = false;
  private camGoal: CamGoal | null = null;
  private dimsClock = 0;
  private thumbTimer = 0;
  private down: { x: number; y: number } | null = null;
  private hoverClock = 0;
  private disposed = false;
  private shadowFrames = 3;
  private introHold = 0;
  private pending: FormId | null = null;
  private savedBackground: THREE.Texture | THREE.Color | null = null;
  private debugHook: ((dt: number) => void) | null = null;
  private stageScale = 1;
  private prCap = richDevice() ? MAX_PIXEL_RATIO_RICH : MAX_PIXEL_RATIO_LITE;
  private perf = { time: 0, frames: 0, settle: 4 };

  constructor(private readonly canvas: HTMLCanvasElement, private readonly events: ViewerEvents) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.92;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    // the shadow map is redrawn only while something moves (see tick)
    this.renderer.shadowMap.autoUpdate = false;
    this.renderer.shadowMap.needsUpdate = true;
    // nothing exists below the plinth: the box sinks through it like a lift
    this.renderer.clippingPlanes = [new THREE.Plane(new THREE.Vector3(0, 1, 0), 0.23)];

    this.stage = createStage(this.renderer, this.scene, richDevice());
    this.savedBackground = this.scene.background;
    this.scene.add(this.cosmo.points);

    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.minDistance = 1.4;
    this.controls.maxDistance = 11;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.controls.autoRotateSpeed = 0.9;
    this.controls.addEventListener('start', () => (this.camGoal = null));

    const rt = new THREE.WebGLRenderTarget(16, 16, { samples: 4, type: THREE.HalfFloatType });
    this.composer = new EffectComposer(this.renderer, rt);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.ink = new InkPass(this.scene, this.camera);
    this.ink.enabled = false;
    this.composer.addPass(this.ink);
    if (richDevice()) {
      this.gtao = new GTAOPass(this.scene, this.camera, 16, 16);
      this.gtao.updateGtaoMaterial({ radius: 0.16, distanceExponent: 1.5, thickness: 1.0, scale: 1.0, samples: 16, distanceFallOff: 1, screenSpaceRadius: false });
      this.gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 5, radiusExponent: 1, rings: 2, samples: 16 });
      this.gtao.blendIntensity = 0.8;
      this.composer.addPass(this.gtao);
    }
    this.bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.22, 0.35, 1.4);
    this.composer.addPass(this.bloom);
    this.composer.addPass(new OutputPass());

    canvas.addEventListener('pointerdown', this.onDown);
    canvas.addEventListener('pointerup', this.onUp);
    canvas.addEventListener('pointermove', this.onMove);
    canvas.addEventListener('dblclick', this.onDbl);
    canvas.addEventListener('keydown', this.onKey);
    this.resize(1);
    this.renderer.setAnimationLoop(this.tick);
  }

  // ---------- loading ----------

  load(model: ClothModel, init: { form: FormId; finish: FinishId; exploded: boolean; intro: boolean }) {
    this.model = model;
    this.stage.setSign(model.id);
    this.box = new PandoraBox(this.bank, model.emblem(), model.boxParts?.() ?? null);
    this.scene.add(this.box.root);
    this.box.root.traverse((o) => {
      o.userData['piece'] = BOX_PIECE;
      if ((o as THREE.Mesh).isMesh) this.pickables.push(o);
    });

    this.buildPieces(model);
    this.setFinish(init.finish);
    this.explodeTarget = init.exploded ? 1 : 0;

    if (init.intro && !this.reduced) {
      this.form = 'box';
      this.box.presence = 0;
      this.boxPresenceTarget = 1;
      this.box.open = 0;
      this.applyCameraInstant('box');
      if (init.form !== 'box') {
        this.introHold = 1.1;
        this.pending = init.form;
      }
    } else {
      this.snapTo(init.form);
    }
    this.thumbTimer = 0.6;
  }

  private buildPieces(model: ClothModel) {
    const boxPose = this.boxPose();
    for (const pm of model.pieces) {
      const built = pm.build(this.bank, pm.id);
      built.root.name = pm.id;
      built.root.traverse((o) => {
        o.userData['piece'] = pm.id;
        if ((o as THREE.Mesh).isMesh) this.pickables.push(o);
      });
      this.scene.add(built.root);
      this.pieces.push({ model: pm, built, base: clonePose(boxPose), off: new THREE.Vector3(), flight: null, hot: new THREE.Vector3(...pm.hotspot) });
    }
    this.computeOffsets();
  }

  /**
   * Replaces the pieces with another version of the same cloth (classic or EX), in place: the
   * form, finish, exploded view, camera and Pandora box stay as they are.
   */
  swapModel(model: ClothModel) {
    for (const r of this.pieces) {
      this.scene.remove(r.built.root);
      this.bank.release(r.built.root);
    }
    this.pickables = this.pickables.filter((o) => o.userData['piece'] === BOX_PIECE);
    this.pieces = [];
    this.model = model;
    this.buildPieces(model);
    const form = this.pending ?? this.form;
    for (const r of this.pieces) {
      r.base = this.poseFor(r.model, form);
      r.off.copy(this.offsets[form].get(r.model.id)!);
    }
    this.ch = { ...model.channels[form] };
    this.chTarget = { ...this.ch };
    this.placePieces(form === 'box' ? 0 : this.explode);
    this.reportHeight();
    this.thumbTimer = 0.6;
  }

  private boxPose(): Pose {
    const h = this.box?.heart ?? new THREE.Vector3(0, 0.41, 0);
    return { p: h.clone(), q: new THREE.Quaternion(), s: new THREE.Vector3(0.02, 0.02, 0.02), hidden: true };
  }

  private poseFor(pm: PieceModel, form: FormId): Pose {
    return form === 'box' ? this.boxPose() : clonePose(pm.poses[form]);
  }

  /** Exploded offsets: spread from the form's centre, plus each piece's hand-tuned extra. */
  private computeOffsets() {
    const forms: BodyForm[] = ['object', 'worn'];
    const spread: Record<BodyForm, THREE.Vector3> = { object: new THREE.Vector3(0.75, 0.55, 1.0), worn: new THREE.Vector3(1.1, 0.5, 1.0) };
    for (const f of forms) {
      const centres = this.pieces.map((r) => this.hotWorld(r.model.poses[f], r.hot));
      const c = centres.reduce((a, b) => a.add(b), new THREE.Vector3()).divideScalar(centres.length);
      this.pieces.forEach((r, i) => {
        if (r.model.anchor) {
          this.offsets[f].set(r.model.id, new THREE.Vector3());
          return;
        }
        const off = centres[i].clone().sub(c).multiply(spread[f]);
        const extra = r.model.explode?.[f];
        if (extra) off.add(new THREE.Vector3(...extra));
        this.offsets[f].set(r.model.id, off);
      });
    }
    for (const r of this.pieces) this.offsets.box.set(r.model.id, new THREE.Vector3());
  }

  private hotWorld(p: Pose, hot: THREE.Vector3): THREE.Vector3 {
    return hot.clone().multiply(p.s).applyQuaternion(p.q).add(p.p);
  }

  /** Jumps straight to a form, no flight. */
  private snapTo(form: FormId) {
    this.form = form;
    for (const r of this.pieces) {
      r.base = this.poseFor(r.model, form);
      r.off.copy(this.offsets[form].get(r.model.id)!);
      r.flight = null;
    }
    this.ch = { ...this.model!.channels[form] };
    this.chTarget = { ...this.ch };
    if (this.box) {
      this.box.presence = this.boxPresenceTarget = form === 'box' ? 1 : 0;
      this.box.open = this.boxOpenTarget = 0;
    }
    this.explode = this.explodeTarget;
    this.placePieces(form === 'box' ? 0 : this.explode);
    this.applyCameraInstant(form);
    this.reportHeight();
  }

  // ---------- public controls ----------

  setForm(form: FormId) {
    if (this.introHold > 0) {
      this.pending = form;
      return;
    }
    if (!this.model || !this.box || form === this.form) return;
    const from = this.form;
    this.form = form;
    const speed = this.reduced ? 0.35 : 1;
    this.tTrans = 0;
    this.schedule = [];
    this.setTransition(true);
    this.chTarget = { ...this.model.channels[form] };

    let start = 0;
    if (from === 'box') {
      this.boxOpenTarget = 1;
      start = 0.55 * speed;
    }
    if (form === 'box') {
      if (this.box.presence < 0.05) this.box.open = 1;
      this.boxOpenTarget = 1;
      this.boxPresenceTarget = 1;
      start = 0.35 * speed;
    }
    const ordered = [...this.pieces].sort((a, b) => a.model.order - b.model.order);
    if (form === 'box') ordered.reverse();
    const stagger = 0.075 * speed;
    const dur = 1.25 * speed;
    const fromCentre = this.centreOf(from);
    const toCentre = this.centreOf(form);
    ordered.forEach((r, i) => {
      const to = this.poseFor(r.model, form);
      const fromPose = clonePose(r.base);
      const out = (p: THREE.Vector3, c: THREE.Vector3) => {
        const d = p.clone().sub(c).setY(0);
        return d.lengthSq() < 1e-4 ? new THREE.Vector3(Math.cos(i * 2.4), 0, Math.sin(i * 2.4)) : d.normalize();
      };
      const spiral = new THREE.Vector3(Math.cos(i * 2.39996), 0, Math.sin(i * 2.39996));
      let c1: THREE.Vector3;
      let c2: THREE.Vector3;
      if (from === 'box') {
        c1 = fromPose.p.clone().add(new THREE.Vector3(0, 1.1 + i * 0.03, 0)).addScaledVector(spiral, 0.3);
        c2 = to.p.clone().addScaledVector(out(to.p, toCentre), 0.45).add(new THREE.Vector3(0, 0.35, 0));
      } else if (form === 'box') {
        c1 = fromPose.p.clone().addScaledVector(out(fromPose.p, fromCentre), 0.45).add(new THREE.Vector3(0, 0.4, 0));
        c2 = to.p.clone().add(new THREE.Vector3(0, 1.25, 0)).addScaledVector(spiral, 0.3);
      } else {
        c1 = fromPose.p.clone().addScaledVector(out(fromPose.p, fromCentre), 0.55).add(new THREE.Vector3(0, 0.3, 0));
        c2 = to.p.clone().addScaledVector(out(to.p, toCentre), 0.55).add(new THREE.Vector3(0, 0.3, 0));
      }
      const boxy = from === 'box' || form === 'box';
      r.flight = {
        from: fromPose,
        to,
        fromOff: r.off.clone(),
        toOff: this.offsets[form].get(r.model.id)!.clone(),
        c1,
        c2,
        delay: start + i * stagger,
        dur,
        spin: (i % 2 ? 1 : -1) * Math.PI * (boxy ? 0.6 : 0.3),
        landed: false,
      };
    });
    const end = start + (ordered.length - 1) * stagger + dur;
    this.cosmoTarget = Math.max(this.cosmoTarget, 0.75);
    if (form !== 'box') {
      // the last pieces leave, the box closes, then it sinks into the plinth
      const close = from === 'box' ? end - 0.45 * speed : 0.1;
      this.at(close, () => (this.boxOpenTarget = 0));
      this.at(close + 0.35 * speed, () => (this.boxPresenceTarget = 0));
    }
    if (form === 'box') this.at(end + 0.05, () => (this.boxOpenTarget = 0));
    this.at(end + (form === 'box' ? 0.7 : 0.25) * speed, () => {
      this.setTransition(false);
      this.reportHeight();
    });
    this.glide(form, Math.min(1.8, end * 0.8));
  }

  setExploded(on: boolean) {
    if (this.explodeTarget === (on ? 1 : 0)) return;
    this.explodeTarget = on ? 1 : 0;
    if (on) this.cosmoTarget = Math.max(this.cosmoTarget, 0.35);
    if (this.model && !this.transitioning) this.glide(this.form, 0.9);
  }

  setFinish(id: FinishId) {
    this.finish = id;
    this.bank.setFinish(id);
    this.shadowFrames = 2;
    this.thumbTimer = 0.4;
  }

  setBlueprint(on: boolean) {
    if (on === this.blueprint) return;
    this.blueprint = on;
    this.bank.setBlueprint(on);
    this.shadowFrames = 2;
    this.stage.stars.visible = !on;
    this.scene.background = on ? new THREE.Color('#07101d') : this.savedBackground;
    if (!on) this.events.dims(null);
    if (!this.model) return;
    const f = this.framing(this.form);
    this.goal(f.target, f.dist, on ? 0 : DEFAULT_AZIMUTH, on ? Math.PI * 0.49 : DEFAULT_POLAR, 1.1);
  }

  setAutoRotate(on: boolean) {
    this.controls.autoRotate = on;
  }

  setSelected(id: string | null) {
    this.selected = id;
  }

  raiseCosmo() {
    this.cosmoTarget = 1.25;
    const b = this.clothBox();
    if (!b.isEmpty()) {
      const c = b.getCenter(new THREE.Vector3());
      const r = b.getSize(new THREE.Vector3()).length() * 0.35;
      this.cosmo.emit(c, r, 260, 1.1);
    }
    this.chTarget = { ...this.chTarget, wings: 1 };
    setTimeout(() => {
      if (this.model && !this.disposed) this.chTarget = { ...this.model.channels[this.form] };
    }, 2600);
  }

  zoom(dir: 1 | -1) {
    const sph = new THREE.Spherical().setFromVector3(tmpV.copy(this.camera.position).sub(this.controls.target));
    const dist = THREE.MathUtils.clamp(sph.radius * (dir > 0 ? 0.8 : 1.25), this.controls.minDistance, this.controls.maxDistance);
    this.goal(this.controls.target.clone(), dist, sph.theta, sph.phi, 0.45);
  }

  /**
   * Large and high-density screens get up to 2.5 device pixels per stage pixel. If the machine
   * cannot hold about 45 fps there, step the internal resolution down (never back up, so it does
   * not oscillate), but not below the old fixed cap.
   */
  private governResolution(dt: number) {
    const p = this.perf;
    if (this.transitioning || document.hidden) {
      p.time = p.frames = 0;
      return;
    }
    if (p.settle > 0) {
      p.settle -= dt;
      return;
    }
    p.time += dt;
    p.frames++;
    if (p.time < 3) return;
    const fps = p.frames / p.time;
    p.time = p.frames = 0;
    const pr = this.renderer.getPixelRatio();
    if (fps < 45 && pr > MAX_PIXEL_RATIO_LITE) {
      this.prCap = Math.max(MAX_PIXEL_RATIO_LITE, pr * 0.85);
      this.resize(this.stageScale);
    }
  }

  debugHandle(): ViewerDebugHandle {
    return {
      renderer: this.renderer,
      scene: this.scene,
      camera: this.camera,
      controls: this.controls,
      composer: this.composer,
      gtao: this.gtao,
      bloom: this.bloom,
      ink: this.ink,
      stage: this.stage,
      bank: this.bank,
      cosmo: this.cosmo.points,
      pieces: () => this.pieces.map((r) => ({ id: r.model.id, root: r.built.root })),
      box: () => this.box?.root ?? null,
      setHook: (fn) => (this.debugHook = fn),
      stopGlide: () => (this.camGoal = null),
    };
  }

  resetView() {
    if (!this.model) return;
    const f = this.framing(this.form);
    this.goal(f.target, f.dist, this.blueprint ? 0 : DEFAULT_AZIMUTH, this.blueprint ? Math.PI * 0.49 : DEFAULT_POLAR, 0.9);
  }

  /** Projects each piece's pin to stage pixels. */
  project(out: Map<string, ScreenPoint>) {
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    const camDir = this.camera.getWorldDirection(new THREE.Vector3());
    for (const r of this.pieces) {
      const obj = r.built.root;
      const p = tmpV.copy(r.hot).applyMatrix4(obj.matrixWorld);
      const toP = p.clone().sub(this.camera.position);
      const front = toP.dot(camDir) > 0;
      p.project(this.camera);
      out.set(r.model.id, { x: ((p.x + 1) / 2) * w, y: ((1 - p.y) / 2) * h, visible: obj.visible && front && !this.transitioning });
    }
    if (this.box) {
      const p = tmpV.set(0.18, 0.62, 0.26).applyMatrix4(this.box.root.matrixWorld).project(this.camera);
      out.set(BOX_PIECE, { x: ((p.x + 1) / 2) * w, y: ((1 - p.y) / 2) * h, visible: this.box.root.visible && this.form === 'box' && !this.transitioning });
    }
  }

  resize(stageScale: number) {
    this.stageScale = stageScale;
    const w = Math.max(1, this.canvas.clientWidth);
    const h = Math.max(1, this.canvas.clientHeight);
    const pr = Math.min(this.prCap, Math.max(0.75, window.devicePixelRatio * stageScale));
    this.renderer.setPixelRatio(pr);
    this.renderer.setSize(w, h, false);
    this.composer.setPixelRatio(pr);
    this.composer.setSize(w, h);
    this.bloom.resolution.set(w * pr * 0.5, h * pr * 0.5);
    this.camera.aspect = w / h;
    // keep the cloth centred in the free area between the side panels
    const portrait = h > w;
    this.camera.setViewOffset(w, h, portrait ? 0 : -44, portrait ? h * 0.075 : 38, w, h);
    this.camera.updateProjectionMatrix();
    this.cosmo.setScale(h * pr, FOV);
  }

  dispose() {
    this.disposed = true;
    this.renderer.setAnimationLoop(null);
    this.timer.dispose();
    this.canvas.removeEventListener('pointerdown', this.onDown);
    this.canvas.removeEventListener('pointerup', this.onUp);
    this.canvas.removeEventListener('pointermove', this.onMove);
    this.canvas.removeEventListener('dblclick', this.onDbl);
    this.canvas.removeEventListener('keydown', this.onKey);
    this.controls.dispose();
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.geometry) m.geometry.dispose();
      const mats = Array.isArray(m.material) ? m.material : m.material ? [m.material] : [];
      for (const mat of mats) mat.dispose();
    });
    this.bank.dispose();
    this.cosmo.dispose();
    this.composer.dispose();
    this.renderer.dispose();
  }

  // ---------- frame ----------

  private readonly tick = (timestamp: number) => {
    this.timer.update(timestamp);
    const dt = Math.min(0.1, this.timer.getDelta());
    this.time += dt;
    if (this.introHold > 0) {
      this.introHold -= dt;
      if (this.introHold <= 0 && this.pending) {
        const f = this.pending;
        this.pending = null;
        this.setForm(f);
      }
    }
    if (this.transitioning || this.schedule.some((s) => !s.done)) {
      this.tTrans += dt;
      for (const s of this.schedule) if (!s.done && this.tTrans >= s.at) {
        s.done = true;
        s.fn();
      }
    }
    const ease = (rate: number) => 1 - Math.exp(-dt * rate);

    for (const r of this.pieces) {
      const f = r.flight;
      if (f) {
        const k = flightProgress(f, this.tTrans);
        evalFlight(f, k, r.base, r.off);
        if (k > 0 && k < 1 && Math.random() < 0.35) this.cosmo.emit(r.built.root.getWorldPosition(tmpV), 0.06, 1, 0.25);
        if (k >= 1 && !f.landed) {
          f.landed = true;
          r.flight = null;
          if (this.form !== 'box') {
            this.events.land(r.model.id);
            this.cosmo.emit(this.hotWorld(r.base, r.hot), 0.08, 10, 0.45);
          }
        }
      }
    }

    this.ch.wings += (this.chTarget.wings - this.ch.wings) * ease(2.2);
    this.ch.draw += (this.chTarget.draw - this.ch.draw) * ease(2.6);
    this.explode += (this.explodeTarget - this.explode) * ease(3.2);
    const ex = this.form === 'box' && !this.transitioning ? 0 : this.explode;

    this.placePieces(ex);

    if (this.box) {
      this.box.open += (this.boxOpenTarget - this.box.open) * ease(this.boxOpenTarget > this.box.open ? 4 : 5);
      this.box.presence += (this.boxPresenceTarget - this.box.presence) * ease(3.2);
      this.box.explode += ((this.form === 'box' ? this.explode : 0) - this.box.explode) * ease(4);
      this.box.update();
    }

    this.cosmoTarget = Math.max(0, this.cosmoTarget - dt * 0.35);
    this.cosmoLevel += (Math.min(1, this.cosmoTarget) - this.cosmoLevel) * ease(4);
    this.bank.glow(this.blueprint ? 0 : this.cosmoLevel, this.selected === BOX_PIECE ? 'box' : this.selected, this.time);
    const anime = this.finish === 'anime';
    if (this.gtao) this.gtao.enabled = !this.blueprint && !anime;
    this.ink.enabled = this.blueprint || anime;
    this.ink.color.set(this.blueprint ? '#69d8f2' : '#2a1602');
    this.ink.strength = this.blueprint ? 0.95 : 0.85;
    this.bloom.strength = this.blueprint ? 0.25 : (anime ? 0.08 : 0.105) + this.cosmoLevel * (anime ? 0.5 : 0.95);
    this.cosmo.ambient(dt, this.clothBox(), this.blueprint ? 0 : 5 + this.cosmoLevel * 90);
    this.cosmo.points.visible = !this.blueprint;
    this.cosmo.update(dt);
    this.stage.update(this.time, this.cosmoLevel, this.blueprint);

    const moving =
      this.transitioning ||
      Math.abs(this.explodeTarget - this.explode) > 1e-3 ||
      Math.abs(this.chTarget.wings - this.ch.wings) > 1e-3 ||
      Math.abs(this.chTarget.draw - this.ch.draw) > 1e-3 ||
      (this.box !== null && (Math.abs(this.boxOpenTarget - this.box.open) > 1e-3 || Math.abs(this.boxPresenceTarget - this.box.presence) > 1e-3));
    if (moving || this.shadowFrames > 0) {
      this.renderer.shadowMap.needsUpdate = true;
      this.shadowFrames = moving ? 2 : this.shadowFrames - 1;
    }
    this.updateCamera(dt);
    this.controls.update(dt);
    this.debugHook?.(dt);
    this.composer.render(dt);
    this.governResolution(dt);

    if (this.blueprint) {
      this.dimsClock -= dt;
      if (this.dimsClock <= 0) {
        this.dimsClock = 0.15;
        this.reportDims();
      }
    }
    if (this.thumbTimer > 0) {
      this.thumbTimer -= dt;
      if (this.thumbTimer <= 0 && !this.transitioning) this.renderThumbs();
      else if (this.thumbTimer <= 0) this.thumbTimer = 0.5;
    }
  };

  private placePieces(ex: number) {
    for (const r of this.pieces) {
      const o = r.built.root;
      o.position.copy(r.base.p).addScaledVector(r.off, ex);
      o.quaternion.copy(r.base.q);
      o.scale.copy(r.base.s);
      o.visible = !r.base.hidden && r.base.s.x > 0.04;
      r.built.apply?.(this.ch);
    }
  }

  private setTransition(on: boolean) {
    this.transitioning = on;
    this.events.transition(on);
  }

  private at(t: number, fn: () => void) {
    this.schedule.push({ at: t, fn, done: false });
  }

  private centreOf(form: FormId): THREE.Vector3 {
    if (form === 'box' || !this.model) return this.box?.heart ?? new THREE.Vector3(0, 0.4, 0);
    const v = this.model.view[form].target;
    return new THREE.Vector3(...v);
  }

  private clothBox(): THREE.Box3 {
    const b = new THREE.Box3();
    for (const r of this.pieces) if (r.built.root.visible) b.expandByObject(r.built.root);
    if (b.isEmpty() && this.box?.root.visible) b.setFromObject(this.box.root);
    return b;
  }

  private reportHeight() {
    if (this.form === 'box') {
      this.events.height(0.82);
      return;
    }
    const b = new THREE.Box3();
    for (const r of this.pieces) {
      const o = r.built.root;
      o.updateMatrixWorld(true);
      b.expandByObject(o);
    }
    if (!b.isEmpty()) this.events.height(b.max.y - Math.max(0, b.min.y));
  }

  private reportDims() {
    const b = this.form === 'box' && this.box ? tmpBox.setFromObject(this.box.root) : this.clothBox();
    if (b.isEmpty()) return;
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    const proj = (x: number, y: number, z: number) => {
      const p = tmpV.set(x, y, z).project(this.camera);
      return { x: ((p.x + 1) / 2) * w, y: ((1 - p.y) / 2) * h };
    };
    const zf = b.max.z;
    const tl = proj(b.min.x, b.max.y, zf);
    const tr = proj(b.max.x, b.max.y, zf);
    const br = proj(b.max.x, Math.max(0, b.min.y), zf);
    const size = b.getSize(new THREE.Vector3());
    this.events.dims({
      height: b.max.y - Math.max(0, b.min.y),
      length: size.x,
      width: size.z,
      top: { x1: tl.x, x2: tr.x, y: Math.min(tl.y, tr.y) - 18 },
      side: { x: Math.max(tr.x, br.x) + 22, y1: tr.y, y2: br.y },
    });
  }

  // ---------- camera ----------

  private applyCameraInstant(form: FormId) {
    if (!this.model) return;
    const f = this.framing(form);
    this.controls.target.copy(f.target);
    const sph = new THREE.Spherical(f.dist, DEFAULT_POLAR, DEFAULT_AZIMUTH);
    this.camera.position.setFromSpherical(sph).add(this.controls.target);
    this.camera.lookAt(this.controls.target);
    this.controls.update();
  }

  /** Camera target and distance for a form, widened for the exploded view. */
  private framing(form: FormId): { target: THREE.Vector3; dist: number } {
    const v = this.model!.view[form];
    const aspect = this.camera.aspect;
    const fit = aspect < 1.3 ? Math.min(2.3, 1.3 / aspect) : 1;
    const k = (this.explodeTarget && form !== 'box' ? 1.32 : 1) * fit;
    return { target: new THREE.Vector3(v.target[0], v.target[1] * (k > 1 ? 1.1 : 1), v.target[2]), dist: v.dist * k };
  }

  private glide(form: FormId, dur: number) {
    if (!this.model) return;
    const f = this.framing(form);
    const sph = new THREE.Spherical().setFromVector3(tmpV.copy(this.camera.position).sub(this.controls.target));
    this.goal(f.target, f.dist, sph.theta, this.blueprint ? Math.PI * 0.49 : sph.phi, dur);
  }

  private goal(target: THREE.Vector3, dist: number, theta: number, phi: number, dur: number) {
    const from = new THREE.Spherical().setFromVector3(tmpV.copy(this.camera.position).sub(this.controls.target));
    let dTheta = theta - from.theta;
    dTheta = Math.atan2(Math.sin(dTheta), Math.cos(dTheta));
    this.camGoal = {
      t: 0,
      dur: this.reduced ? Math.min(dur, 0.3) : dur,
      fromTarget: this.controls.target.clone(),
      toTarget: target,
      fromSph: from,
      toSph: new THREE.Spherical(dist, phi, from.theta + dTheta),
    };
  }

  private updateCamera(dt: number) {
    const g = this.camGoal;
    if (!g) return;
    g.t += dt;
    const k = Math.min(1, g.t / g.dur);
    const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
    this.controls.target.lerpVectors(g.fromTarget, g.toTarget, e);
    const s = new THREE.Spherical(
      THREE.MathUtils.lerp(g.fromSph.radius, g.toSph.radius, e),
      THREE.MathUtils.lerp(g.fromSph.phi, g.toSph.phi, e),
      THREE.MathUtils.lerp(g.fromSph.theta, g.toSph.theta, e),
    );
    this.camera.position.setFromSpherical(s).add(this.controls.target);
    if (k >= 1) this.camGoal = null;
  }

  // ---------- thumbnails ----------

  private renderThumbs() {
    if (!this.model || !this.box) return;
    const W = 440;
    const H = 200;
    const out: Partial<Record<FormId, string>> = {};
    const cam = new THREE.PerspectiveCamera(FOV, W / H, 0.05, 60);
    const saved = this.pieces.map((r) => ({ p: r.built.root.position.clone(), q: r.built.root.quaternion.clone(), s: r.built.root.scale.clone(), v: r.built.root.visible }));
    const savedBox = { presence: this.box.presence, open: this.box.open, explode: this.box.explode };
    const savedBg = this.scene.background;
    const hidden = [this.stage.pedestal, this.stage.glow, this.stage.stars, this.stage.sky.dome, this.stage.grid, this.cosmo.points];
    const vis = hidden.map((o) => o.visible);
    hidden.forEach((o) => (o.visible = false));
    this.scene.background = new THREE.Color('#03050a');
    if (this.blueprint) this.bank.setBlueprint(false);

    const c = document.createElement('canvas');
    c.width = W;
    c.height = H;
    const g2 = c.getContext('2d')!;
    const pr = this.renderer.getPixelRatio();
    for (const form of ['box', 'object', 'worn'] as FormId[]) {
      for (const r of this.pieces) {
        const pose = this.poseFor(r.model, form);
        const o = r.built.root;
        o.position.copy(pose.p);
        o.quaternion.copy(pose.q);
        o.scale.copy(pose.s);
        o.visible = form !== 'box';
        r.built.apply?.(this.model.channels[form]);
      }
      this.box.presence = form === 'box' ? 1 : 0;
      this.box.open = 0;
      this.box.explode = 0;
      this.box.update();
      const v = this.model.view[form];
      const target = new THREE.Vector3(...v.target);
      cam.position.setFromSpherical(new THREE.Spherical(v.dist * (form === 'box' ? 0.95 : 0.78), 1.42, form === 'object' ? 0.15 : 0.5)).add(target);
      cam.lookAt(target);
      this.renderer.setViewport(0, 0, W / pr, H / pr);
      this.renderer.setScissor(0, 0, W / pr, H / pr);
      this.renderer.setScissorTest(true);
      this.renderer.render(this.scene, cam);
      const src = this.renderer.domElement;
      g2.clearRect(0, 0, W, H);
      g2.drawImage(src, 0, src.height - H, W, H, 0, 0, W, H);
      out[form] = c.toDataURL('image/webp', 0.86);
    }
    this.renderer.setScissorTest(false);
    this.renderer.setViewport(0, 0, this.canvas.clientWidth, this.canvas.clientHeight);

    this.pieces.forEach((r, i) => {
      const o = r.built.root;
      o.position.copy(saved[i].p);
      o.quaternion.copy(saved[i].q);
      o.scale.copy(saved[i].s);
      o.visible = saved[i].v;
      r.built.apply?.(this.ch);
    });
    Object.assign(this.box, savedBox);
    this.box.update();
    this.scene.background = savedBg;
    hidden.forEach((o, i) => (o.visible = vis[i]));
    if (this.blueprint) this.bank.setBlueprint(true);
    this.composer.render(0);
    this.events.thumbs(out);
  }

  // ---------- input ----------

  private readonly onDown = (e: PointerEvent) => {
    this.down = { x: e.clientX, y: e.clientY };
  };

  private readonly onUp = (e: PointerEvent) => {
    const d = this.down;
    this.down = null;
    if (!d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > 5 || e.button !== 0) return;
    this.events.select(this.pick(e));
  };

  private readonly onMove = (e: PointerEvent) => {
    if (this.down) return;
    const now = performance.now();
    if (now - this.hoverClock < 90) return;
    this.hoverClock = now;
    this.canvas.style.cursor = this.pick(e) ? 'pointer' : '';
  };

  private readonly onDbl = () => this.resetView();

  private readonly onKey = (e: KeyboardEvent) => {
    const sph = new THREE.Spherical().setFromVector3(tmpV.copy(this.camera.position).sub(this.controls.target));
    const step = 0.12;
    let handled = true;
    switch (e.key) {
      case 'ArrowLeft': sph.theta -= step; break;
      case 'ArrowRight': sph.theta += step; break;
      case 'ArrowUp': sph.phi = Math.max(0.2, sph.phi - step); break;
      case 'ArrowDown': sph.phi = Math.min(this.controls.maxPolarAngle, sph.phi + step); break;
      case '+': case '=': this.zoom(1); return e.preventDefault();
      case '-': case '_': this.zoom(-1); return e.preventDefault();
      case 'Home': this.resetView(); return e.preventDefault();
      default: handled = false;
    }
    if (!handled) return;
    e.preventDefault();
    this.camGoal = null;
    this.camera.position.setFromSpherical(sph).add(this.controls.target);
  };

  private readonly ray = new THREE.Raycaster();
  private pick(e: PointerEvent): string | null {
    const rect = this.canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
    this.ray.setFromCamera(ndc, this.camera);
    const hit = this.ray.intersectObjects(this.pickables, false).find((h) => isShown(h.object));
    return hit ? (hit.object.userData['piece'] as string) : null;
  }
}

/** Same rule as the model's level of detail: no extra passes on phones or modest machines. */
function richDevice(): boolean {
  const q = new URLSearchParams(location.search);
  if (q.get('lod') === 'lite' || q.get('ao') === '0') return false;
  if (q.get('lod') === 'full') return true;
  const nav = navigator as Navigator & { deviceMemory?: number };
  const weak = (nav.hardwareConcurrency ?? 8) <= 4 || (nav.deviceMemory ?? 8) <= 4;
  return !matchMedia('(pointer: coarse)').matches && !weak;
}

function isShown(o: THREE.Object3D | null): boolean {
  while (o) {
    if (!o.visible) return false;
    o = o.parent;
  }
  return true;
}

