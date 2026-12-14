import { Component, ElementRef, computed, effect, inject, viewChild } from '@angular/core';
import { DOSSIER_TABS, type DossierTab, type PieceInfo } from '../../cloths/cloth-info';
import { CosmoAudio } from '../../core/audio/cosmo-audio';
import { I18n } from '../../core/i18n/i18n';
import type { UiKey } from '../../core/i18n/ui-strings';
import { ClothContext } from '../../core/state/cloth-context';
import { ViewerState } from '../../core/state/viewer-state';
import { UiActions } from '../../shared/ui-actions';

const TAB_LABEL: Record<DossierTab, UiKey> = {
  overview: 'dossierOverview',
  forms: 'dossierForms',
  pieces: 'dossierPieces',
  bearers: 'dossierBearers',
  legend: 'dossierLegend',
};

@Component({
  selector: 'app-dossier-dialog',
  template: `
    <dialog #dlg class="popover dossier" aria-labelledby="dossier-title" (close)="ui.dossierOpen.set(false)" (click)="backdrop($event)">
      <button class="popover-close" type="button" [attr.aria-label]="i18n.t('close')" (click)="close()">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" /></svg>
      </button>
      <p class="dossier-kicker">{{ i18n.x(ctx.info().kicker) }}</p>
      <h2 id="dossier-title">{{ i18n.x(ctx.meta().name) }}</h2>
      <div class="dossier-tabs" role="tablist">
        @for (tab of tabs; track tab) {
          <button type="button" role="tab" [attr.aria-selected]="ui.dossierTab() === tab" (click)="pick(tab)">{{ i18n.t(label[tab]) }}</button>
        }
      </div>
      <section class="dossier-panel" role="tabpanel" tabindex="0">
        <h3>{{ i18n.x(section().title) }}</h3>
        @if (ui.dossierTab() === 'overview') {
          <dl class="dossier-facts">
            @for (f of ctx.info().facts; track $index) {
              <div>
                <dt>{{ i18n.x(f.label) }}</dt>
                <dd>{{ i18n.x(f.value) }}@if (f.note) {<small>{{ i18n.x(f.note) }}</small>}</dd>
              </div>
            }
          </dl>
          <p class="dossier-story">{{ i18n.x(ctx.info().story) }}</p>
        }
        @for (p of section().body; track $index) {
          <p>{{ i18n.x(p) }}</p>
        }
        @if (section().list; as list) {
          <ul class="facts-list">
            @for (item of list; track $index) {<li>{{ i18n.x(item) }}</li>}
          </ul>
        }
        @if (ui.dossierTab() === 'pieces') {
          <ul class="piece-list">
            @for (p of ctx.pieces(); track p.id) {
              <li>
                <button type="button" [class.sel]="state.selectedPiece() === p.id" (click)="focusPiece(p)">
                  <b>{{ i18n.x(p.name) }}</b><small>{{ i18n.x(p.group) }}</small>
                  <span>{{ i18n.x(p.desc) }}</span>
                </button>
              </li>
            }
          </ul>
        }
        @if (ui.dossierTab() === 'forms') {
          <ul class="forms-list">
            @for (f of ctx.info().forms; track f.id) {
              <li>
                @if (state.formThumbs()[f.id]; as src) {<img [src]="src" alt="" width="220" height="100" />}
                <b>{{ i18n.x(f.title) }}</b><span>{{ i18n.x(f.context) }}</span>
              </li>
            }
          </ul>
        }
      </section>
    </dialog>
  `,
})
export class DossierDialog {
  protected readonly i18n = inject(I18n);
  protected readonly ctx = inject(ClothContext);
  protected readonly ui = inject(UiActions);
  protected readonly state = inject(ViewerState);
  private readonly audio = inject(CosmoAudio);
  private readonly dlg = viewChild.required<ElementRef<HTMLDialogElement>>('dlg');
  protected readonly tabs = DOSSIER_TABS;
  protected readonly label = TAB_LABEL;
  protected readonly section = computed(() => this.ctx.info().dossier[this.ui.dossierTab()]);

  constructor() {
    effect(() => {
      const open = this.ui.dossierOpen();
      const d = this.dlg().nativeElement;
      if (open && !d.open) d.showModal();
      if (!open && d.open) d.close();
    });
  }

  pick(tab: DossierTab) {
    this.audio.tick();
    this.ui.dossierTab.set(tab);
  }

  close() {
    this.ui.dossierOpen.set(false);
  }

  backdrop(e: MouseEvent) {
    if (e.target === this.dlg().nativeElement) this.close();
  }

  focusPiece(p: PieceInfo) {
    this.audio.tick();
    this.state.selectedPiece.set(p.id);
    this.state.pins.set(true);
    this.close();
  }
}
