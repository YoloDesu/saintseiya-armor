import { Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n, type Lang } from '../../core/i18n/i18n';
import { UiActions } from '../../shared/ui-actions';

/** The brand on the left and three quiet utilities on the right: about, share and language. */
@Component({
  selector: 'app-site-header',
  host: {
    class: 'site-header',
    '(document:pointerdown)': 'onDocDown($event)',
    '(document:keydown.escape)': 'menu.set(false)',
  },
  template: `
    <div class="brand">
      <svg class="brand-mark" viewBox="0 0 48 48" aria-hidden="true">
        <path d="M24 1l4.6 17.2L46 23.5 28.6 28.4 24 47l-4.6-18.6L2 23.5l17.4-5.3z" />
        <path class="notch" d="M24 13l2.6 10.5L24 35l-2.6-11.5z" />
      </svg>
      <div class="brand-text"><b>{{ i18n.t('brand') }}</b><span>{{ i18n.t('brandSub') }}</span></div>
    </div>

    <div class="utils">
      <button class="util" type="button" popovertarget="about" [attr.aria-label]="i18n.t('navAbout')" (click)="audio.tick()">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.2" /></svg>
        <span>{{ i18n.t('navAbout') }}</span>
      </button>
      <span class="share-wrap" #shareWrap>
        <button class="util" type="button" aria-haspopup="menu" [attr.aria-expanded]="menu()" [attr.aria-label]="i18n.t('share')" (click)="toggleMenu()">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="18" cy="5.5" r="2.5" /><circle cx="6" cy="12" r="2.5" /><circle cx="18" cy="18.5" r="2.5" /><path d="m8.2 10.8 7.6-4.1M8.2 13.2l7.6 4.1" /></svg>
          <span>{{ i18n.t('share') }}</span>
        </button>
        @if (menu()) {
          <div class="share-menu" role="menu">
            <button role="menuitem" type="button" (click)="pick('copy')">{{ i18n.t('shareCopy') }}</button>
            <button role="menuitem" type="button" (click)="pick('x')">{{ i18n.t('shareX') }}</button>
            @if (canShare) {
              <button role="menuitem" type="button" (click)="pick('native')">{{ i18n.t('shareNative') }}</button>
            }
          </div>
        }
      </span>
      <div class="lang" role="group" [attr.aria-label]="i18n.t('language')">
        @for (l of langs; track l) {
          <button type="button" [class.on]="i18n.lang() === l" [attr.aria-pressed]="i18n.lang() === l" (click)="setLang(l)">{{ l.toUpperCase() }}</button>
        }
      </div>
    </div>
  `,
})
export class SiteHeader {
  protected readonly i18n = inject(I18n);
  protected readonly audio = inject(CosmoAudio);
  private readonly ui = inject(UiActions);
  private readonly shareWrap = viewChild<ElementRef<HTMLElement>>('shareWrap');
  protected readonly menu = signal(false);
  protected readonly langs: Lang[] = ['pt', 'en'];
  protected readonly canShare = typeof navigator !== 'undefined' && 'share' in navigator;

  protected onDocDown(e: PointerEvent) {
    if (this.menu() && !this.shareWrap()?.nativeElement.contains(e.target as Node)) {
      this.menu.set(false);
    }
  }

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
