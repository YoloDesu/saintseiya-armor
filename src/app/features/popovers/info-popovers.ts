import { Component, inject } from '@angular/core';
import { I18n } from '../../core/i18n/i18n';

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

  `,
})
export class InfoPopovers {
  protected readonly i18n = inject(I18n);
}
