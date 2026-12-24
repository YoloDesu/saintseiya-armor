// Derived, read-only view of the active cloth for the components.
import { Injectable, computed, inject } from '@angular/core';
import type { FormInfo, PieceInfo } from '../../cloths/cloth-info';
import { clothById } from '../../cloths/registry';
import { ViewerState } from './viewer-state';

@Injectable({ providedIn: 'root' })
export class ClothContext {
  private readonly state = inject(ViewerState);
  readonly meta = computed(() => clothById(this.state.cloth()));
  readonly info = computed(() => this.meta().info!);
  readonly form = computed<FormInfo>(() => this.info().forms.find((f) => f.id === this.state.form())!);
  readonly pieces = computed<PieceInfo[]>(() => this.info().pieces);
  readonly selected = computed<PieceInfo | null>(() => {
    const id = this.state.selectedPiece();
    if (!id) return null;
    const box = this.info().box;
    return id === box.id ? box : this.pieces().find((p) => p.id === id) ?? null;
  });
}
