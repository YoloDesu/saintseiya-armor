// UI-side description of a cloth (no three.js here, so it ships in the initial bundle).
import type { Txt } from '../core/i18n/i18n';
import type { ClothId, FormId } from '../core/state/viewer-state';
import type { ClothModel } from '../three/model';

export type DossierTab = 'overview' | 'forms' | 'pieces' | 'bearers' | 'legend';
export const DOSSIER_TABS: DossierTab[] = ['overview', 'forms', 'pieces', 'bearers', 'legend'];

export interface PieceInfo {
  id: string;
  name: Txt;
  desc: Txt;
  group: Txt;
}

export interface FormInfo {
  id: FormId;
  title: Txt;
  sub: Txt;
  status: Txt;
  chips: Txt[];
  context: Txt;
}

export interface ClothInfo {
  kicker: Txt;
  facts: Array<{ label: Txt; value: Txt; note?: Txt }>;
  story: Txt;
  stats: Array<{ label: Txt; value: string; unit?: Txt; live?: 'height' }>;
  mid: { left: Txt; right: Txt };
  forms: FormInfo[];
  exploded: { status: Txt; context: Txt };
  pieces: PieceInfo[];
  /** The Pandora box, picked like a piece in the box form. */
  box: PieceInfo;
  dossier: Record<DossierTab, { title: Txt; body: Txt[]; list?: Txt[] }>;
}

export interface ClothMeta {
  id: ClothId;
  slug: string;
  glyph: string;
  house: number;
  roman: string;
  name: Txt;
  guardian: Txt;
  /** Constellation stars (0..1) and the lines that join them, drawn in the backdrop. */
  constellation?: { stars: Array<[number, number]>; lines: Array<[number, number]> };
  info?: ClothInfo;
  model?: () => Promise<ClothModel>;
}
