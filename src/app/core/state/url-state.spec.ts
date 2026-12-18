import { DEFAULT_CONFIG, readConfig, writeConfig, type UrlConfig } from './url-state';

describe('url state', () => {
  it('round-trips a configuration through a shared link', () => {
    const cfg: UrlConfig = { cloth: 'sagittarius', form: 'worn', finish: 'anime', background: 'asgard', exploded: true, lang: 'en' };
    const url = writeConfig(cfg, 'https://example.test/armaduras/?utm_source=x&versao=ex');
    expect(url).toContain('forma=montada');
    expect(url).toContain('acabamento=anime');
    expect(url).toContain('cenario=asgard');
    // the sculpt has a single version now: old links with ?versao= are dropped
    expect(url).not.toContain('versao=');
    expect(url).toContain('utm_source=x');
    expect(readConfig(new URL(url).search)).toEqual(cfg);
  });

  it('omits cenario when using the default cosmos background', () => {
    const url = writeConfig(DEFAULT_CONFIG, 'https://example.test/armaduras/?cenario=eclipse');
    expect(url).not.toContain('cenario=');
  });

  it('falls back to the defaults on unknown or unavailable values', () => {
    expect(readConfig('?armadura=leao&forma=voando&acabamento=prata&cenario=elysios&versao=v2')).toEqual(DEFAULT_CONFIG);
  });

  it('keeps the browser language when the link has none', () => {
    expect(readConfig('?forma=caixa', 'en')).toMatchObject({ form: 'box', lang: 'en' });
  });
});
