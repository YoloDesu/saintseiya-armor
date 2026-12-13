import { Component, DOCUMENT, computed, effect, inject } from '@angular/core';
import { I18n } from './core/i18n/i18n';
import { ClothContext } from './core/state/cloth-context';
import { readConfig, writeConfig } from './core/state/url-state';
import { ViewerState } from './core/state/viewer-state';
import { DossierDialog } from './features/dossier/dossier-dialog';
import { SiteHeader } from './features/header/site-header';
import { HeroPanel } from './features/hero/hero-panel';
import { FanNotice } from './features/notice/fan-notice';
import { InfoPopovers } from './features/popovers/info-popovers';
import { ClothSelector } from './features/selector/cloth-selector';
import { ArmorStage } from './features/stage/armor-stage';
import { UiActions } from './shared/ui-actions';

/** Design size of the stage; it is scaled as a whole to fit the window, like a poster. */
const LANDSCAPE = { w: 1728, h: 995 };
const PORTRAIT = { w: 760, h: 1500 };

@Component({
  selector: 'app-root',
  imports: [SiteHeader, HeroPanel, ArmorStage, ClothSelector, DossierDialog, InfoPopovers, FanNotice],
  host: { '(window:resize)': 'fit()' },
  template: `
    <div id="stage" [attr.data-layout]="state.layout()" [attr.data-ready]="state.ready() ? '' : null" [attr.data-blueprint]="state.blueprint() ? '' : null">
      <svg class="deco" [attr.viewBox]="viewBox()" aria-hidden="true">
        @if (state.layout() === 'landscape') {
          <polygon class="tray" points="460,0 1270,0 1212,66 528,66" />
          <polyline points="232,95 300,44 440,44" />
          <line class="strong" x1="388" y1="44" x2="412" y2="44" />
          <polyline points="327,140 404,225 404,500" />
          <polyline points="623,240 695,172 810,172" />
          <line class="strong" x1="786" y1="172" x2="810" y2="172" />
          <polyline class="faint" points="1300,359 1360,299 1360,210 1338,189" />
          <polyline points="1263,950 1300,915 1398,915" />
          <line x1="500" y1="66" x2="1212" y2="66" />
          <line class="faint" x1="172" y1="951" x2="322" y2="951" />
          <line class="faint" x1="1462" y1="951" x2="1540" y2="951" />
        }
        @if (sky(); as s) {
          <g class="sky" [attr.transform]="skyTransform">
            @for (l of s.lines; track $index) {
              <line [attr.x1]="s.stars[l[0]][0] * 100" [attr.y1]="s.stars[l[0]][1] * 100" [attr.x2]="s.stars[l[1]][0] * 100" [attr.y2]="s.stars[l[1]][1] * 100" />
            }
            @for (st of s.stars; track $index) {
              <circle [attr.cx]="st[0] * 100" [attr.cy]="st[1] * 100" r="1.3" />
            }
          </g>
        }
      </svg>
      <app-site-header />
      <app-hero-panel />
      <app-armor-stage />
      <app-cloth-selector />
      <p class="credit"><b>{{ i18n.t('credit') }}</b><span>{{ i18n.t('creditLine') }}</span></p>
    </div>
    <app-dossier-dialog />
    <app-info-popovers />
    <app-fan-notice />
    @if (ui.toast(); as msg) {
      <output class="toast" role="status">{{ msg }}</output>
    }
  `,
})
export class App {
  protected readonly state = inject(ViewerState);
  protected readonly i18n = inject(I18n);
  protected readonly ui = inject(UiActions);
  private readonly ctx = inject(ClothContext);
  private readonly doc = inject(DOCUMENT);
  protected readonly sky = computed(() => this.ctx.meta().constellation ?? null);
  protected readonly viewBox = computed(() => {
    const s = this.state.layout() === 'portrait' ? PORTRAIT : LANDSCAPE;
    return `0 0 ${s.w} ${s.h}`;
  });
  protected get skyTransform() {
    return this.state.layout() === 'landscape' ? 'translate(1090 380) scale(2.7)' : 'translate(430 300) scale(2.6)';
  }

  constructor() {
    const win = this.doc.defaultView!;
    let lang: 'pt' | 'en' = 'pt';
    try {
      const saved = localStorage.getItem('santuario-lang');
      if (saved === 'en' || saved === 'pt') lang = saved;
      else if (!navigator.language.toLowerCase().startsWith('pt')) lang = 'en';
    } catch {
      /* storage blocked */
    }
    const cfg = readConfig(win.location.search, lang);
    this.state.cloth.set(cfg.cloth);
    this.state.form.set(cfg.form);
    this.state.finish.set(cfg.finish);
    this.state.exploded.set(cfg.exploded);
    this.i18n.lang.set(cfg.lang);
    this.fit();

    effect(() => {
      const url = writeConfig(
        { cloth: this.state.cloth(), form: this.state.form(), finish: this.state.finish(), exploded: this.state.exploded(), lang: this.i18n.lang() },
        win.location.href,
      );
      win.history.replaceState(null, '', url);
    });
    effect(() => {
      const lang = this.i18n.lang();
      this.doc.documentElement.lang = lang === 'pt' ? 'pt-BR' : 'en';
      try {
        localStorage.setItem('santuario-lang', lang);
      } catch {
        /* storage blocked */
      }
      const name = this.i18n.x(this.ctx.meta().name);
      const title = name.charAt(0) + name.slice(1).toLowerCase();
      this.doc.title = lang === 'pt' ? `${title} · Santuário das Armaduras de Ouro` : `${title} · Sanctuary of the Gold Cloths`;
    });
  }

  fit() {
    const win = this.doc.defaultView!;
    const w = win.innerWidth;
    const h = win.innerHeight;
    const layout = w < 900 && h > w * 1.05 ? 'portrait' : 'landscape';
    const size = layout === 'portrait' ? PORTRAIT : LANDSCAPE;
    const scale = Math.min(w / size.w, h / size.h);
    const root = this.doc.documentElement.style;
    root.setProperty('--stage-scale', String(scale));
    root.setProperty('--stage-w', `${size.w}px`);
    root.setProperty('--stage-h', `${size.h}px`);
    this.state.layout.set(layout);
    this.state.stageScale.set(scale);
  }
}
