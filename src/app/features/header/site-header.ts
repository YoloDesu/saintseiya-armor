import { Component, inject, signal } from '@angular/core';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n, type Lang } from '../../core/i18n/i18n';
import { UiActions } from '../../shared/ui-actions';

@Component({
  selector: 'app-site-header',
  host: { class: 'site-header' },
  template: `
    <div class="brand">
      <svg class="brand-mark" viewBox="0 0 48 48" aria-hidden="true">
        <path d="M24 1l4.6 17.2L46 23.5 28.6 28.4 24 47l-4.6-18.6L2 23.5l17.4-5.3z" />
        <path class="notch" d="M24 13l2.6 10.5L24 35l-2.6-11.5z" />
      </svg>
      <div class="brand-text"><b>{{ i18n.t('brand') }}</b><span>{{ i18n.t('brandSub') }}</span></div>
    </div>

    <nav [attr.aria-label]="i18n.t('navCloths')">
      <a class="on" href="#selector" style="left:calc(600px + var(--dx))">{{ i18n.t('navCloths') }}</a>
      <button type="button" class="soon" style="left:calc(736px + var(--dx))" [attr.data-tip]="i18n.t('soon')" aria-disabled="true">{{ i18n.t('navSaints') }}</button>
      <button type="button" class="houses-trigger" style="left:calc(858px + var(--dx))" popovertarget="houses" (click)="audio.tick()">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 20h18M5 20V10M9 20V10M15 20V10M19 20V10M2 9l10-6 10 6z" /></svg>
        <span>{{ i18n.t('navHouses') }}</span>
      </button>
      <button type="button" style="left:calc(1052px + var(--dx))" popovertarget="about" (click)="audio.tick()">{{ i18n.t('navAbout') }}</button>
    </nav>

    <button class="help" type="button" popovertarget="camera-help" [attr.aria-label]="i18n.t('help')" [attr.data-tip]="i18n.t('help')" (click)="audio.tick()">
      <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M9.5 8.5a2.6 2.6 0 1 1 4.5 1.8L12 12v2M12 17v.2" /></svg>
    </button>
    <i class="sep"></i>

    <span class="cta-wrap">
      <button class="cta" type="button" aria-haspopup="menu" [attr.aria-expanded]="menu()" (click)="toggleMenu()">
        <svg class="cta-star" viewBox="0 0 48 48" aria-hidden="true"><path d="M24 4l3.8 15.2L43 24l-15.2 4.8L24 44l-3.8-15.2L5 24l15.2-4.8z" /></svg>
        <span>{{ i18n.t('share') }}</span>
        <svg class="caret" viewBox="0 0 14 10" aria-hidden="true"><path d="M2 3l5 4.5L12 3" /></svg>
      </button>
    </span>
    @if (menu()) {
      <div class="share-menu" role="menu">
        <button role="menuitem" type="button" (click)="pick('copy')">{{ i18n.t('shareCopy') }}</button>
        <button role="menuitem" type="button" (click)="pick('x')">{{ i18n.t('shareX') }}</button>
        @if (canShare) {
          <button role="menuitem" type="button" (click)="pick('native')">{{ i18n.t('shareNative') }}</button>
        }
      </div>
    }

    <div class="lang" role="group" [attr.aria-label]="i18n.t('language')">
      @for (l of langs; track l) {
        <button type="button" [class.on]="i18n.lang() === l" [attr.aria-pressed]="i18n.lang() === l" (click)="setLang(l)">{{ l.toUpperCase() }}</button>
      }
    </div>
  `,
})
export class SiteHeader {
  protected readonly i18n = inject(I18n);
  protected readonly audio = inject(CosmoAudio);
  private readonly ui = inject(UiActions);
  protected readonly menu = signal(false);
  protected readonly langs: Lang[] = ['pt', 'en'];
  protected readonly canShare = typeof navigator !== 'undefined' && 'share' in navigator;

  toggleMenu() {
    this.audio.tick();
    this.menu.update((v) => !v);
  }

  pick(kind: 'copy' | 'x' | 'native') {
    this.menu.set(false);
    if (kind === 'copy') void this.ui.copyLink();
    else if (kind === 'x') this.ui.shareOnX();
    else void this.ui.shareNative();
  }

  setLang(l: Lang) {
    this.audio.tick();
    this.i18n.lang.set(l);
  }
}
