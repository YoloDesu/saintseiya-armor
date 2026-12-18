// Keeps the visitor's configuration in the address bar so a shared link restores it.
import type { Lang } from '../i18n/i18n';
import type { BackgroundId, ClothId, FinishId, FormId } from './viewer-state';
import { CLOTHS } from '../../cloths/registry';

export interface UrlConfig {
  cloth: ClothId;
  form: FormId;
  finish: FinishId;
  background: BackgroundId;
  exploded: boolean;
  lang: Lang;
}

export const FORM_SLUG: Record<FormId, string> = { box: 'caixa', object: 'objeto', worn: 'montada' };
export const FINISH_SLUG: Record<FinishId, string> = { classic: 'classico', polished: 'polido', antique: 'envelhecido', anime: 'anime' };
export const BACKGROUND_SLUG: Record<BackgroundId, string> = {
  cosmos: 'cosmos',
  sanctuary: 'santuario',
  asgard: 'asgard',
  poseidon: 'poseidon',
  eclipse: 'eclipse',
};

const invert = <K extends string>(r: Record<K, string>) => Object.fromEntries(Object.entries(r).map(([k, v]) => [v, k])) as Record<string, K>;
const FORM_BY_SLUG = invert(FORM_SLUG);
const FINISH_BY_SLUG = invert(FINISH_SLUG);
const BACKGROUND_BY_SLUG = invert(BACKGROUND_SLUG);

export const DEFAULT_CONFIG: UrlConfig = { cloth: 'sagittarius', form: 'object', finish: 'classic', background: 'cosmos', exploded: false, lang: 'pt' };

export function readConfig(search: string, fallbackLang: Lang = 'pt'): UrlConfig {
  const q = new URLSearchParams(search);
  const cloth = CLOTHS.find((c) => c.slug === q.get('armadura') && c.info)?.id ?? DEFAULT_CONFIG.cloth;
  const form = FORM_BY_SLUG[q.get('forma') ?? ''] ?? DEFAULT_CONFIG.form;
  const finish = FINISH_BY_SLUG[q.get('acabamento') ?? ''] ?? DEFAULT_CONFIG.finish;
  const background = BACKGROUND_BY_SLUG[q.get('cenario') ?? ''] ?? DEFAULT_CONFIG.background;
  const langParam = q.get('lang');
  const lang: Lang = langParam === 'en' || langParam === 'pt' ? langParam : fallbackLang;
  return { cloth, form, finish, background, exploded: q.get('desmontada') === '1', lang };
}

export function writeConfig(c: UrlConfig, base: string): string {
  const url = new URL(base);
  const q = url.searchParams;
  for (const k of ['armadura', 'forma', 'acabamento', 'cenario', 'versao', 'desmontada', 'lang']) q.delete(k);
  q.set('armadura', CLOTHS.find((x) => x.id === c.cloth)!.slug);
  q.set('forma', FORM_SLUG[c.form]);
  q.set('acabamento', FINISH_SLUG[c.finish]);
  if (c.background !== 'cosmos') q.set('cenario', BACKGROUND_SLUG[c.background]);
  if (c.exploded) q.set('desmontada', '1');
  if (c.lang !== 'pt') q.set('lang', c.lang);
  return url.toString();
}
