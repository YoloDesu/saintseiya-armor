import { Component, DOCUMENT, effect, inject } from '@angular/core';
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

/**
 * Design size of the stage. It is scaled to fit the window, then stretched in design units to
 * fill it: the left column stays on the left edge, the right column on the right edge, the centre
 * on the centre and the bottom strip on the bottom (CSS variables --dx, --rx and --by).
 */
const LANDSCAPE = { w: 1728, h: 995 };
const PORTRAIT = { w: 760, h: 1500 };

@Component({
  selector: 'app-root',
  imports: [SiteHeader, HeroPanel, ArmorStage, ClothSelector, DossierDialog, InfoPopovers, FanNotice],
  host: { '(window:resize)': 'fit()' },
  template: `
    <div id="stage" [attr.data-layout]="state.layout()" [attr.data-ready]="state.ready() ? '' : null" [attr.data-blueprint]="state.blueprint() ? '' : null">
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
    this.state.background.set(cfg.background);
    this.state.exploded.set(cfg.exploded);
    this.i18n.lang.set(cfg.lang);
    this.fit();

    effect(() => {
      const url = writeConfig(
        {
          cloth: this.state.cloth(), form: this.state.form(), finish: this.state.finish(),
          background: this.state.background(), exploded: this.state.exploded(), lang: this.i18n.lang(),
        },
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
    // fill the window: the stage grows in design units along the axis with room to spare
    const sw = w / scale;
    const sh = h / scale;
    const root = this.doc.documentElement.style;
    root.setProperty('--stage-scale', String(scale));
    root.setProperty('--stage-w', `${sw}px`);
    root.setProperty('--stage-h', `${sh}px`);
    root.setProperty('--dx', `${(sw - size.w) / 2}px`);
    root.setProperty('--rx', `${sw - size.w}px`);
    root.setProperty('--by', `${sh - size.h}px`);
    this.state.layout.set(layout);
    this.state.stageSize.set({ w: sw, h: sh });
    this.state.stageScale.set(scale);
  }
}
