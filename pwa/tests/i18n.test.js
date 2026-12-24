import { afterEach, describe, expect, it, vi } from 'vitest';
import en from '../src/i18n/en.js';
import sk from '../src/i18n/sk.js';
import cs from '../src/i18n/cs.js';
import de from '../src/i18n/de.js';
import es from '../src/i18n/es.js';
import nl from '../src/i18n/nl.js';
import { detectLang, getLang, LANGS, setLang, t } from '../src/lib/i18n.js';

const params = (v) => [...new Set((typeof v === 'object' ? Object.values(v).join(' ') : v).match(/\{\w+\}/g) ?? [])].sort();

const ALL = { sk, cs, de, es, nl };
// the plural forms a count can select in each language
const FORMS = { sk: ['few', 'one', 'other'], cs: ['few', 'one', 'other'], de: ['one', 'other'], es: ['one', 'other'], nl: ['one', 'other'] };

afterEach(async () => { vi.unstubAllGlobals(); await setLang('en'); });

describe('the languages', () => {
  it('the menu offers English and every translation', () => {
    expect(LANGS.map(([c]) => c)).toEqual(['en', ...Object.keys(ALL)]);
  });
  for (const [l, d] of Object.entries(ALL)) {
    it(`${l}: the same keys and placeholders as English, and the plural forms it needs`, () => {
      expect(Object.keys(d).sort()).toEqual(Object.keys(en).sort());
      for (const k of Object.keys(en)) {
        expect(params(d[k]), k).toEqual(params(en[k]));
        if (typeof d[k] === 'object') expect(Object.keys(d[k]).sort(), k).toEqual(FORMS[l]);
      }
    });
  }
  it('no em dashes', () => {
    for (const d of [en, ...Object.values(ALL)]) for (const v of Object.values(d)) expect(JSON.stringify(v)).not.toMatch(/[—]/);
  });
  it('counts take the right form', async () => {
    await setLang('sk');
    expect(t('home.tags', { n: 1 })).toBe('1 lokátor');
    expect(t('home.tags', { n: 3 })).toBe('3 lokátory');
    expect(t('home.tags', { n: 5 })).toBe('5 lokátorov');
    await setLang('cs');
    expect(t('home.tags', { n: 5 })).toBe('5 lokátorů');
    await setLang('en');
    expect(t('home.tags', { n: 2 })).toBe('2 tags');
  });
  it('starts in the first browser language the app speaks, and a choice in the menu is remembered', async () => {
    const kept = {};
    vi.stubGlobal('localStorage', { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; } });
    vi.stubGlobal('navigator', { languages: ['fr-FR', 'de-AT', 'en'], language: 'fr-FR' });
    expect(detectLang()).toBe('de');
    await setLang(detectLang());
    expect(kept).toEqual({}); // only a choice is kept: the browser's language may change
    await setLang('nl', { save: true });
    expect(getLang()).toBe('nl');
    expect(detectLang()).toBe('nl');
  });
});
