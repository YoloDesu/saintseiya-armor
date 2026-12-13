import { Injectable, signal } from '@angular/core';
import { UI, type UiKey } from './ui-strings';

export type Lang = 'pt' | 'en';
export interface Txt {
  pt: string;
  en: string;
}

@Injectable({ providedIn: 'root' })
export class I18n {
  readonly lang = signal<Lang>('pt');

  /** Interface label (reactive: reads the language signal). */
  t(key: UiKey): string {
    return UI[key][this.lang()];
  }

  /** Content text in the current language. */
  x(txt: Txt | null | undefined): string {
    return txt ? txt[this.lang()] : '';
  }
}
