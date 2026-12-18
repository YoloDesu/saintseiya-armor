import { Component, computed, inject } from '@angular/core';
import { I18n } from '../../core/i18n/i18n';
import { ClothContext } from '../../core/state/cloth-context';
import { ViewerState } from '../../core/state/viewer-state';
import { UiActions } from '../../shared/ui-actions';

/**
 * The cloth's name as an editorial title in the upper left: house, name, guardian, the two numbers
 * worth reading at a glance and the way into the dossier. The sign rests behind it as a watermark.
 */
@Component({
  selector: 'app-hero-panel',
  host: { class: 'hero' },
  template: `
    <span class="hero-glyph" aria-hidden="true">{{ ctx.meta().glyph }}&#xFE0E;</span>
    <p class="kicker">{{ i18n.x(info().kicker) }}</p>
    <h1>{{ i18n.x(ctx.meta().name) }}</h1>
    <p class="guardian">{{ i18n.t('guardian') }} <b>{{ i18n.x(ctx.meta().guardian) }}</b></p>
    <dl class="meta">
      @for (s of stats(); track $index) {
        <div>
          <dt>{{ i18n.x(s.label) }}</dt>
          <dd>{{ s.live === 'height' ? height() : s.value }}@if (s.unit) {<small>{{ i18n.x(s.unit) }}</small>}</dd>
        </div>
      }
    </dl>
    <button class="dossier-link" type="button" (click)="ui.openDossier('overview')">
      <span>{{ i18n.t('fullDossier') }}</span>
      <svg viewBox="0 0 14 10" aria-hidden="true"><path d="M0 5h12M8 1l4 4-4 4" /></svg>
    </button>
  `,
})
export class HeroPanel {
  protected readonly i18n = inject(I18n);
  protected readonly state = inject(ViewerState);
  protected readonly ctx = inject(ClothContext);
  protected readonly ui = inject(UiActions);
  protected readonly info = computed(() => this.ctx.info());
  /** The house is already in the kicker; the rest reads in one line. */
  protected readonly stats = computed(() => this.info().stats.filter((s) => s.value !== this.ctx.meta().roman));
  protected readonly height = computed(() => {
    const h = this.state.formHeight();
    if (h == null) return '—';
    return h.toFixed(2).replace('.', this.i18n.lang() === 'pt' ? ',' : '.');
  });
}
