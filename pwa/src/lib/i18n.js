import en from '../i18n/en.js';

/** English is always there (it fills any gap); the other languages are loaded when they are chosen. */
const DICTS = { en };
const LOADERS = {
  sk: () => import('../i18n/sk.js'), cs: () => import('../i18n/cs.js'), de: () => import('../i18n/de.js'),
  es: () => import('../i18n/es.js'), nl: () => import('../i18n/nl.js'),
};
const LOCALES = { en: 'en-GB', sk: 'sk-SK', cs: 'cs-CZ', de: 'de-DE', es: 'es-ES', nl: 'nl-NL' };
export const LANGS = [['en', 'English'], ['sk', 'Slovenčina'], ['cs', 'Čeština'], ['de', 'Deutsch'], ['es', 'Español'], ['nl', 'Nederlands']];
let lang = 'en';
let wanted = 'en';

/** The language chosen in the menu, else the first browser language the app speaks, else English. */
export function detectLang() {
  try {
    const saved = localStorage.getItem('lt.lang');
    if (LOCALES[saved]) return saved;
  } catch { /* storage may be blocked */ }
  const nav = (typeof navigator !== 'undefined' && navigator.languages) || [];
  for (const l of nav) { const c = l.slice(0, 2).toLowerCase(); if (LOCALES[c]) return c; }
  return 'en';
}

/** Switch the language; at once when it is loaded. `save`: the owner chose it. When it can't be loaded, the old one stays. */
export async function setLang(l, { save = false } = {}) {
  const next = LOCALES[l] ? l : 'en';
  wanted = next;
  if (!DICTS[next]) {
    try { DICTS[next] = (await LOADERS[next]()).default; } catch { return false; }
    if (wanted !== next) return false; // another choice came meanwhile
  }
  lang = next;
  if (save) { try { localStorage.setItem('lt.lang', lang); } catch { /* ignore */ } }
  if (typeof document !== 'undefined') document.documentElement.lang = lang;
  return true;
}
export const getLang = () => lang;
export const locale = () => LOCALES[lang];

/** t('key', {n: 3}). A plural entry is chosen by Intl.PluralRules on params.n. */
export function t(key, params = {}) {
  let v = DICTS[lang][key] ?? DICTS.en[key];
  if (v == null) return key;
  if (typeof v === 'object') v = v[new Intl.PluralRules(lang).select(params.n ?? 0)] ?? v.other;
  return v.replace(/\{(\w+)\}/g, (_, k) => (params[k] ?? `{${k}}`));
}
