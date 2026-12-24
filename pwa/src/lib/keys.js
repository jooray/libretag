// Getting a tracker's keys into the web app without any login: a pasted or scanned K0, a bare
// 64-hex string, a `libretag://k0?...` link (whole tag) or a `libretag://share?...` link (a tag
// shared with us: V_e and C_e from an epoch, never K0). Format: docs in the PWA README / report.
import { bytesToHex, hexToBytes } from './bytes.js';
import { KeyChain } from './lt2.js';

export const COLORS = ['red', 'blue', 'green', 'yellow'];
export const SYMBOLS = ['stripe', 'diag', 'triangle', 'circle', 'square'];
const HEX64 = /^[0-9a-f]{64}$/;
const HEX16 = /^[0-9a-f]{16}$/;

/** Link for a whole tag: libretag://k0?v=1&k=<K0 hex>&name=..&type=person|thing|vehicle&mark=<color>-<symbol> */
export function k0Link(tag) {
  const q = new URLSearchParams({ v: '1', k: tag.k0, name: tag.name, type: tag.type, mark: `${tag.mark.color}-${tag.mark.symbol}` });
  return `libretag://k0?${q}`;
}

const markOf = (s) => {
  const [c, y] = (s || '').split('-');
  return { color: COLORS.includes(c) ? c : '', symbol: SYMBOLS.includes(y) ? y : '' };
};
const typeOf = (s) => (['person', 'thing', 'vehicle'].includes(s) ? s : 'thing');

/**
 * Parse pasted text. Returns { k0?, shared?:{epoch,ve,ce}, name, type, mark } or null.
 * `libretag:k0?...` (single colon) is accepted too.
 */
export function parseKeyInput(text) {
  const s = (text || '').trim();
  if (!s) return null;
  const hex = s.toLowerCase().replace(/\s+/g, '');
  if (HEX64.test(hex)) return { k0: hex, name: '', type: 'thing', mark: { color: '', symbol: '' } };
  let u;
  try { u = new URL(s.replace(/^libretag:(?!\/\/)/i, 'libretag://')); } catch { return null; }
  if (u.protocol !== 'libretag:') return null;
  const q = u.searchParams;
  const meta = { name: q.get('name') || '', type: typeOf(q.get('type')), mark: markOf(q.get('mark')) };
  if (u.hostname === 'k0') {
    const k = (q.get('k') || '').toLowerCase();
    return HEX64.test(k) ? { k0: k, ...meta } : null;
  }
  if (u.hostname === 'share') {
    const ve = (q.get('ve') || '').toLowerCase();
    const ce = (q.get('ce') || '').toLowerCase();
    const uk = (q.get('uk') || '').toLowerCase();
    const id = (q.get('id') || '').toLowerCase();
    const epoch = parseInt(q.get('e') || '0', 10);
    if (!HEX64.test(ve) || !(epoch >= 0)) return null;
    // a key that is there but malformed spoils the whole link (as in ShareLink.kt and host/tests/vectors/share.json)
    if (q.has('ce') && !HEX64.test(ce)) return null;
    // full access (app 0.13.3): the console key and the id come together, and only with the command key
    if (q.has('uk')) {
      if (!HEX64.test(uk) || !HEX16.test(id) || !HEX64.test(ce)) return null;
      return { shared: { epoch, ve, ce, uk, id }, ...meta };
    }
    return { shared: { epoch, ve, ce: HEX64.test(ce) ? ce : null }, ...meta };
  }
  return null;
}

/** Build the stored tag record (no secrets beyond the keys, which only live in memory or the sealed cache). */
export function makeTag(parsed, usedMarks = [], fallbackName = 'Tag') {
  let chain, id, rec;
  if (parsed.k0) {
    chain = new KeyChain(hexToBytes(parsed.k0));
    id = chain.idHex;
    rec = { k0: parsed.k0 };
  } else {
    const { epoch, ve, ce } = parsed.shared;
    chain = KeyChain.fromShare(epoch, hexToBytes(ve), ce ? hexToBytes(ce) : null);
    id = bytesToHex(chain.view(epoch).slice(0, 8)); // a stable local id (a view or control share does not carry the real id)
    rec = { share: { ...parsed.shared }, ...(parsed.sharedBy ? { sharedBy: parsed.sharedBy } : {}) };
  }
  let mark = parsed.mark?.color && parsed.mark?.symbol ? parsed.mark : null;
  if (!mark) {
    const used = new Set(usedMarks.map((m) => `${m.color}-${m.symbol}`));
    outer: for (const symbol of SYMBOLS) for (const color of COLORS) if (!used.has(`${color}-${symbol}`)) { mark = { color, symbol }; break outer; }
    mark ??= { color: 'yellow', symbol: 'triangle' };
  }
  return { chain, tag: { id, name: parsed.name || fallbackName, type: parsed.type || 'thing', mark, ...rec } };
}

// ------------------------------------------------------------------ the same tag, shared again

/** epochs apart (64 reports each) a link is still compared over; more is not a real link, and would only cost time */
const SHARE_MAX_STEPS = 10_000;

/** The view key of epoch `e` that share { epoch, ve } leads to (hex). */
const viewAt = (sh, e) => bytesToHex(KeyChain.fromShare(sh.epoch, hexToBytes(sh.ve)).view(e));

/**
 * Do two shares open the same tag? A link carries the keys of the epoch it was made in and a later epoch's key follows
 * from an earlier one, so two links of one tag meet at the later of their epochs.
 */
export function sameShare(a, b) {
  if (!a || !b || Math.abs(a.epoch - b.epoch) > SHARE_MAX_STEPS) return false;
  return a.epoch <= b.epoch ? viewAt(a, b.epoch) === b.ve : viewAt(b, a.epoch) === a.ve;
}

/** Is `sh` a share of the tag whose own keys `chain` holds? */
export const ownsShare = (chain, sh) => !!chain?.k0 && sh.epoch <= SHARE_MAX_STEPS && bytesToHex(chain.view(sh.epoch)) === sh.ve;

/**
 * Share `have` with what `sh` of the same tag adds: control or full access it lacks, or an earlier epoch. Rights are
 * never lowered: a view link for a tag we control changes nothing. Returns `have` itself when nothing is added.
 */
export function mergeShare(have, sh) {
  // the two keys belong to one epoch, so they are taken together
  const take = sh.ce ? !have.ce || sh.epoch < have.epoch : !have.ce && sh.epoch < have.epoch;
  const keys = take ? { ...have, epoch: sh.epoch, ve: sh.ve, ce: sh.ce ?? null } : have;
  return sh.uk && sh.id && !have.uk ? { ...keys, uk: sh.uk, id: sh.id } : keys;
}

/** Tags of a decrypted backup payload to stored records. */
export function tagsFromBackup(payload) {
  const out = [];
  for (const b of payload.tags) {
    const [color, symbol] = (b.mark || '').split('-');
    const parsed = { k0: b.k0, name: b.name, type: typeOf(b.type), mark: markOf(b.mark) };
    const built = makeTag(parsed, out.map((o) => o.tag.mark), b.name);
    built.tag.updated = b.updated || 0;
    built.tag.extra = b.extra ?? {};
    built.tag.zones = Array.isArray(b.extra?.zones) ? b.extra.zones : [];
    built.tag.intervalMin = Number.isFinite(b.extra?.interval_min) ? b.extra.interval_min : null;
    out.push(built);
  }
  return out;
}

// ------------------------------------------------------------------ share out (byte-compatible with the Android app)

// java.net.URLEncoder (ShareLink.kt): everything but A-Z a-z 0-9 . - * _ is escaped, spaces as %20
const enc = (s) => encodeURIComponent(s).replace(/[!'()~]/g, (c) => '%' + c.charCodeAt(0).toString(16).toUpperCase());

/** The console key and id a full-access link carries: derived from K0 for a tag we own, kept from the link for a full-access share. */
export function fullKeys(tag, chain = tag.chain) {
  if (chain?.k0) return { uk: bytesToHex(chain.usbKey), id: chain.idHex };
  const s = tag.share;
  return s?.uk && s?.id ? { uk: s.uk, id: s.id } : null;
}

/** What a tag lets us hand on: view always, control with C_e, full access with C_e and the console key. */
export function shareLevels(tag) {
  const out = ['view'];
  if (tag.chain?.canCommand) out.push('control');
  if (tag.chain?.canCommand && fullKeys(tag)) out.push('full');
  return out;
}

/** The epoch a link is made for: the current one, but never before the one a share starts at. */
export const shareEpoch = (tag, epochOf) => Math.max(tag.chain?.minEpoch ?? 0, epochOf(Math.max(0, tag.lastN)));

/**
 * `libretag://share?v=1&name=..&type=..&mark=..&e=<epoch>&ve=<V_e hex>[&ce=<C_e hex>[&uk=<usb_key hex>&id=<id hex>]]`,
 * parameters in exactly the order the Android app writes them (ShareLink.build). `level` is 'view',
 * 'control' or 'full' (true and false still mean control and view). A tag we do not own passes on
 * only what it holds: its own share epoch and keys.
 */
export function shareLink(tag, chain, epoch, level) {
  const lvl = level === true ? 'control' : level === false || level == null ? 'view' : level;
  const q = [['v', '1'], ['name', tag.name], ['type', tag.type], ['mark', `${tag.mark.color}-${tag.mark.symbol}`],
    ['e', String(epoch)], ['ve', bytesToHex(chain.view(epoch))]];
  if (lvl !== 'view') q.push(['ce', bytesToHex(chain.cmd(epoch))]);
  if (lvl === 'full') {
    const f = fullKeys(tag, chain);
    if (!f) throw new Error('no console key for a full-access link');
    q.push(['uk', f.uk], ['id', f.id]);
  }
  return 'libretag://share?' + q.map(([k, v]) => `${k}=${enc(v)}`).join('&');
}

export const SHARE_WEB_BASE = 'https://cypherpunk.today/libretag/app/';

/** https fallback: the same query, percent-encoded, in the URL fragment (never sent to a server). */
export function shareWebLink(link, base = SHARE_WEB_BASE) {
  return base + '#share=' + enc(link.slice(link.indexOf('?') + 1));
}

/** `#share=<payload>` of an opened web link back to a `libretag://share?...` string, or null. */
export function shareFromHash(hash) {
  const m = /^#share=([^&]+)$/.exec(hash || '');
  if (!m) return null;
  try { return 'libretag://share?' + decodeURIComponent(m[1]); } catch { return null; }
}
