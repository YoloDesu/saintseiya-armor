import { Component, computed, inject } from '@angular/core';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n } from '../../core/i18n/i18n';
import { ClothContext } from '../../core/state/cloth-context';
import { FINISHES, type FinishId, ViewerState } from '../../core/state/viewer-state';
import { UiActions } from '../../shared/ui-actions';

const FINISH_NAMES: Record<FinishId, { pt: string; en: string }> = {
  classic: { pt: 'Ouro Clássico', en: 'Classic Gold' },
  polished: { pt: 'Ouro Polido', en: 'Polished Gold' },
  antique: { pt: 'Ouro Envelhecido', en: 'Aged Gold' },
  anime: { pt: 'Traço de Anime', en: 'Anime Ink' },
};

@Component({
  selector: 'app-hero-panel',
  host: { class: 'hero' },
  template: `
    <p class="crumb">{{ i18n.t('brand') }} &nbsp;<i>//</i>&nbsp; <b>{{ i18n.x(ctx.meta().name) }}</b></p>
    <p class="kicker">{{ i18n.x(info().kicker) }}</p>
    <h1><span>{{ i18n.x(ctx.meta().name) }}</span><i class="slash" aria-hidden="true"></i></h1>

    <dl class="facts">
      @for (f of info().facts; track $index) {
        <div>
          <dt>{{ i18n.x(f.label) }}</dt>
          <dd>{{ i18n.x(f.value) }}@if (f.note) {<small>{{ i18n.x(f.note) }}</small>}</dd>
        </div>
      }
    </dl>
    <i class="rule" style="top:362px"></i>
    <button class="dossier-btn" type="button" (click)="ui.openDossier('overview')">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 1.5h6l3 3v10h-9zM9.5 1.5v3h3M5.5 8h5M5.5 10.5h5M5.5 13h3" /></svg>
      <span>{{ i18n.t('fullDossier') }}</span>
      <svg class="arrow" viewBox="0 0 14 10" aria-hidden="true"><path d="M0 5h12M8 1l4 4-4 4" /></svg>
    </button>
    <i class="rule" style="top:416px"></i>
    <dl class="stats">
      @for (s of info().stats; track $index) {
        <div>
          <dt>{{ i18n.x(s.label) }}</dt>
          <dd>{{ s.live === 'height' ? height() : s.value }}@if (s.unit) {<small>{{ i18n.x(s.unit) }}</small>}</dd>
        </div>
      }
    </dl>
    <button class="tech-link" type="button" [attr.aria-pressed]="state.blueprint()" (click)="toggleBlueprint()">
      {{ state.blueprint() ? i18n.t('techHide') : i18n.t('techDetails') }}
    </button>
    <p class="story">{{ i18n.x(info().story) }}</p>

    <section class="finish card" [attr.aria-label]="i18n.t('finish')">
      <h2>{{ i18n.t('finish') }}</h2>
      <div class="swatches" role="radiogroup" [attr.aria-label]="i18n.t('finish')">
        @for (f of finishes; track f) {
          <button type="button" role="radio" class="sw" [class]="'sw sw-' + f" [attr.aria-checked]="state.finish() === f"
            [attr.aria-label]="i18n.x(names[f])" [attr.data-tip]="i18n.x(names[f])" (click)="setFinish(f)"></button>
        }
      </div>
      <button class="next" type="button" [attr.aria-label]="i18n.t('nextFinish')" (click)="next()">
        <svg viewBox="0 0 8 14" aria-hidden="true"><path d="M1 1l6 6-6 6" /></svg>
      </button>
      <p class="finish-name">{{ i18n.x(names[state.finish()]) }}</p>
    </section>

    <section class="houses-card">
      <p class="hc-kicker">{{ i18n.t('housesCardKicker') }}</p>
      <p class="hc-text">
        @for (line of lines(); track $index) {<span>{{ line }}</span>}
      </p>
      <svg class="hc-art" viewBox="0 0 240 120" aria-hidden="true">
        @for (k of steps; track k) {
          <rect [attr.x]="k * 19" [attr.y]="108 - k * 8" width="19" [attr.height]="12 + k * 8" />
          <path [attr.d]="'M' + (k * 19 + 3) + ' ' + (100 - k * 8) + 'l6.5-7 6.5 7z'" />
        }
      </svg>
      <button type="button" class="hc-btn" popovertarget="houses" (click)="audio.tick()">
        <span>{{ i18n.t('housesCta') }}</span>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h16m-6-6 6 6-6 6" /></svg>
      </button>
    </section>

    <p class="foot-left">@for (l of footLines(); track $index) {<span>{{ l }}</span>}</p>
  `,
})
export class HeroPanel {
  protected readonly i18n = inject(I18n);
  protected readonly state = inject(ViewerState);
  protected readonly ctx = inject(ClothContext);
  protected readonly ui = inject(UiActions);
  protected readonly audio = inject(CosmoAudio);
  protected readonly finishes = FINISHES;
  protected readonly names = FINISH_NAMES;
  protected readonly steps = Array.from({ length: 12 }, (_, i) => i);
  protected readonly info = computed(() => this.ctx.info());
  protected readonly lines = computed(() => this.i18n.t('housesCardText').split('|'));
  protected readonly footLines = computed(() => this.i18n.t('footLeft').split('|'));
  protected readonly height = computed(() => {
    const h = this.state.formHeight();
    if (h == null) return '—';
    return h.toFixed(2).replace('.', this.i18n.lang() === 'pt' ? ',' : '.');
  });

  setFinish(f: FinishId) {
    this.audio.tick();
    this.state.finish.set(f);
  }

  next() {
    const i = FINISHES.indexOf(this.state.finish());
    this.setFinish(FINISHES[(i + 1) % FINISHES.length]);
  }

  toggleBlueprint() {
    this.audio.tick();
    this.state.blueprint.update((v) => !v);
  }
}
