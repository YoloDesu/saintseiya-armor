// Small cross-component actions: toasts, popovers and sharing.
import { Injectable, inject, signal } from '@angular/core';
import type { DossierTab } from '../cloths/cloth-info';
import { CosmoAudio } from '../core/audio/cosmo-audio';
import { I18n } from '../core/i18n/i18n';
import { ViewerState } from '../core/state/viewer-state';
import { writeConfig } from '../core/state/url-state';

@Injectable({ providedIn: 'root' })
export class UiActions {
  private readonly state = inject(ViewerState);
  private readonly i18n = inject(I18n);
  private readonly audio = inject(CosmoAudio);
  readonly toast = signal<string | null>(null);
  readonly dossierTab = signal<DossierTab>('overview');
  readonly dossierOpen = signal(false);
  private toastTimer = 0;

  notify(text: string) {
    this.toast.set(text);
    clearTimeout(this.toastTimer);
    this.toastTimer = window.setTimeout(() => this.toast.set(null), 3200);
  }

  openDossier(tab: DossierTab = 'overview') {
    this.audio.tick();
    this.dossierTab.set(tab);
    this.dossierOpen.set(true);
  }

  shareUrl(): string {
    return writeConfig(
      {
        cloth: this.state.cloth(),
        form: this.state.form(),
        finish: this.state.finish(),
        background: this.state.background(),
        exploded: this.state.exploded(),
        lang: this.i18n.lang(),
      },
      location.href,
    );
  }

  async copyLink() {
    const url = this.shareUrl();
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      const ta = document.createElement('textarea');
      ta.value = url;
      document.body.append(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
    }
    this.notify(this.i18n.t('linkCopied'));
  }

  shareOnX() {
    const text = this.i18n.lang() === 'pt' ? 'Explorei a Armadura de Ouro de Sagitário em 3D.' : 'I explored the Sagittarius Gold Cloth in 3D.';
    const u = new URL('https://x.com/intent/post');
    u.searchParams.set('text', text);
    u.searchParams.set('url', this.shareUrl());
    window.open(u.toString(), '_blank', 'noopener,noreferrer');
  }

  async shareNative() {
    try {
      await navigator.share({ title: document.title, url: this.shareUrl() });
    } catch {
      /* dismissed */
    }
  }
}
