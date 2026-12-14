import { Injectable, signal } from '@angular/core';

export type FormId = 'box' | 'object' | 'worn';
export type FinishId = 'classic' | 'polished' | 'antique' | 'anime';
/** Version of the cloth's sculpt: the original anime design or the Myth Cloth EX. */
export type VersionId = 'classic' | 'ex';
export type ClothId =
  | 'aries' | 'taurus' | 'gemini' | 'cancer' | 'leo' | 'virgo'
  | 'libra' | 'scorpio' | 'sagittarius' | 'capricorn' | 'aquarius' | 'pisces';

export const FORMS: FormId[] = ['box', 'object', 'worn'];
export const FINISHES: FinishId[] = ['classic', 'polished', 'antique', 'anime'];
export const VERSIONS: VersionId[] = ['classic', 'ex'];

export interface BlueprintDims {
  height: number;
  length: number;
  width: number;
  top: { x1: number; x2: number; y: number };
  side: { x: number; y1: number; y2: number };
}

/** Single source of truth shared by the UI and the 3D viewer. */
@Injectable({ providedIn: 'root' })
export class ViewerState {
  // chosen by the visitor
  readonly cloth = signal<ClothId>('sagittarius');
  readonly form = signal<FormId>('object');
  readonly exploded = signal(false);
  readonly finish = signal<FinishId>('classic');
  readonly version = signal<VersionId>('ex');
  readonly pins = signal(false);
  readonly autoRotate = signal(false);
  readonly sound = signal(true);
  readonly blueprint = signal(false);
  readonly selectedPiece = signal<string | null>(null);
  /** Increments on every "raise the cosmo" request. */
  readonly cosmoPulse = signal(0);

  // reported back by the viewer
  readonly ready = signal(false);
  readonly failed = signal(false);
  readonly transitioning = signal(false);
  /** True while another version of the cloth is loading. */
  readonly swapping = signal(false);
  readonly formThumbs = signal<Partial<Record<FormId, string>>>({});
  readonly clothThumb = signal<string | null>(null);
  readonly dims = signal<BlueprintDims | null>(null);
  readonly formHeight = signal<number | null>(null);
  readonly stageScale = signal(1);
  /** Stage size in design units: the design size stretched to the window's proportions. */
  readonly stageSize = signal({ w: 1728, h: 995 });
  readonly layout = signal<'landscape' | 'portrait'>('landscape');
}
