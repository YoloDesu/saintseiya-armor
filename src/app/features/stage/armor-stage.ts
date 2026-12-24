import { Component, DestroyRef, ElementRef, afterNextRender, computed, effect, inject, isDevMode, signal, untracked, viewChild } from '@angular/core';
import { BOX_INFO } from '../../cloths/sagittarius/sagittarius.info';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n } from '../../core/i18n/i18n';
import { ClothContext } from '../../core/state/cloth-context';
import { BACKGROUNDS, type BackgroundId, FINISHES, type FinishId, type FormId, ViewerState } from '../../core/state/viewer-state';
import { UiActions } from '../../shared/ui-actions';
import type { ArmorViewer, ScreenPoint } from '../../three/armor-viewer';

const FINISH_NAMES: Record<FinishId, { pt: string; en: string }> = {
  classic: { pt: 'Ouro Clássico', en: 'Classic Gold' },
  polished: { pt: 'Ouro Polido', en: 'Polished Gold' },
  antique: { pt: 'Ouro Envelhecido', en: 'Aged Gold' },
  anime: { pt: 'Traço de Anime', en: 'Anime Ink' },
};
const BG_META: Record<BackgroundId, { name: { pt: string; en: string }; sub: { pt: string; en: string } }> = {
  cosmos:    { name: { pt: 'Cosmos', en: 'Cosmos' },                 sub: { pt: 'Via Láctea e galáxias', en: 'Milky Way & galaxies' } },
  sanctuary: { name: { pt: 'Santuário', en: 'Sanctuary' },           sub: { pt: 'Crepúsculo nas 12 Casas', en: 'Twilight over the 12 Houses' } },
  asgard:    { name: { pt: 'Asgard', en: 'Asgard' },                 sub: { pt: 'Aurora Boreal e Estrela Polar', en: 'Aurora Borealis & Polaris' } },
  poseidon:  { name: { pt: 'Templo Submarino', en: 'Sea Temple' },   sub: { pt: 'Reino de Poseidon', en: 'Realm of Poseidon' } },
  eclipse:   { name: { pt: 'Grande Eclipse', en: 'Great Eclipse' },  sub: { pt: 'Saga de Hades', en: 'Hades Arc' } },
};
/** How long the camera hint stays up when nobody touches the cloth. */
const COACH_MS = 9000;

@Component({
  selector: 'app-armor-stage',
  host: {
    class: 'armor-stage',
    '(document:pointerdown)': 'onDocDown($event)',
    '(document:keydown.escape)': 'bgMenu.set(false)',
  },
  template: `
    <canvas #gl id="gl" tabindex="0" [attr.aria-label]="i18n.t('viewer')" aria-describedby="keyboard-help"></canvas>

    @if (!state.ready()) {
      <div class="loading" role="status">
        @if (state.failed()) {
          <p>{{ i18n.t('loadError') }}</p>
          <button type="button" (click)="reload()">{{ i18n.t('retry') }}</button>
        } @else {
          <i class="load-mark" aria-hidden="true"></i><span>{{ i18n.t('loading') }}</span>
        }
      </div>
    }

    <!-- the view: one slim rail on the right edge; zoom stays on the wheel, the pinch and the keys -->
    <div class="rail" role="toolbar" aria-orientation="vertical" [attr.aria-label]="i18n.t('viewerTools')">
      <button class="cosmo-btn" type="button" [disabled]="!state.ready()" [attr.aria-label]="i18n.t('raiseCosmo')"
        [attr.data-tip]="i18n.t('raiseCosmo')" (click)="raiseCosmo()">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1v3M8 12v3M1 8h3M12 8h3M3.2 3.2l2.1 2.1M10.7 10.7l2.1 2.1M3.2 12.8l2.1-2.1M10.7 5.3l2.1-2.1" /><circle cx="8" cy="8" r="1.6" /></svg>
      </button>
      @if (shotForms().length) {
        <button class="shoot-btn" type="button" [disabled]="!canShoot()" [attr.aria-label]="i18n.t('shoot')"
          [attr.data-tip]="i18n.t('shoot')" (click)="shoot()">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3c6 4 6 14 0 18M9 3 5 12l4 9M3 12h18M18 9l3 3-3 3M5 12 3 10M5 12l-2 2" /></svg>
        </button>
      }
      <i class="rail-sep" aria-hidden="true"></i>
      <button type="button" [attr.aria-pressed]="state.autoRotate()" [attr.aria-label]="i18n.t('rotate')" [attr.data-tip]="i18n.t('rotate')" (click)="tool('rotate')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7a8 8 0 0 1 14 0M19 3v4h-4M19 17a8 8 0 0 1-14 0M5 21v-4h4M12 8v8" /></svg>
      </button>
      <button type="button" [attr.aria-label]="i18n.t('resetView')" [attr.data-tip]="i18n.t('resetView')" (click)="tool('reset')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 9a8 8 0 1 0 1 7M19 3v6h-6" /></svg>
      </button>
      <button type="button" [attr.aria-pressed]="state.pins()" [attr.aria-label]="state.pins() ? i18n.t('partsHide') : i18n.t('parts')"
        [attr.data-tip]="state.pins() ? i18n.t('partsHide') : i18n.t('parts')" (click)="tool('pins')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="6.5" cy="12" r="3.5" /><circle cx="6.5" cy="12" r=".6" /><path d="M13 9h8M13 15h5" /></svg>
      </button>
      <button type="button" [attr.aria-pressed]="state.blueprint()" [attr.aria-label]="state.blueprint() ? i18n.t('techHide') : i18n.t('techDetails')"
        [attr.data-tip]="state.blueprint() ? i18n.t('techHide') : i18n.t('techDetails')" (click)="tool('blueprint')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 16.5 16.5 3 21 7.5 7.5 21zM7 12.5l2 2M10 9.5l1.5 1.5M13 6.5l2 2" /></svg>
      </button>
      <span class="bg-wrap" #bgWrap>
        <button type="button" class="bg-btn" aria-haspopup="true" [attr.aria-expanded]="bgMenu()"
          [attr.aria-label]="i18n.t('background')" [attr.data-tip]="bgMenu() ? null : i18n.t('background')" (click)="toggleBgMenu()">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <rect x="3" y="4.5" width="18" height="15" rx="2.5" />
            <circle cx="9" cy="10" r="1.4" />
            <path d="m4 17 5.2-4.6 3.6 3.2 2.8-2.6L20 17" />
          </svg>
        </button>
        @if (bgMenu()) {
          <div class="bg-menu" role="radiogroup" [attr.aria-label]="i18n.t('background')">
            <p class="bg-menu-head">{{ i18n.t('background') }}</p>
            @for (bg of backgrounds; track bg) {
              <button type="button" role="radio" class="bg-opt" [attr.aria-checked]="state.background() === bg" (click)="setBackground(bg)">
                <i [class]="'bg-sw bg-sw-' + bg" aria-hidden="true"></i>
                <span class="bg-copy">
                  <b>{{ i18n.x(bgMeta[bg].name) }}</b>
                  <small>{{ i18n.x(bgMeta[bg].sub) }}</small>
                </span>
              </button>
            }
          </div>
        }
      </span>
      <button type="button" class="sound-btn" [class.muted]="!state.sound()" [attr.aria-pressed]="state.sound()" [attr.aria-label]="state.sound() ? i18n.t('soundOn') : i18n.t('soundOff')"
        [attr.data-tip]="state.sound() ? i18n.t('soundOn') : i18n.t('soundOff')" (click)="tool('sound')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4z" />
          @if (state.sound()) { <path d="M16 8a6 6 0 0 1 0 8M19 5a10 10 0 0 1 0 14" /> } @else { <path d="m16 9 5 6m0-6-5 6" /> }
        </svg>
      </button>
      <i class="rail-sep" aria-hidden="true"></i>
      <button type="button" popovertarget="camera-help" [attr.aria-label]="i18n.t('help')" [attr.data-tip]="i18n.t('help')" (click)="audio.tick()">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M9.5 8.5a2.6 2.6 0 1 1 4.5 1.8L12 12v2M12 17v.2" /></svg>
      </button>
    </div>

    <div class="pins" [class.on]="state.pins()" role="group" [attr.aria-label]="i18n.t('pieceList')">
      @for (p of pinList(); track p.id) {
        <button #pin type="button" class="pin" [attr.data-id]="p.id" [class.sel]="state.selectedPiece() === p.id"
          [attr.aria-label]="i18n.x(p.name)" [attr.data-tip]="i18n.x(p.name)" (click)="select(p.id)"><i></i></button>
      }
    </div>

    @if (ctx.selected(); as sel) {
      <aside class="hotspot-card" #card [style.left.px]="cardPos().x" [style.top.px]="cardPos().y">
        <button class="hs-close" type="button" [attr.aria-label]="i18n.t('close')" (click)="select(null)">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" /></svg>
        </button>
        <p class="hs-sub">{{ i18n.x(sel.group) }}</p>
        <h3>{{ i18n.x(sel.name) }}</h3>
        <p class="hs-text">{{ i18n.x(sel.desc) }}</p>
        <button class="hs-more" type="button" (click)="ui.openDossier('pieces')">
          <span>{{ i18n.t('seeInDossier') }}</span>
          <svg viewBox="0 0 14 10" aria-hidden="true"><path d="M0 5h12M8 1l4 4-4 4" /></svg>
        </button>
      </aside>
    }

    @if (state.blueprint() && state.dims(); as d) {
      <div class="dims" aria-hidden="true">
        <div class="dim-top" [style.left.px]="d.top.x1" [style.top.px]="d.top.y" [style.width.px]="d.top.x2 - d.top.x1">
          <i></i><span>{{ i18n.t('length') }} {{ fmt(d.length) }} m</span><i></i>
        </div>
        <div class="dim-side" [style.left.px]="d.side.x" [style.top.px]="d.side.y1" [style.height.px]="d.side.y2 - d.side.y1">
          <span>{{ i18n.t('height') }} {{ fmt(d.height) }} m</span>
        </div>
        <p class="dim-width" [style.left.px]="d.side.x + 18" [style.top.px]="d.side.y2 - 18">{{ i18n.t('width') }} {{ fmt(d.width) }} m</p>
      </div>
    }

    <!-- one line about the current form, and one dock for everything the visitor changes on the cloth -->
    <p class="status" aria-live="polite">{{ status() }}</p>
    <div class="dock">
      <div class="forms" role="radiogroup" [attr.aria-label]="i18n.t('formsLabel')">
        @for (f of ctx.info().forms; track f.id) {
          <button type="button" role="radio" class="form-card" [attr.aria-checked]="state.form() === f.id" [attr.data-tip]="i18n.x(f.sub)"
            (click)="setForm(f.id)">{{ i18n.x(f.title) }}</button>
        }
      </div>
      <i class="dock-sep" aria-hidden="true"></i>
      <button class="explode-btn" type="button" [class.on]="state.exploded()" [attr.aria-pressed]="state.exploded()" (click)="toggleExplode()">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 6 2 2m0 3V2h3M10 6l4-4m0 3V2h-3M6 10l-4 4m0-3v3h3M10 10l4 4m0-3v3h-3" /></svg>
        <span>{{ state.exploded() ? i18n.t('assemble') : i18n.t('explode') }}</span>
      </button>
      <i class="dock-sep" aria-hidden="true"></i>
      <div class="swatches" role="radiogroup" [attr.aria-label]="i18n.t('finish')">
        @for (f of finishes; track f) {
          <button type="button" role="radio" [class]="'sw sw-' + f" [attr.aria-checked]="state.finish() === f"
            [attr.aria-label]="i18n.x(finishNames[f])" [attr.data-tip]="i18n.x(finishNames[f])" (click)="setFinish(f)"></button>
        }
      </div>
    </div>

    <!-- how to move the camera, only until the visitor has done it once -->
    <p class="coach" [class.gone]="!coach()" aria-hidden="true">{{ coachText }}</p>
  `,
})
export class ArmorStage {
  protected readonly i18n = inject(I18n);
  protected readonly state = inject(ViewerState);
  protected readonly ctx = inject(ClothContext);
  protected readonly ui = inject(UiActions);
  protected readonly audio = inject(CosmoAudio);
  private readonly gl = viewChild.required<ElementRef<HTMLCanvasElement>>('gl');
  private readonly bgWrap = viewChild<ElementRef<HTMLElement>>('bgWrap');
  private readonly host: ElementRef<HTMLElement> = inject(ElementRef);
  private viewer: ArmorViewer | null = null;
  private readonly viewerReady = signal(false);
  /** The forms whose arrow the visitor can shoot, and whether it can be shot right now. */
  protected readonly shotForms = signal<FormId[]>([]);
  protected readonly canShoot = computed(() =>
    this.state.ready() && this.shotForms().includes(this.state.form()) && !this.state.transitioning() && !this.state.exploded());
  private raf = 0;
  private coachTimer = 0;
  private readonly points = new Map<string, ScreenPoint>();

  protected readonly finishes = FINISHES;
  protected readonly finishNames = FINISH_NAMES;
  protected readonly backgrounds = BACKGROUNDS;
  protected readonly bgMeta = BG_META;
  protected readonly bgMenu = signal(false);
  protected readonly cardPos = signal({ x: 0, y: 0 });
  protected readonly pinList = computed(() => [...this.ctx.pieces(), BOX_INFO]);
  protected readonly status = computed(() => this.i18n.x(this.state.exploded() ? this.ctx.info().exploded.status : this.ctx.form().status));
  protected readonly coach = signal(true);
  private readonly touch = typeof matchMedia !== 'undefined' && matchMedia('(pointer: coarse)').matches;
  protected get coachText() {
    return this.i18n.t(this.touch ? 'coachTouch' : 'coach');
  }

  constructor() {
    afterNextRender(() => void this.boot());
    inject(DestroyRef).onDestroy(() => {
      cancelAnimationFrame(this.raf);
      clearTimeout(this.coachTimer);
      this.viewer?.dispose();
    });

    const bridge = (fn: (v: ArmorViewer) => void) =>
      effect(() => {
        if (!this.viewerReady()) return;
        fn(this.viewer!);
      });
    bridge((v) => v.setForm(this.state.form()));
    bridge((v) => v.setExploded(this.state.exploded()));
    bridge((v) => v.setFinish(this.state.finish()));
    bridge((v) => v.setBackground(this.state.background()));
    bridge((v) => v.setBlueprint(this.state.blueprint()));
    bridge((v) => v.setAutoRotate(this.state.autoRotate()));
    bridge((v) => v.setSelected(this.state.selectedPiece()));
    bridge((v) => {
      const scale = this.state.stageScale();
      this.state.layout();
      requestAnimationFrame(() => v.resize(scale));
    });
    effect(() => {
      const n = this.state.cosmoPulse();
      if (n && this.viewerReady()) untracked(() => this.viewer!.raiseCosmo());
    });
  }

  private async boot() {
    try {
      const meta = this.ctx.meta();
      const [{ ArmorViewer: Viewer }, model] = await Promise.all([import('../../three/armor-viewer'), meta.model!()]);
      const canvas = this.gl().nativeElement;
      this.viewer = new Viewer(canvas, {
        transition: (on) => this.state.transitioning.set(on),
        land: () => this.audio.clink(),
        select: (id) => this.select(id),
        dims: (d) => this.state.dims.set(d),
        thumbs: (t) => {
          this.state.formThumbs.set(t);
          if (t.object) this.state.clothThumb.set(t.object);
        },
        height: (h) => this.state.formHeight.set(h),
        release: () => this.audio.twang(),
      });
      this.viewer.resize(this.state.stageScale());
      this.viewer.load(model, {
        form: this.state.form(),
        finish: this.state.finish(),
        background: this.state.background(),
        exploded: this.state.exploded(),
        // ?intro=0 skips the opening animation (handy for links straight to a form)
        intro: new URLSearchParams(location.search).get('intro') !== '0',
      });
      this.shotForms.set(this.viewer.shotForms());
      if (isDevMode()) (window as unknown as { __viewer?: unknown }).__viewer = this.viewer;
      // ?debug=1: temporary diagnostics panel for the renderer audit (loaded only on demand)
      if (new URLSearchParams(location.search).get('debug') === '1') {
        const handle = this.viewer.debugHandle();
        void import('../../three/debug-panel').then((m) => m.mountDebugPanel(handle));
      }
      this.state.ready.set(true);
      this.viewerReady.set(true);
      this.loop();
      const dismiss = () => this.coach.set(false);
      canvas.addEventListener('pointerdown', dismiss, { once: true });
      canvas.addEventListener('wheel', dismiss, { once: true, passive: true });
      canvas.addEventListener('keydown', dismiss, { once: true });
      this.coachTimer = window.setTimeout(dismiss, COACH_MS);
    } catch (e) {
      console.error(e);
      this.state.failed.set(true);
    }
  }

  /** Follows the pins and the open card with the 3D pieces every frame. */
  private loop = () => {
    this.raf = requestAnimationFrame(this.loop);
    const v = this.viewer;
    if (!v) return;
    const showPins = this.state.pins();
    const sel = this.state.selectedPiece();
    if (!showPins && !sel) return;
    v.project(this.points);
    const pins = (this.host.nativeElement as HTMLElement).querySelectorAll<HTMLElement>('.pin');
    for (const el of pins) {
      const p = this.points.get(el.dataset['id']!);
      if (!p) continue;
      el.style.transform = `translate(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px)`;
      el.classList.toggle('hidden', !p.visible);
    }
    if (sel) {
      const p = this.points.get(sel);
      if (p) {
        // keep the card clear of the title, the rail, the zodiac ring and the dock
        const { w, h } = this.state.stageSize();
        const portrait = this.state.layout() === 'portrait';
        const cardW = portrait ? 300 : 270;
        const y = Math.min(Math.max(p.y - 60, portrait ? 420 : 120), h - (portrait ? 480 : 380));
        const rightMargin = portrait ? 24 : y > h - 500 ? 274 : 112;
        const maxX = w - rightMargin - cardW;
        const right = p.x + 28 <= maxX;
        const x = Math.min(Math.max(right ? p.x + 28 : p.x - cardW - 28, portrait ? 24 : 330), maxX);
        const cur = this.cardPos();
        if (Math.abs(cur.x - x) > 0.5 || Math.abs(cur.y - y) > 0.5) this.cardPos.set({ x, y });
      }
    }
  };

  protected select(id: string | null) {
    if (id) this.audio.tick();
    this.state.selectedPiece.set(id);
  }

  protected raiseCosmo() {
    this.audio.cosmo();
    this.state.cosmoPulse.update((n) => n + 1);
  }

  protected shoot() {
    this.viewer?.shoot();
  }

  protected setForm(id: FormId) {
    if (id === this.state.form()) return;
    this.audio.tick();
    this.state.selectedPiece.set(null);
    this.state.form.set(id);
  }

  protected toggleExplode() {
    this.audio.tick();
    this.state.exploded.update((v) => !v);
  }

  protected setFinish(f: FinishId) {
    if (f === this.state.finish()) return;
    this.audio.tick();
    this.state.finish.set(f);
  }

  protected toggleBgMenu() {
    this.audio.tick();
    this.bgMenu.update((v) => !v);
  }

  protected setBackground(id: BackgroundId) {
    if (this.state.blueprint()) this.state.blueprint.set(false);
    if (id === this.state.background()) return;
    this.audio.tick();
    this.state.background.set(id);
  }

  protected onDocDown(e: PointerEvent) {
    if (this.bgMenu() && !this.bgWrap()?.nativeElement.contains(e.target as Node)) {
      this.bgMenu.set(false);
    }
  }

  protected tool(kind: 'reset' | 'rotate' | 'sound' | 'pins' | 'blueprint') {
    if (kind !== 'sound') this.audio.tick();
    switch (kind) {
      case 'blueprint': this.state.blueprint.update((v) => !v); break;
      case 'reset': this.viewer?.resetView(); break;
      case 'rotate': this.state.autoRotate.update((v) => !v); break;
      case 'sound':
        this.state.sound.update((v) => !v);
        this.audio.tick();
        break;
      case 'pins': this.state.pins.update((v) => !v); break;
    }
  }

  protected fmt(n: number) {
    return n.toFixed(2).replace('.', this.i18n.lang() === 'pt' ? ',' : '.');
  }

  protected reload() {
    location.reload();
  }
}
