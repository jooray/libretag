// "Stay signed in on this device": the signer session (NIP-46 client key, remote signer, relays, user
// pubkey, or the NIP-07 choice) and a cache of the tags with their keys live in IndexedDB as one
// AES-GCM blob. The AES key is a WebCrypto CryptoKey made once with extractable=false and stored in
// IndexedDB too: script in this origin can use it in this browser, but nothing can read its bytes.
// Sign-out deletes the whole database, key included.
import { b64decode, b64encode, concatBytes, utf8ToBytes } from './bytes.js';

const DB = 'libretag-session';
const STORE = 'kv';
const AAD = utf8ToBytes('LibreTag web session v1');

const open = () => new Promise((resolve, reject) => {
  const r = indexedDB.open(DB, 1);
  r.onupgradeneeded = () => r.result.createObjectStore(STORE);
  r.onsuccess = () => resolve(r.result);
  r.onerror = () => reject(r.error);
});

async function tx(mode, fn) {
  const db = await open();
  try {
    return await new Promise((resolve, reject) => {
      const t = db.transaction(STORE, mode);
      let out;
      const req = fn(t.objectStore(STORE));
      if (req) req.onsuccess = () => { out = req.result; };
      t.oncomplete = () => resolve(out);
      t.onerror = t.onabort = () => reject(t.error);
    });
  } finally { db.close(); }
}

const idbGet = (k) => tx('readonly', (s) => s.get(k));

export const available = () => typeof indexedDB !== 'undefined' && !!globalThis.crypto?.subtle;

// Several tabs share one stored session. The record under 'blob' is { sid, rev, data }: `sid` names the sign-in,
// `rev` counts the writes. A tab writes only over the revision it has read, checked inside the write transaction
// (IndexedDB runs those one after another across tabs), so it never overwrites what another tab wrote nor brings
// back a session another tab signed out of. A bare string is the format up to 0.7.0: it counts as revision 0.
const stampOf = (rec) => (rec == null ? null : typeof rec === 'string' ? { sid: '', rev: 0 } : { sid: rec.sid, rev: rec.rev });
const sameStamp = (a, b) => (a == null || b == null ? a == b : a.sid === b.sid && a.rev === b.rev);
const newSid = () => [...crypto.getRandomValues(new Uint8Array(8))].map((x) => x.toString(16).padStart(2, '0')).join('');

/** The stamp { sid, rev } of the stored session, null when there is none (or it cannot be read). */
export async function storedStamp() {
  try { return stampOf(await idbGet('blob')); } catch { return null; }
}

/**
 * Encrypt `data` (JSON-able) and store it over the revision `base` (null: no session is stored yet).
 * { state: 'ok', stamp } when written; 'conflict' when another tab wrote this session since, or a session is there
 * that this tab does not know: read it, merge, try again; 'gone' when the session was signed out; 'failed' when the
 * browser refuses (private mode, no IndexedDB).
 */
export async function writeSession(data, base) {
  try {
    const key = (base && await idbGet('key')) || await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: AAD }, key, utf8ToBytes(JSON.stringify(data))));
    const stamp = { sid: base?.sid || base?.keep || newSid(), rev: (base?.rev ?? 0) + 1 };
    let state = 'ok';
    await tx('readwrite', (s) => {
      const q = s.get('blob');
      q.onsuccess = () => {
        const cur = stampOf(q.result);
        if (sameStamp(cur, base)) { s.put(key, 'key'); s.put({ ...stamp, data: b64encode(concatBytes(Uint8Array.of(1), iv, ct)) }, 'blob'); }
        // the session was signed out, or signed out and a new one begun
        else state = base && (!cur || (base.sid && cur.sid && cur.sid !== base.sid)) ? 'gone' : 'conflict';
      };
    });
    return state === 'ok' ? { state, stamp } : { state };
  } catch { return { state: 'failed' }; }
}

/** The stored session { data, stamp }, or null when there is none. `data` is null when the key is gone or the blob is damaged. */
export async function readSession() {
  let rec, key;
  try {
    await tx('readonly', (s) => {
      s.get('key').onsuccess = (e) => { key = e.target.result; };
      s.get('blob').onsuccess = (e) => { rec = e.target.result; };
    });
  } catch { return null; }
  if (rec == null) return null;
  const stamp = stampOf(rec);
  try {
    const raw = b64decode(typeof rec === 'string' ? rec : rec.data);
    if (!key || raw[0] !== 1) return { data: null, stamp };
    const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: raw.slice(1, 13), additionalData: AAD }, key, raw.slice(13));
    return { data: JSON.parse(new TextDecoder().decode(pt)), stamp };
  } catch { return { data: null, stamp }; }
}

/** Sign-out: delete the session, the cache and the CryptoKey (the whole database). */
export async function clearSession() {
  if (typeof indexedDB === 'undefined') return;
  // emptied first: deleting the database waits while another tab has it open
  try { await tx('readwrite', (s) => { s.clear(); }); } catch { /* the delete below still runs */ }
  await new Promise((resolve) => {
    const r = indexedDB.deleteDatabase(DB);
    r.onsuccess = r.onerror = r.onblocked = () => resolve();
  });
}

/** Messages between the tabs of this browser: { type: 'changed' | 'out', stamp }. Without BroadcastChannel the stamps alone decide. */
export function sessionChannel(onMessage) {
  if (typeof BroadcastChannel === 'undefined') return { post() {}, close() {} };
  const ch = new BroadcastChannel(DB);
  ch.onmessage = (e) => onMessage(e.data);
  ch.unref?.(); // Node (tests): an open channel must not keep the process alive
  return { post: (m) => { try { ch.postMessage(m); } catch { /* closed */ } }, close: () => ch.close() };
}
