import { CLOTHS, isAvailable } from './registry';

describe('cloth registry', () => {
  it('lists the twelve houses in order with unique ids and slugs', () => {
    expect(CLOTHS.length).toBe(12);
    expect(CLOTHS.map((c) => c.house)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
    expect(new Set(CLOTHS.map((c) => c.id)).size).toBe(12);
    expect(new Set(CLOTHS.map((c) => c.slug)).size).toBe(12);
  });

  it('has Virgo and Sagittarius available for now', () => {
    expect(CLOTHS.filter(isAvailable).map((c) => c.id)).toEqual(['virgo', 'sagittarius']);
  });

  it('every available cloth describes the three forms and has bilingual texts', () => {
    for (const c of CLOTHS.filter(isAvailable)) {
      expect(c.info!.forms.map((f) => f.id)).toEqual(['box', 'object', 'worn']);
      for (const p of c.info!.pieces) {
        expect(p.name.pt.length).toBeGreaterThan(0);
        expect(p.name.en.length).toBeGreaterThan(0);
      }
    }
  });
});
