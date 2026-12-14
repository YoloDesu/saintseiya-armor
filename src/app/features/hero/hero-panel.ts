import { Component, computed, inject } from '@angular/core';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n } from '../../core/i18n/i18n';
import { ClothContext } from '../../core/state/cloth-context';
import { FINISHES, type FinishId, VERSIONS, type VersionId, ViewerState } from '../../core/state/viewer-state';
import { UiActions } from '../../shared/ui-actions';

const FINISH_NAMES: Record<FinishId, { pt: string; en: string }> = {
  classic: { pt: 'Ouro Clássico', en: 'Classic Gold' },
  polished: { pt: 'Ouro Polido', en: 'Polished Gold' },
  antique: { pt: 'Ouro Envelhecido', en: 'Aged Gold' },
  anime: { pt: 'Traço de Anime', en: 'Anime Ink' },
};

const VERSION_NAMES: Record<VersionId, { label: { pt: string; en: string }; tip: { pt: string; en: string } }> = {
  classic: {
    label: { pt: 'CLÁSSICA', en: 'CLASSIC' },
    tip: { pt: 'Myth Cloth clássica: o desenho original do anime', en: 'Classic Myth Cloth: the original anime design' },
  },
  ex: {
    label: { pt: 'EX', en: 'EX' },
    tip: { pt: 'Myth Cloth EX: o desenho revisto da linha EX', en: 'Myth Cloth EX: the revised design of the EX line' },
  },
};

@Component({
  selector: 'app-hero-panel',
  host: { class: 'hero' },
  template: `
    <p class="crumb">{{ i18n.t('brand') }} &nbsp;<i>//</i>&nbsp; <b>{{ i18n.x(ctx.meta().name) }}</b></p>
    <p class="kicker">{{ i18n.x(info().kicker) }}</p>
    <h1><span>{{ i18n.x(ctx.meta().name) }}</span><i class="slash" aria-hidden="true"></i></h1>

    <button class="dossier-btn" type="button" (click)="ui.openDossier('overview')">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 1.5h6l3 3v10h-9zM9.5 1.5v3h3M5.5 8h5M5.5 10.5h5M5.5 13h3" /></svg>
      <span>{{ i18n.t('fullDossier') }}</span>
      <svg class="arrow" viewBox="0 0 14 10" aria-hidden="true"><path d="M0 5h12M8 1l4 4-4 4" /></svg>
    </button>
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

    <section class="version card" [attr.aria-label]="i18n.t('version')" [attr.aria-busy]="state.swapping()">
      <h2>{{ i18n.t('version') }}</h2>
      <div class="seg" role="radiogroup" [attr.aria-label]="i18n.t('version')">
        @for (v of versions; track v) {
          <button type="button" role="radio" [attr.aria-checked]="state.version() === v" [attr.data-tip]="i18n.x(versionNames[v].tip)"
            [disabled]="state.swapping() || state.transitioning()" (click)="setVersion(v)">{{ i18n.x(versionNames[v].label) }}</button>
        }
      </div>
    </section>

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
  protected readonly versions = VERSIONS;
  protected readonly versionNames = VERSION_NAMES;
  protected readonly info = computed(() => this.ctx.info());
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

  setVersion(v: VersionId) {
    if (v === this.state.version()) return;
    this.audio.tick();
    this.state.version.set(v);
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
