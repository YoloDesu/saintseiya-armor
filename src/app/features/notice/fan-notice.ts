import { Component, ElementRef, afterNextRender, inject, viewChild } from '@angular/core';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n } from '../../core/i18n/i18n';

const KEY = 'santuario-aviso-fa';

/** First-visit notice: this is a fan project, not an official product. */
@Component({
  selector: 'app-fan-notice',
  template: `
    <dialog #dlg class="notice" aria-labelledby="notice-title">
      <div class="notice-brand">
        <svg viewBox="0 0 48 48" aria-hidden="true"><path d="M24 1l4.6 17.2L46 23.5 28.6 28.4 24 47l-4.6-18.6L2 23.5l17.4-5.3z" /></svg>
        <span><b>{{ i18n.t('brand') }}</b><small>{{ i18n.t('brandSub') }}</small></span>
      </div>
      <p class="notice-kicker">{{ i18n.t('noticeKicker') }}</p>
      <h2 id="notice-title">{{ i18n.t('noticeTitle') }}</h2>
      <i class="notice-rule"></i>
      <p>{{ i18n.t('noticeText') }}</p>
      <p class="legal">{{ i18n.t('noticeLegal') }}</p>
      <button type="button" class="notice-enter" (click)="enter()">
        <span>{{ i18n.t('noticeEnter') }}</span>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h16m-6-6 6 6-6 6" /></svg>
      </button>
      <small class="notice-remember">{{ i18n.t('noticeRemember') }}</small>
    </dialog>
  `,
})
export class FanNotice {
  protected readonly i18n = inject(I18n);
  private readonly audio = inject(CosmoAudio);
  private readonly dlg = viewChild.required<ElementRef<HTMLDialogElement>>('dlg');

  constructor() {
    afterNextRender(() => {
      let seen = false;
      try {
        seen = localStorage.getItem(KEY) === '1';
      } catch {
        /* storage blocked */
      }
      if (!seen) this.dlg().nativeElement.showModal();
    });
  }

  enter() {
    try {
      localStorage.setItem(KEY, '1');
    } catch {
      /* storage blocked */
    }
    this.audio.tick();
    this.dlg().nativeElement.close();
  }
}
