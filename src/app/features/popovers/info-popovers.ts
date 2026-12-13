import { Component, inject } from '@angular/core';
import { CLOTHS, isAvailable } from '../../cloths/registry';
import { I18n } from '../../core/i18n/i18n';
import { ViewerState } from '../../core/state/viewer-state';

@Component({
  selector: 'app-info-popovers',
  template: `
    <aside id="camera-help" class="popover" popover>
      <button class="popover-close" type="button" popovertarget="camera-help" popovertargetaction="hide" [attr.aria-label]="i18n.t('close')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" /></svg>
      </button>
      <h2>{{ i18n.t('help') }}</h2>
      <dl>
        <dt>{{ i18n.t('helpMouse') }}</dt><dd>{{ i18n.t('helpMouseText') }}</dd>
        <dt>{{ i18n.t('helpTouch') }}</dt><dd>{{ i18n.t('helpTouchText') }}</dd>
        <dt>{{ i18n.t('helpKeys') }}</dt><dd id="keyboard-help">{{ i18n.t('helpKeysText') }}</dd>
        <dt>{{ i18n.t('helpPieces') }}</dt><dd>{{ i18n.t('helpPiecesText') }}</dd>
      </dl>
    </aside>

    <aside id="about" class="popover" popover>
      <button class="popover-close" type="button" popovertarget="about" popovertargetaction="hide" [attr.aria-label]="i18n.t('close')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" /></svg>
      </button>
      <h2>{{ i18n.t('aboutTitle') }}</h2>
      <p>{{ i18n.t('aboutText1') }}</p>
      <p>{{ i18n.t('aboutText2') }}</p>
      <p class="legal">{{ i18n.t('aboutText3') }}</p>
    </aside>

    <aside id="houses" class="popover houses" popover>
      <button class="popover-close" type="button" popovertarget="houses" popovertargetaction="hide" [attr.aria-label]="i18n.t('close')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" /></svg>
      </button>
      <h2>{{ i18n.t('housesTitle') }}</h2>
      <p>{{ i18n.t('housesText') }}</p>
      <ol class="house-list">
        @for (c of cloths; track c.id) {
          <li [class.ready]="available(c)" [class.here]="state.cloth() === c.id">
            <span class="num">{{ c.roman }}</span>
            <span class="glyph" aria-hidden="true">{{ c.glyph }}&#xFE0E;</span>
            <span class="who"><b>{{ i18n.x(c.name) }}</b><small>{{ i18n.x(c.guardian) }}</small></span>
            <em>{{ available(c) ? i18n.t('available') : i18n.t('soon') }}</em>
          </li>
        }
      </ol>
    </aside>
  `,
})
export class InfoPopovers {
  protected readonly i18n = inject(I18n);
  protected readonly state = inject(ViewerState);
  protected readonly cloths = CLOTHS;
  protected readonly available = isAvailable;
}
