import { Component, inject } from '@angular/core';
import type { ClothMeta } from '../../cloths/cloth-info';
import { CLOTHS, isAvailable } from '../../cloths/registry';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n } from '../../core/i18n/i18n';
import { ViewerState } from '../../core/state/viewer-state';
import { UiActions } from '../../shared/ui-actions';

@Component({
  selector: 'app-cloth-selector',
  host: { class: 'selector', id: 'selector' },
  template: `
    <h2>{{ i18n.t('filter') }}</h2>
    <ul>
      @for (c of cloths; track c.id) {
        <li>
          <button type="button" class="ctab" [class.on]="state.cloth() === c.id" [class.locked]="!available(c)"
            [attr.aria-current]="state.cloth() === c.id" [attr.aria-disabled]="!available(c)" (click)="choose(c)">
            <span class="thumb" aria-hidden="true">
              @if (available(c) && state.clothThumb()) {
                <img [src]="state.clothThumb()" alt="" width="110" height="50" />
              } @else {
                <span class="glyph">{{ c.glyph }}&#xFE0E;</span>
              }
            </span>
            <span class="label">
              <b>{{ i18n.x(c.name) }}</b>
              <small>{{ i18n.t('house') }} {{ c.roman }} · {{ i18n.x(c.guardian) }}</small>
            </span>
            @if (!available(c)) {
              <em class="tag">{{ i18n.t('soon') }}</em>
            }
          </button>
        </li>
      }
    </ul>
  `,
})
export class ClothSelector {
  protected readonly i18n = inject(I18n);
  protected readonly state = inject(ViewerState);
  private readonly ui = inject(UiActions);
  private readonly audio = inject(CosmoAudio);
  protected readonly cloths = CLOTHS;
  protected readonly available = isAvailable;

  choose(c: ClothMeta) {
    this.audio.tick();
    if (!isAvailable(c)) {
      const name = this.i18n.x(c.name);
      this.ui.notify(this.i18n.lang() === 'pt' ? `A armadura de ${name} chega em breve ao Santuário.` : `The ${name} cloth arrives at the Sanctuary soon.`);
      return;
    }
    this.state.cloth.set(c.id);
  }
}
