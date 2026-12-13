import { Component, DestroyRef, ElementRef, afterNextRender, computed, effect, inject, isDevMode, signal, untracked, viewChild } from '@angular/core';
import { BOX_INFO } from '../../cloths/sagittarius/sagittarius.info';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n } from '../../core/i18n/i18n';
import { ClothContext } from '../../core/state/cloth-context';
import { type FormId, ViewerState } from '../../core/state/viewer-state';
import { UiActions } from '../../shared/ui-actions';
import type { ArmorViewer, ScreenPoint } from '../../three/armor-viewer';

const GLYPH: Record<FormId, string> = { box: '▣', object: '♐︎', worn: '♙' };

@Component({
  selector: 'app-armor-stage',
  host: { class: 'armor-stage' },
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

    <button class="cosmo-btn" type="button" [disabled]="!state.ready()" (click)="raiseCosmo()">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1v3M8 12v3M1 8h3M12 8h3M3.2 3.2l2.1 2.1M10.7 10.7l2.1 2.1M3.2 12.8l2.1-2.1M10.7 5.3l2.1-2.1" /><circle cx="8" cy="8" r="1.6" /></svg>
      <span>{{ i18n.t('raiseCosmo') }}</span>
    </button>

    <div class="view-tools" role="group" [attr.aria-label]="i18n.t('cameraControls')">
      <button type="button" [attr.aria-label]="i18n.t('zoomOut')" [attr.data-tip]="i18n.t('zoomOut')" (click)="tool('zoomOut')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10" cy="10" r="6" /><path d="M7 10h6M15 15l6 6" /></svg>
      </button>
      <button type="button" [attr.aria-label]="i18n.t('zoomIn')" [attr.data-tip]="i18n.t('zoomIn')" (click)="tool('zoomIn')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10" cy="10" r="6" /><path d="M7 10h6M10 7v6M15 15l6 6" /></svg>
      </button>
      <button type="button" [attr.aria-label]="i18n.t('resetView')" [attr.data-tip]="i18n.t('resetView')" (click)="tool('reset')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 9a8 8 0 1 0 1 7M19 3v6h-6" /></svg>
      </button>
      <button type="button" [attr.aria-pressed]="state.autoRotate()" [attr.aria-label]="i18n.t('rotate')" [attr.data-tip]="i18n.t('rotate')" (click)="tool('rotate')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7a8 8 0 0 1 14 0M19 3v4h-4M19 17a8 8 0 0 1-14 0M5 21v-4h4M12 8v8" /></svg>
      </button>
      <button type="button" [attr.aria-pressed]="state.sound()" [attr.aria-label]="state.sound() ? i18n.t('soundOn') : i18n.t('soundOff')"
        [attr.data-tip]="state.sound() ? i18n.t('soundOn') : i18n.t('soundOff')" (click)="tool('sound')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4z" />
          @if (state.sound()) { <path d="M16 8a6 6 0 0 1 0 8M19 5a10 10 0 0 1 0 14" /> } @else { <path d="m16 9 5 6m0-6-5 6" /> }
        </svg>
      </button>
      <button type="button" [attr.aria-pressed]="state.pins()" [attr.aria-label]="state.pins() ? i18n.t('partsHide') : i18n.t('parts')"
        [attr.data-tip]="state.pins() ? i18n.t('partsHide') : i18n.t('parts')" (click)="tool('pins')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="6.5" cy="12" r="3.5" /><circle cx="6.5" cy="12" r=".6" /><path d="M13 9h8M13 15h5" /></svg>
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

    <button class="explode-btn" type="button" [class.on]="state.exploded()" [attr.aria-pressed]="state.exploded()" (click)="toggleExplode()">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 6 2 2m0 3V2h3M10 6l4-4m0 3V2h-3M6 10l-4 4m0-3v3h3M10 10l4 4m0-3v3h-3" /></svg>
      <span>{{ state.exploded() ? i18n.t('assemble') : i18n.t('explode') }}</span>
    </button>
    <div class="mode-context" aria-live="polite">
      <strong>{{ status() }}</strong>
      <span class="chips">{{ chips() }}</span>
      <span>{{ context() }}</span>
    </div>

    <div class="forms" role="radiogroup" [attr.aria-label]="i18n.t('formsLabel')" [class.flash]="flash()">
      @for (f of ctx.info().forms; track f.id) {
        <button type="button" role="radio" class="form-card" [attr.aria-checked]="state.form() === f.id" (click)="setForm(f.id)">
          @if (thumbs()[f.id]; as src) {
            <img [src]="src" alt="" width="220" height="100" />
          } @else {
            <span class="form-glyph" aria-hidden="true">{{ glyph[f.id] }}</span>
          }
          <b>{{ i18n.x(f.title) }}</b>
          <small>{{ i18n.x(f.sub) }}</small>
        </button>
      }
    </div>

    <ol class="steps">
      @for (s of steps; track s.n) {
        <li [class.on]="state.step() === s.n"><button type="button" (click)="goStep(s.n)"><b>0{{ s.n }}</b><span>{{ i18n.t(s.key) }}</span></button></li>
      }
    </ol>

    <div class="hint" aria-hidden="true">
      <svg viewBox="0 0 14.5 12"><path d="M1 3.2H9.6C13.4 3.2 14.1 6 13.9 7.5 13.6 10.4 9.2 11.2 6.6 11 4.1 10.8 1.6 10.4.6 9.4M4.3 0V3.2" /><circle cx="7.3" cy="8" r="1.1" /></svg>
      <span>@for (l of hintLines(); track $index) {<span>{{ l }}</span>}</span>
    </div>
    <p class="touch-hint">{{ i18n.t('touchHint') }}</p>
  `,
})
export class ArmorStage {
  protected readonly i18n = inject(I18n);
  protected readonly state = inject(ViewerState);
  protected readonly ctx = inject(ClothContext);
  protected readonly ui = inject(UiActions);
  private readonly audio = inject(CosmoAudio);
  private readonly gl = viewChild.required<ElementRef<HTMLCanvasElement>>('gl');
  private readonly host = inject(ElementRef<HTMLElement>);
  private viewer: ArmorViewer | null = null;
  private readonly viewerReady = signal(false);
  private raf = 0;
  private readonly points = new Map<string, ScreenPoint>();

  protected readonly glyph = GLYPH;
  protected readonly flash = signal(false);
  protected readonly cardPos = signal({ x: 0, y: 0 });
  protected readonly thumbs = this.state.formThumbs;
  protected readonly steps = [
    { n: 1, key: 'stepForm' as const },
    { n: 2, key: 'stepAttributes' as const },
    { n: 3, key: 'stepAnatomy' as const },
    { n: 4, key: 'stepLegend' as const },
  ];
  protected readonly pinList = computed(() => [...this.ctx.pieces(), BOX_INFO]);
  protected readonly hintLines = computed(() => this.i18n.t('dragHint').split('|'));
  protected readonly status = computed(() => this.i18n.x(this.state.exploded() ? this.ctx.info().exploded.status : this.ctx.form().status));
  protected readonly context = computed(() => this.i18n.x(this.state.exploded() ? this.ctx.info().exploded.context : this.ctx.form().context));
  protected readonly chips = computed(() => this.ctx.form().chips.map((c) => this.i18n.x(c)).join(' · '));

  constructor() {
    afterNextRender(() => void this.boot());
    inject(DestroyRef).onDestroy(() => {
      cancelAnimationFrame(this.raf);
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
      });
      this.viewer.resize(this.state.stageScale());
      this.viewer.load(model, {
        form: this.state.form(),
        finish: this.state.finish(),
        exploded: this.state.exploded(),
        // ?intro=0 skips the opening animation (handy for links straight to a form)
        intro: new URLSearchParams(location.search).get('intro') !== '0',
      });
      if (isDevMode()) (window as unknown as { __viewer?: unknown }).__viewer = this.viewer;
      this.state.ready.set(true);
      this.viewerReady.set(true);
      this.loop();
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
        const right = p.x + 28 + 270 < 1070;
        const x = Math.min(Math.max(right ? p.x + 28 : p.x - 298, 430), 1100);
        const y = Math.min(Math.max(p.y - 60, 120), 560);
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

  protected setForm(id: FormId) {
    if (id === this.state.form()) return;
    this.audio.tick();
    this.state.selectedPiece.set(null);
    this.state.form.set(id);
    this.state.step.set(1);
  }

  protected toggleExplode() {
    this.audio.tick();
    this.state.exploded.update((v) => !v);
  }

  protected tool(kind: 'zoomOut' | 'zoomIn' | 'reset' | 'rotate' | 'sound' | 'pins') {
    if (kind !== 'sound') this.audio.tick();
    switch (kind) {
      case 'zoomOut': this.viewer?.zoom(-1); break;
      case 'zoomIn': this.viewer?.zoom(1); break;
      case 'reset': this.viewer?.resetView(); break;
      case 'rotate': this.state.autoRotate.update((v) => !v); break;
      case 'sound':
        this.state.sound.update((v) => !v);
        this.audio.tick();
        break;
      case 'pins': this.state.pins.update((v) => !v); break;
    }
  }

  protected goStep(n: number) {
    this.audio.tick();
    this.state.step.set(n);
    if (n === 1) {
      this.flash.set(true);
      setTimeout(() => this.flash.set(false), 900);
    } else if (n === 2) this.ui.openDossier('overview');
    else if (n === 3) {
      this.state.pins.set(true);
      this.state.exploded.set(true);
    } else this.ui.openDossier('legend');
  }

  protected fmt(n: number) {
    return n.toFixed(2).replace('.', this.i18n.lang() === 'pt' ? ',' : '.');
  }

  protected reload() {
    location.reload();
  }
}
