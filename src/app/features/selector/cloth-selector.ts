import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import type { ClothMeta } from '../../cloths/cloth-info';
import { CLOTHS, isAvailable } from '../../cloths/registry';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n } from '../../core/i18n/i18n';
import { ViewerState } from '../../core/state/viewer-state';
import { UiActions } from '../../shared/ui-actions';

const STEP = 360 / 12;

/**
 * The twelve houses as the Sanctuary's fire clock: one flame per sign, lit where the cloth has
 * arrived, out where it is still on its way. The dial turns to bring the current house to the
 * top; the core names whichever sign is hovered or focused. Arrow keys walk round the dial.
 */
@Component({
  selector: 'app-cloth-selector',
  host: { class: 'selector', id: 'selector' },
  template: `
    <div class="ring" role="radiogroup" [attr.aria-label]="i18n.t('ringLabel')" (keydown)="key($event)" (mouseleave)="peek.set(null)">
      <svg class="ring-art" viewBox="-110 -110 220 220" aria-hidden="true">
        <circle class="ring-outer" r="104" />
        <circle class="ring-track" r="86" />
        <circle class="ring-inner" r="62" />
        @for (c of cloths; track c.id; let i = $index) {
          <line class="tick" x1="0" y1="-104" x2="0" y2="-98" [attr.transform]="'rotate(' + (i * step + step / 2) + ')'" />
        }
        <path class="crown" d="M-4.5 -62 L0 -67.5 L4.5 -62" />
      </svg>
      <div class="ring-signs" [style.transform]="'rotate(' + turn() + 'deg)'">
        @for (c of cloths; track c.id; let i = $index) {
          <button type="button" role="radio" class="sign" [class.lit]="available(c)" [class.on]="state.cloth() === c.id"
            [style.--a]="i * step + 'deg'" [attr.aria-checked]="state.cloth() === c.id"
            [attr.aria-label]="label(c)" [attr.tabindex]="state.cloth() === c.id ? 0 : -1"
            (click)="choose(c)" (mouseenter)="peek.set(c)" (focus)="peek.set(c)" (blur)="peek.set(null)">
            <span class="flame" aria-hidden="true"></span>
            <span class="g" aria-hidden="true" [style.transform]="'rotate(' + (-i * step - turn()) + 'deg)'">{{ c.glyph }}&#xFE0E;</span>
          </button>
        }
      </div>
      <div class="ring-core" aria-hidden="true">
        <b>{{ shown().roman }}</b>
        <span>{{ i18n.x(shown().name) }}</span>
        <small [class.soon]="!available(shown())">{{ available(shown()) ? i18n.x(shown().guardian) : i18n.t('soon') }}</small>
      </div>
    </div>
    <p class="ring-caption" aria-hidden="true">{{ i18n.t('ringLabel') }}</p>
  `,
})
export class ClothSelector {
  protected readonly i18n = inject(I18n);
  protected readonly state = inject(ViewerState);
  private readonly ui = inject(UiActions);
  private readonly audio = inject(CosmoAudio);
  private readonly host: ElementRef<HTMLElement> = inject(ElementRef);
  protected readonly cloths = CLOTHS;
  protected readonly available = isAvailable;
  protected readonly step = STEP;
  protected readonly peek = signal<ClothMeta | null>(null);
  protected readonly current = computed(() => CLOTHS.find((c) => c.id === this.state.cloth()) ?? CLOTHS[0]);
  protected readonly shown = computed(() => this.peek() ?? this.current());
  /** The dial's rotation: the current house sits at the top. */
  protected readonly turn = computed(() => -CLOTHS.indexOf(this.current()) * STEP);

  protected label(c: ClothMeta): string {
    const house = `${this.i18n.t('house')} ${c.roman}`;
    return `${this.i18n.x(c.name)}, ${house}, ${isAvailable(c) ? this.i18n.x(c.guardian) : this.i18n.t('soon')}`;
  }

  protected key(e: KeyboardEvent) {
    const delta = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!delta) return;
    e.preventDefault();
    const signs = [...this.host.nativeElement.querySelectorAll<HTMLButtonElement>('.sign')];
    const i = signs.indexOf(document.activeElement as HTMLButtonElement);
    signs[(Math.max(0, i) + delta + signs.length) % signs.length].focus();
  }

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
