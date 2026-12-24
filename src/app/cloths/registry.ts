import type { ClothId } from '../core/state/viewer-state';
import type { ClothMeta } from './cloth-info';
import { SAGITTARIUS_INFO, SAGITTARIUS_SKY } from './sagittarius/sagittarius.info';
import { VIRGO_INFO, VIRGO_SKY } from './virgo/virgo.info';

const t = (pt: string, en: string) => ({ pt, en });

/** The twelve Gold Cloths, in the order of the Sanctuary's houses. */
export const CLOTHS: ClothMeta[] = [
  { id: 'aries', slug: 'aries', glyph: '♈', house: 1, roman: 'I', name: t('ÁRIES', 'ARIES'), guardian: t('Mu', 'Mu') },
  { id: 'taurus', slug: 'touro', glyph: '♉', house: 2, roman: 'II', name: t('TOURO', 'TAURUS'), guardian: t('Aldebaran', 'Aldebaran') },
  { id: 'gemini', slug: 'gemeos', glyph: '♊', house: 3, roman: 'III', name: t('GÊMEOS', 'GEMINI'), guardian: t('Saga', 'Saga') },
  { id: 'cancer', slug: 'cancer', glyph: '♋', house: 4, roman: 'IV', name: t('CÂNCER', 'CANCER'), guardian: t('Máscara da Morte', 'Deathmask') },
  { id: 'leo', slug: 'leao', glyph: '♌', house: 5, roman: 'V', name: t('LEÃO', 'LEO'), guardian: t('Aiolia', 'Aiolia') },
  {
    id: 'virgo', slug: 'virgem', glyph: '♍', house: 6, roman: 'VI', name: t('VIRGEM', 'VIRGO'), guardian: t('Shaka', 'Shaka'),
    constellation: VIRGO_SKY,
    info: VIRGO_INFO,
    model: () => import('./virgo/model/virgo.model').then((m) => m.loadVirgo()),
  },
  { id: 'libra', slug: 'libra', glyph: '♎', house: 7, roman: 'VII', name: t('LIBRA', 'LIBRA'), guardian: t('Dohko', 'Dohko') },
  { id: 'scorpio', slug: 'escorpiao', glyph: '♏', house: 8, roman: 'VIII', name: t('ESCORPIÃO', 'SCORPIO'), guardian: t('Milo', 'Milo') },
  {
    id: 'sagittarius', slug: 'sagitario', glyph: '♐', house: 9, roman: 'IX', name: t('SAGITÁRIO', 'SAGITTARIUS'), guardian: t('Aiolos', 'Aiolos'),
    constellation: SAGITTARIUS_SKY,
    info: SAGITTARIUS_INFO,
    model: () => import('./sagittarius/model/sagittarius.model').then((m) => m.loadSagittarius()),
  },
  { id: 'capricorn', slug: 'capricornio', glyph: '♑', house: 10, roman: 'X', name: t('CAPRICÓRNIO', 'CAPRICORN'), guardian: t('Shura', 'Shura') },
  { id: 'aquarius', slug: 'aquario', glyph: '♒', house: 11, roman: 'XI', name: t('AQUÁRIO', 'AQUARIUS'), guardian: t('Camus', 'Camus') },
  { id: 'pisces', slug: 'peixes', glyph: '♓', house: 12, roman: 'XII', name: t('PEIXES', 'PISCES'), guardian: t('Afrodite', 'Aphrodite') },
];

export const clothById = (id: ClothId) => CLOTHS.find((c) => c.id === id)!;
export const isAvailable = (c: ClothMeta) => !!(c.info && c.model);
