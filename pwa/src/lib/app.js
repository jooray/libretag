// The web app's state and its Nostr traffic: relays, report sync, commands, key backup (copies A and B),
// optional sealed cache. Reading reports needs only the trackers' keys, never a login.
import { SimplePool } from 'nostr-tools/pool';
import { normalizeURL } from 'nostr-tools/utils';
import { b64decode, bytesToHex, hexToBytes } from './bytes.js';
import { backupFilter, buildBackupEvent, derive, deriveFromS, restore } from './backup.js';
import { buildBackupBEvent, buildDeletionB, findBackupB, ownerRelays, randomLocator } from './backupB.js';
import { makeTag, mergeShare, ownsShare, sameShare, tagsFromBackup } from './keys.js';
import { LiveSub } from './live.js';
import { FIRST_SYNC, J_ON_AIR, NOSTR_REPORT_KIND, ReportWindow, WINDOW_AHEAD, commandFp24, epoch, isReportLen, reportTag } from './lt2.js';
import { addSeen, decide, mayRunOlder, supersededAction } from './cmdorder.js';
import { fetchAllReports, findBeyondWindow, queryAll } from './sync.js';
import { CHECK_S_DEFAULT } from './status.js';
import { ackEntries, ackIds, ackNoteSettles, ackPlan, cmdNoteEntry, foreignAckNote, isAckClaim, moreRepublish, recordAck, refreshAnchorVias, siblingAckPlan } from './acks.js';
import { SEEN_KEEP, anchorOnConfirmed, anchorOnForeignAck, anchorOnForeignAckAhead, anchorOnReport, emptyAnchor } from './quietmesh.js';
import { LOST_MIN, QUEUE_KINDS, TRACK_MIN, splitForPeriod, anchorEntries, buildCommand, cancelEvents, mailboxEntries, newGroup, nextSeq, notYetOut, SENT_MAX,
  pruneAnchors, sentOf, signEntry } from './mailbox.js';
import { endCommand, gridNsOf, obsoleteSent, pendingExpired, ranAfterEnd } from './ended.js';
import { mergePayloads, plaintextOf } from './merge.js';
import { checkMnemonic, normalizeMnemonic } from './mnemonic.js';
import { lazySigner, restoreSession } from './signer.js';
import { cacheKey, clearCache, openCache, readCacheBlob, saveHandoff, serializeTag, takeHandoff } from './vault.js';
import { clearSession, readSession, sessionChannel, storedStamp, writeSession } from './session.js';
import { mergeTag } from './sessionmerge.js';
import { GUARD_M, guardOf, intervalMinOf, lastPos, mapTarget, reportEveryOf, statusOf, sortTags } from './status.js';
import { exactNs, guardFires, mergeReport, notBeforeFix, reportTimeMs, upgrades } from './reports.js';
import { distanceM, zoneStep } from './geo.js';
import { counterBack } from './gaps.js';
import { INBOX_INDEXERS, KIND_DM_RELAYS, MAX_EXTRA, KIND_RELAY_LIST, dmTargets, inboxLists, ownerHex, profileEvent, publishEach, welcomeEvent, welcomeWrap } from './welcome.js';
import { generateMnemonic } from '@scure/bip39';
import { wordlist } from '@scure/bip39/wordlists/english.js';

export const DEFAULT_RELAYS = ['wss://nostr.cypherpunk.today', 'wss://relay.primal.net', 'wss://nos.lol'];
const MAX_POSITIONS = 1000;
const CHUNK_N = 125; // counters per query in 'y' mode: 250 tags, like the Android app's filters
export const SYNC_BACK_S = 8 * 86400;  // reports expire after 14 days; a week back is what the timeline shows
export const SYNC_OVERLAP_S = 3600;    // relays may get an event late (bridge queue, other relays); as on Android
/** A relay that answers but refuses a deletion is asked this many times. */
const DEL_TRIES = 30;
const DELS_MAX = 500;
/** The first sync after opening looks back this far: a bridge that had no internet publishes with the hearing time. */
export const SYNC_OPEN_S = 24 * 3600;
export const FETCH_PAGE = 500;
export const FETCH_ALL_MAX = 20_000;   // per relay and sync; above it, back to #y queries (see syncTag)
export const RESYNC_BLOCK = 2048;
export const RESYNC_CAP = 65_536;      // how far past the newest counter the resync looks
const nowS = () => Math.floor(Date.now() / 1000);
/** The `updated` stamp of a change: always later than the last one, so of two changes in one second the second wins. */
const stampAfter = (t) => Math.max(nowS(), (t.updated ?? 0) + 1);

/** The tag's anchor state with `seen` filled in from the exact reports kept in positions (the last SEEN_KEEP
 *  before n), so an anchor_delta that reaches past the anchor's own memory still finds its t0. */
function withSeen(t, n) {
  const a = t.anchor ?? emptyAnchor();
  const seen = { ...a.seen };
  for (const p of t.positions) {
    if (p.n >= n - SEEN_KEEP && p.n < n && p.approxUntil == null && seen[p.n] == null && Number.isFinite(p.receivedAt)) seen[p.n] = p.receivedAt;
  }
  return { ...a, seen };
}

/** The 24-bit cmd_fp of the pending command's 17 B plaintext (PROTOCOL.md 3: report bytes 38, 44, 45). */
const pendingFp = (pend) => (pend?.body ? commandFp24(hexToBytes(pend.body)) : null);

/** A kind 38244 bridge announcement for this wire format: it must carry ["v", "3"]. */
export const isLt3Bridge = (ev) => (ev?.tags ?? []).some((x) => x[0] === 'v' && x[1] === '3');

const loadRelays = () => {
  try { const r = JSON.parse(localStorage.getItem('lt.relays')); if (Array.isArray(r) && r.length) return r; } catch { /* default */ }
  return [...DEFAULT_RELAYS];
};

const markString = (m) => `${m.color}-${m.symbol}`;

export class App {
  constructor() {
    this.pool = new SimplePool({ enablePing: true, enableReconnect: true, onRelayConnectionSuccess: () => { this.emit(); setTimeout(() => this.retryDeletions(), 0); } });
    this.relays = loadRelays();
    this.tags = [];
    this.listeners = new Set();
    this.stay = false;            // "stay signed in on this device": session and cache kept in IndexedDB
    this.backupInfo = { a: null, b: null, bId: null }; // created_at of the backup copies in use
    this.backupPending = false;   // a change is waiting for the signer to write copy B
    this.signer = null;           // Nostr signer (copy B), memory only
    this.aDerived = null;         // S and friends of the phrase (copy A), memory only, wiped on logout
    this.meta = { d: null, owner: null, tombstones: [] };
    this.syncing = new Set();
    this.firstSyncDone = new Set();
    this._subs = new Map();
    this._needSync = new Set();
    this._syncP = null;
    this._globalSub = null;
    this.queryWaitMs = 8000; // how long a relay has for its EOSE in a catch-up
    this.queryMode = 'all';      // 'all': fetch every kind 4243 and match here; 'y': per-tag #y windows (fallback)
    this._saveTimer = null;
    this._saveP = Promise.resolve();
    this._stamp = null;           // the stored session revision this tab last read or wrote (session.js)
    this._baseIds = new Set();    // tags the stored session held at that revision
    this._goneIds = new Set();    // tags removed here since
    this._channel = null;
    this.onSignedOut = null;      // called when another tab signed out of the session this one shares
    this._unanswered = false;     // no relay answered the last sync
    this._claimSub = null;
    this._bridgeSub = null;
    this._knownBridges = new Set();
    this._claimKey = '';
    this._reportYs = new Map();   // y of a copy of a tag's newest or next reports -> { id, n } ("ack sent" notes)
    this._ownAckIds = new Set();  // ids of this app's ACK entries, known before they are published
    this._earlyAckNotes = new Map(); // `${id}:${n}` -> ms: a foreign ACK note that came before report n itself
    this._queues = new Map();
    this._dels = new Map();       // id of a mailbox entry to delete -> { ev, exp, left }, until every relay took it (_publishDeletions)
    this._delBusy = new Map();    // `${entry id} ${url}` -> the send under way
    this._anchoring = new Set();
  }

  subscribe(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  emit() { for (const fn of this.listeners) fn(); }
  tag(id) { return this.tags.find((x) => x.id === id); }
  sorted(now = Date.now()) { return sortTags(this.tags, now); }
  get canSaveBackup() { return !!(this.signer || this.aDerived); }

  // ---------------------------------------------------------------- relays

  setRelays(list) {
    const old = this.relays;
    this.relays = list;
    try { localStorage.setItem('lt.relays', JSON.stringify(list)); } catch { /* ignore */ }
    this.pool.close(old.filter((u) => !list.includes(u)));
    this._closeLive();
    // a new relay may hold older reports: read the whole span again
    for (const t of this.tags) { this._closeSub(t); t.syncedTo = null; this.syncTag(t); }
    this.emit();
  }

  _closeLive() {
    for (const k of ['_globalSub', '_bridgeSub', '_claimSub']) { this[k]?.close(); this[k] = null; }
    this._claimKey = '';
  }

  relayStatus() {
    const st = this.pool.listConnectionStatus();
    return this.relays.map((u) => ({ url: u, ok: st.get(u) === true || st.get(normalizeURL(u)) === true }));
  }

  /** Returns how many times a relay took one of the events. `onAnswer(ev, url, error)`: each answer, error null when taken. */
  async publish(events, relays = this.relays, onAnswer = null) {
    let ok = 0;
    await Promise.all(events.flatMap((ev) => this.pool.publish(relays, ev, { maxWait: 6000 })
      .map((p, i) => p.then(() => { ok++; onAnswer?.(ev, relays[i], null); }, (e) => { onAnswer?.(ev, relays[i], String(e?.message ?? e ?? 'error')); }))));
    return ok;
  }

  // ---------------------------------------------------------------- welcome DM

  /** The owner's pubkey (hex): the signed-in signer, else the owner npub from the backup. */
  get ownerPubkey() { return ownerHex(this.signer?.pubkey) ?? ownerHex(this.meta.owner); }

  /**
   * The tag's welcome DM to the owner again (plus the tag's kind 0 profile). NIP-17 gift wrap to the
   * owner's kind 10050 relays; when there are none or none took it, NIP-04 to our relays and the owner's
   * read relays (the Android app's rule). Returns [{ url, ok, reason }] for the DM that counted, with
   * `nip17` true/false, or null without an owner or K0.
   */
  async sendWelcome(t, text) { return this._sendDm(t, this.ownerPubkey, text); }

  /**
   * The invite DM of a share: the same NIP-17 message as the welcome, from the tag's own Nostr key to
   * `to` (npub or hex). Only a tag with K0 has that key. null without it or with an unusable npub.
   */
  async sendInvite(t, to, text) { return this._sendDm(t, ownerHex(to), text); }

  async _sendDm(t, to, text) {
    if (!to || !t?.k0 || !t.chain) return null;
    const dmSk = t.chain.dmSk;
    let lists = [];
    try {
      lists = await this.pool.querySync([...new Set([...this.relays, ...INBOX_INDEXERS])],
        { kinds: [KIND_RELAY_LIST, KIND_DM_RELAYS], authors: [to] }, { maxWait: 5000 });
    } catch { /* our relays only */ }
    const inbox = inboxLists(lists, to);
    const all = dmTargets(this.relays, [...new Set([...inbox.dm, ...inbox.read])]);
    const now = nowS();
    const profile = publishEach(this.pool, all, profileEvent(dmSk, now), dmSk).catch(() => []);
    let dm = null;
    if (inbox.dm.length) {
      const { wrap, wrapSk } = welcomeWrap(dmSk, to, text, now);
      dm = await publishEach(this.pool, inbox.dm.slice(0, MAX_EXTRA), wrap, wrapSk);
      dm.nip17 = true;
    }
    if (!dm || !dm.some((x) => x.ok)) {
      dm = await publishEach(this.pool, all, welcomeEvent(dmSk, to, text, now), dmSk);
      dm.nip17 = false;
    }
    await profile;
    return dm;
  }

  // ---------------------------------------------------------------- finding keys

  /** Copy A: BIP-39 phrase, derive, find the backup on the relays, decrypt. Free-form passphrases are refused. */
  async restoreFromPhrase(phrase, cb = () => {}) {
    const check = checkMnemonic(phrase);
    if (check !== 'ok') return { state: check };
    cb('deriving');
    const d = await derive(normalizeMnemonic(phrase));
    cb('searching');
    const q = await queryAll(this.pool, this.relays, backupFilter(d), 8000);
    if (!q.answered && !q.events.length) return { state: 'offline' };
    const r = await restore(d, q.events);
    if (r.state === 'found') { this.aDerived = d; this.backupInfo.a = r.event.created_at; }
    return { ...r, derived: d };
  }

  /** Copy B: after a signer is connected, find and decrypt the owner's backup. */
  async restoreFromSigner(signer, cb = () => {}) {
    cb('searching');
    const relays = await ownerRelays(this.pool, this.relays, signer.pubkey);
    const found = await findBackupB(this.pool, relays, signer); // throws when it can't tell whether there is one
    this.signer = signer;
    if (found) { this.backupInfo.b = found.event.created_at; this.backupInfo.bId = found.event.id; }
    this.emit();
    return found ? { state: 'found', payload: found.payload, d: found.d } : { state: 'none' };
  }

  /** Add the tags of a decrypted backup (A and/or B). Remembers `d`, tombstones and the owner. */
  addFromBackup(payload) {
    if (payload.d && !this.meta.d) this.meta.d = payload.d;
    if (payload.owner && !this.meta.owner) this.meta.owner = payload.owner;
    for (const x of payload.tombstones ?? []) if (!this.meta.tombstones.some((y) => y.k0 === x.k0)) this.meta.tombstones.push(x);
    return this.addTags(tagsFromBackup(payload));
  }

  /**
   * A tag of the backup that this browser holds already. One that was added by its key alone (`imported`) belongs to the
   * backup from now on, or the next save would write the backup without it.
   */
  _adoptBackup(t, tag) {
    if (!t.imported || !t.k0 || tag.updated == null) return false;
    t.imported = false;
    for (const k of ['name', 'type', 'mark', 'updated', 'extra', 'zones', 'intervalMin']) t[k] = tag[k];
    return true;
  }

  /** Add tags (already built by keys.js). Existing ids are kept. Returns the added ones. */
  addTags(built) {
    const added = [];
    for (const { chain, tag } of built) {
      const have = this.tag(tag.id);
      if (have) { this._adoptBackup(have, tag); continue; }
      // removed or known before in this session or not: from now on it is one this tab added
      this._goneIds.delete(tag.id); this._baseIds.delete(tag.id);
      const rec = { ...tag, chain, positions: [], lastN: -1, cmdSeq: null, pending: null, lastCommand: null,
        modeUntil: null, modeIntervalS: null, intervalMin: tag.intervalMin ?? null, zones: tag.zones ?? [], extra: tag.extra ?? {}, alarm: null, inZone: null };
      this.tags.push(rec);
      added.push(rec);
    }
    this.persist();
    this.emit();
    for (const t of added) this.syncTag(t);
    return added;
  }

  /** A single tracker by pasted or scanned key: read-only on the backup side, never written to it. */
  addFromParsed(parsed) {
    if (parsed.shared) return this._addShared(parsed);
    const b = makeTag(parsed, this.tags.map((x) => x.mark), parsed.name || 'Tag');
    b.tag.imported = true;
    return this.addTags([b]);
  }

  /** The tag this browser holds already for a parsed key or link, or null. */
  holds(parsed) {
    if (parsed.k0) return this.tags.find((x) => x.k0 === parsed.k0) ?? null;
    return this.tags.find((x) => ownsShare(x.chain, parsed.shared) || sameShare(x.share, parsed.shared)) ?? null;
  }

  /**
   * A share arrives. A tag whose own keys already open it is left alone, as in the Android app. The same tag shared
   * again, maybe from a later epoch, adds to the old record what it lacks (say full access) and never takes a right
   * away. Returns the tags added or changed.
   */
  _addShared(parsed) {
    const old = this.holds(parsed);
    if (old && !old.share) return [];
    const b = makeTag(parsed, this.tags.map((x) => x.mark), parsed.name || 'Tag');
    if (old) {
      if (!this._takeShare(old, parsed.shared)) return [];
      if (parsed.sharedBy) old.sharedBy = parsed.sharedBy;
      this.persist(); this.emit();
      this.syncTag(old);
      return [old];
    }
    b.tag.imported = true;
    return this.addTags([b]);
  }

  /** What share `sh` adds to the shared tag `t`. false when nothing. */
  _takeShare(t, sh) {
    const next = mergeShare(t.share, sh);
    if (next === t.share) return false;
    if (next.epoch < t.share.epoch) t.syncedTo = null; // reports from before the old link open now
    t.share = next;
    t.chain = makeTag({ shared: next }).chain;
    t._win = null; t._grids = undefined;
    return true;
  }

  /** Remember to whom a link went (a local list, like the Android app's "Shared with"). Nothing is sent. */
  noteShare(id, who, level, epoch) {
    const t = this.tag(id);
    if (!t) return;
    t.shares = [...(t.shares ?? []), { who, level, since: Date.now(), epoch }];
    this.persist(); this.emit();
  }

  /** Forget one entry of the list. The keys stay out there: only a new key over USB cuts someone off. */
  stopShare(id, since) {
    const t = this.tag(id);
    if (!t) return;
    t.shares = (t.shares ?? []).filter((x) => x.since !== since);
    this.persist(); this.emit();
  }

  setSigner(signer) { this.signer = signer; this.persist(); this.emit(); }

  /** Text key of the small note about a backup change that is not saved yet, or null. */
  get backupNote() { return this.signer?.online === false ? 'signer.offline' : this.backupPending ? 'bk.waiting' : null; }

  /** Try again to write a change that waited for the signer or a relay. Cheap when nothing is pending. */
  async retryPending() {
    if (!this.backupPending || !this.canSaveBackup || this._retrying) return null;
    this._retrying = true;
    try { return await this.saveBackup(); } finally { this._retrying = false; this.emit(); }
  }

  // ---------------------------------------------------------------- changing and saving the backup

  /** Fields of a tag the web app does not own are kept as they came; the interval is the one we may change. */
  _extraOf(t) {
    const x = { ...(t.extra ?? {}) };
    if (t.intervalMin != null) x.interval_min = t.intervalMin;
    return x;
  }

  /** The tags the backup holds (not single imports, not shares). */
  _backupTags() { return this.tags.filter((t) => t.k0 && !t.imported); }

  _localPayload() {
    return {
      v: 1, created: nowS(), owner: this.meta.owner, d: this.meta.d,
      tags: this._backupTags().map((t) => ({ name: t.name, k0: t.k0, type: t.type, mark: markString(t.mark), updated: t.updated ?? 0, extra: this._extraOf(t) })),
      tombstones: this.meta.tombstones,
    };
  }

  /** Rename / retype a tag, then save the backup. */
  async editTag(id, { name, type, mark }) {
    const t = this.tag(id);
    if (!t) return null;
    t.name = name || t.name;
    if (type) t.type = type;
    if (mark?.color && mark?.symbol) t.mark = { color: mark.color, symbol: mark.symbol };
    t.updated = stampAfter(t);
    this.persist(); this.emit();
    return t.imported ? null : this.saveBackup();
  }

  _forgetTag(t) {
    this._closeSub(t);
    this._stopQueue(t.id);
    this.tags = this.tags.filter((x) => x !== t);
    this._baseIds.delete(t.id); this._goneIds.add(t.id);
  }

  /** Remove a tag; a tombstone keeps the removal from coming back from the other copy. */
  async removeTag(id) {
    const t = this.tag(id);
    if (!t) return null;
    // nobody would see the result of a command still on its way, and a bridge would go on sending it (as on Android)
    const dels = this._endPending(t, 'cancelled');
    if (dels.length) this._publishDeletions(t, dels);
    this._forgetTag(t);
    if (t.k0 && !t.imported) this.meta.tombstones = [...this.meta.tombstones.filter((x) => x.k0 !== t.k0), { k0: t.k0, removed: stampAfter(t) }];
    this.persist(); this.emit();
    return t.k0 && !t.imported ? this.saveBackup() : null;
  }

  /**
   * Read the current copies A and B, merge them with what we hold (per tag, SPEC 12.2) and apply what
   * other devices changed. Writes nothing. Returns { merged, bRelays, changes, aOk, bOk, why } and records the
   * created_at of the copies used in `backupInfo`. aOk / bOk false: that copy could not be read (no relay answered, or
   * the signer did not decrypt it), so it may hold changes that `merged` lacks and must not be written over.
   */
  async _pull(now, { skipSame = false } = {}) {
    const parts = [];
    let aOk = true;
    let why = null; // what did not answer
    if (this.aDerived) {
      const q = await queryAll(this.pool, this.relays, backupFilter(this.aDerived), 6000);
      aOk = q.answered || q.events.length > 0;
      if (!aOk) why = 'relays';
      const r = await restore(this.aDerived, q.events);
      if (r.state === 'found') { parts.push(r.payload); this.backupInfo.a = r.event.created_at; }
    }
    let bRelays = this.relays;
    let bOk = true;
    if (this.signer) {
      try {
        bRelays = await ownerRelays(this.pool, this.relays, this.signer.pubkey);
        const f = await findBackupB(this.pool, bRelays, this.signer, 10, skipSame ? this.backupInfo.bId : null, this.meta.d);
        if (f && !f.unchanged) { parts.push(f.payload); this.meta.d ||= f.d; this.backupInfo.b = f.event.created_at; this.backupInfo.bId = f.event.id; }
      } catch (e) { bOk = false; why = e?.message === 'no relay' ? 'relays' : 'signer'; }
    }
    // what this browser holds is read last: it may have changed while the relays answered
    const merged = mergePayloads([this._localPayload(), ...parts], now);
    let changes = 0;
    for (const e of merged.tags) {
      const t = this.tags.find((x) => x.k0 === e.k0);
      if (e.removed != null) { if (t && !t.imported) { this._forgetTag(t); changes++; } continue; }
      if (t?.imported) {
        if (this._adoptBackup(t, tagsFromBackup({ tags: [e] })[0].tag)) changes++;
      } else if (t) {
        if ((e.updated ?? 0) > (t.updated ?? 0)) {
          changes++;
          t.name = e.name; t.type = e.type; t.updated = e.updated;
          const guardBefore = JSON.stringify(t.extra?.guard ?? null);
          t.extra = e.extra ?? {}; t.zones = Array.isArray(e.extra?.zones) ? e.extra.zones : [];
          if (JSON.stringify(t.extra.guard ?? null) !== guardBefore) { t.guardAlerted = false; if (!t.extra.guard) t.alarm = null; }
          if (Number.isFinite(e.extra?.interval_min)) t.intervalMin = e.extra.interval_min;
          const [color, symbol] = (e.mark || '').split('-');
          if (color && symbol) t.mark = { color, symbol };
        }
      } else if (!this.meta.tombstones.some((x) => x.k0 === e.k0 && x.removed >= (e.updated ?? 0))) {
        changes++;
        this.addTags(tagsFromBackup({ tags: [e] }));
      }
    }
    this.meta.tombstones = merged.tags.filter((e) => e.removed != null).map((e) => ({ k0: e.k0, removed: e.removed }));
    return { merged, bRelays, changes, aOk, bOk, why };
  }

  /** "Check for a newer backup": read, merge, apply, do not write. { changes, offline } (offline: a copy could not be read; why: 'relays' or 'signer') or null. */
  async checkBackup({ auto = false } = {}) {
    if (!this.canSaveBackup || this._checking) return null;
    this._checking = true;
    this._lastCheck = Date.now();
    try {
      const r = await this._pull(nowS(), { skipSame: auto });
      this.persist(); this.emit();
      return { changes: r.changes, offline: !r.aOk || !r.bOk, why: r.why };
    } finally { this._checking = false; }
  }

  /** Every 10 minutes at most, and only when no change is waiting for the signer. */
  autoCheckBackup() {
    if (this.backupPending || Date.now() - (this._lastCheck ?? 0) < 10 * 60_000) return null;
    return this.checkBackup({ auto: true }).catch(() => null);
  }

  /**
   * Save to every copy we can reach: read the current A and B, merge per tag (newest `updated`
   * wins, removals are tombstones), apply what others changed, write the result to both.
   * A copy that could not be read is not written, and one no relay took is not saved: the change then stays
   * pending and is tried again (retryPending).
   * Returns { a: relays that took A | null, b: relays that took B | null }.
   */
  async saveBackup() {
    if (!this.canSaveBackup) return { a: null, b: null, skipped: true };
    const now = nowS();
    const { merged, bRelays, aOk, bOk } = await this._pull(now);
    if (this.signer && !this.meta.d) this.meta.d = randomLocator();
    // the merged list, not this browser's own: a tag it holds another way (or not at all) stays in the backup
    const text = plaintextOf({ created: now, owner: this.meta.owner, d: this.meta.d, tags: merged.tags.filter((e) => e.removed == null), tombstones: this.meta.tombstones });
    this.backupPending = false;
    const out = { a: null, b: null };
    if (this.aDerived) {
      out.a = aOk ? await this.publish([await buildBackupEvent(this.aDerived, text, now)]) : 0;
      if (out.a) this.backupInfo.a = now;
    }
    if (this.signer && this.meta.d) {
      try {
        if (!bOk) throw new Error('copy B not read');
        const ev = await buildBackupBEvent(this.signer, this.meta.d, text, now);
        out.b = await this.publish([ev], bRelays);
        if (out.b) { this.backupInfo.b = now; this.backupInfo.bId = ev.id; }
      } catch { out.deferred = true; } // the signer did not answer: retried later
    }
    if ((this.aDerived && !out.a) || (this.signer && !out.b)) this.backupPending = true;
    this.persist(); this.emit();
    return out;
  }

  /** Delete copy B (empty replacement plus a NIP-09 deletion). Copy A is deleted by its phrase in the Android app. */
  async deleteBackupB() {
    if (!this.signer || !this.meta.d) return 0;
    const now = nowS();
    const relays = await ownerRelays(this.pool, this.relays, this.signer.pubkey);
    return this.publish([await buildBackupBEvent(this.signer, this.meta.d, '', now, true), await buildDeletionB(this.signer, this.signer.pubkey, this.meta.d, now)], relays);
  }

  /**
   * What the app assumes about a tag's report period (minutes; null = detect it from the reports): the wake-up interval
   * and report_every are split from it as the Android app does. Nothing is sent to the tag (that is the INTERVAL command).
   */
  setInterval(id, minutes) {
    const t = this.tag(id);
    if (!t) return;
    if (minutes == null) t.intervalMin = null;
    else {
      const [wake, every] = splitForPeriod(minutes, intervalMinOf(t) ?? 60, reportEveryOf(t));
      t.intervalMin = wake;
      if (every !== reportEveryOf(t)) t.extra = { ...(t.extra ?? {}), report_every: every };
    }
    t.updated = stampAfter(t);
    if (!t.imported && t.k0 && this.canSaveBackup) this.saveBackup().catch(() => {});
    this.persist(); this.emit();
  }

  /**
   * Guard the tag's last GPS position (the backup's `guard`, which the Android app reads too): an alarm when a fix lands
   * more than GUARD_M away. Returns false without a position, else the result of saving the backup (null for a tag that
   * is not in the backup: it guards in this browser only).
   */
  async guardHere(id) {
    const t = this.tag(id);
    const at = t && mapTarget(t, t.positions.at(-1));
    if (!at) return false;
    t.extra = { ...(t.extra ?? {}), guard: { lat: at.lat, lon: at.lon, r_m: GUARD_M, since: nowS() } };
    t.alarm = null; t.guardAlerted = false;
    return this._settingChanged(t);
  }

  /** Stop guarding (also the answer to a guard alarm). */
  async guardOff(id) {
    const t = this.tag(id);
    if (!t) return null;
    t.extra = { ...(t.extra ?? {}), guard: null };
    t.alarm = null; t.guardAlerted = false;
    return this._settingChanged(t);
  }

  async _settingChanged(t) {
    t.updated = stampAfter(t);
    this.persist(); this.emit();
    return t.imported || !t.k0 ? null : this.saveBackup();
  }

  /** Back online or the tab woke up: ask the relays again for what came while this browser could not listen. */
  catchUp(force = false) {
    const now = Date.now();
    if (!force && now - (this._caughtUp ?? 0) < 120_000) return;
    this._caughtUp = now;
    for (const t of this.tags) if (!this.syncing.has(t.id)) this.syncTag(t);
  }

  /** What the diagnosis needs to know about this browser: online, how many relays answer, a catch-up running. */
  diagContext(t) {
    const rs = this.relayStatus();
    return { online: typeof navigator === 'undefined' || navigator.onLine !== false, relaysUp: rs.filter((r) => r.ok).length,
      relaysAll: rs.length, unanswered: this._unanswered, syncing: this.syncing.has(t.id) };
  }

  /** The tag took a new report interval: remember it (and tell the backup, so the Android app and the next sign-in know). */
  _intervalTaken(t, pend) {
    t.intervalMin = pend.wakeMin;
    t.extra = { ...(t.extra ?? {}), report_every: pend.every, check_s: pend.checkS > 0 ? pend.checkS : 0 };
    t.updated = stampAfter(t);
    if (!t.imported && t.k0 && this.canSaveBackup) this.saveBackup().catch(() => {});
  }

  /** Put a single-tag import into the backup. Returns false when there is no backup to save to yet. */
  async addToBackup(id) {
    const t = this.tag(id);
    if (!t || !t.k0) return false;
    t.imported = false; t.updated = stampAfter(t);
    this.meta.tombstones = this.meta.tombstones.filter((x) => x.k0 !== t.k0);
    this.persist(); this.emit();
    if (!this.canSaveBackup) return false;
    await this.saveBackup();
    return true;
  }

  /**
   * A new backup from the web: a 12-word BIP-39 phrase from crypto.getRandomValues. The words are
   * shown once by the UI; `createBackup` writes copy A (and copy B when signed in).
   */
  newPhrase() { return generateMnemonic(wordlist, 128); }

  async createBackup(phrase, now = nowS()) {
    const d = await derive(normalizeMnemonic(phrase));
    this.aDerived = d;
    if (this.signer && !this.meta.d) this.meta.d = randomLocator();
    if (this.signer && !this.meta.owner) this.meta.owner = null;
    for (const t of this._backupTags()) t.updated ||= now;
    return this.saveBackup();
  }

  /** Drop everything this tab holds: subscriptions, tags with their keys, the phrase's S, the signer. */
  _dropAll() {
    for (const id of [...this._queues.keys()]) this._stopQueue(id);
    this._closeLive();
    for (const t of this.tags) this._closeSub(t);
    this.tags = [];
    this.stay = false;
    clearTimeout(this._saveTimer);
    this._stamp = null;
    this._baseIds.clear(); this._goneIds.clear();
    this.aDerived = null;
    this.backupPending = false;
    this.signer?.close();
    this.signer = null;
    // _dels stays: signed deletions hold no key, and a cancelled command must leave the relays after a sign-out too
    this.meta = { d: null, owner: null, tombstones: [] };
    this.backupInfo = { a: null, b: null, bId: null };
    this.emit();
  }

  /** Sign out, in every tab of this browser that shares the stored session: memory, session, cache and CryptoKey. */
  async forgetAll() {
    const stamp = this._stamp;
    this._dropAll();
    clearCache();
    await this._saveP.catch(() => {}); // a write under way must not land after the delete
    await clearSession();
    if (stamp) this._channelOpen().post({ type: 'out', stamp });
    // no key among them; they cross the reload that follows and go on in the signed-out page
    if (this._dels.size) saveHandoff({ dels: [...this._dels.values()] });
  }

  // ---------------------------------------------------------------- stay signed in (IndexedDB)

  /** Turn "stay signed in" on and write the session now. Returns false when the browser refuses storage. */
  async enableStay() {
    this.stay = true;
    this._channelOpen();
    return this.persistNow();
  }

  persist() {
    if (!this.stay) return;
    clearTimeout(this._saveTimer);
    this._saveTimer = setTimeout(() => this.persistNow(), 600);
  }

  /** Write the session now, after any write under way. False when it was not written. */
  persistNow() {
    if (!this.stay) return Promise.resolve(false);
    clearTimeout(this._saveTimer);
    const p = this._saveP.then(() => this._save());
    this._saveP = p.catch(() => {});
    return p;
  }

  /**
   * One write. The stored session is shared by every tab: when another tab wrote since this one last read it, its
   * state is taken in first and the write is tried again over that revision, so neither tab's tags are lost. When it
   * was signed out elsewhere, nothing is written and this tab drops its keys too.
   */
  async _save() {
    for (let i = 0; i < 8 && this.stay; i++) {
      const ids = this.tags.map((t) => t.id);
      const gone = [...this._goneIds];
      const r = await writeSession({
        v: 1, meta: this.meta, tags: this.tags.map(serializeTag), backupPending: this.backupPending, backupInfo: this.backupInfo, dels: [...this._dels.values()],
        S: this.aDerived ? Array.from(this.aDerived.S) : null,
        signer: this.signer?.session() ?? null,
      }, this._stamp);
      if (!this.stay) return false; // signed out here meanwhile: forgetAll() deletes what this wrote
      if (r.state === 'ok') {
        this._stamp = r.stamp;
        this._baseIds = new Set(ids);
        for (const id of gone) this._goneIds.delete(id);
        this._channelOpen().post({ type: 'changed', stamp: r.stamp });
        return true;
      }
      if (r.state === 'gone') { this._signedOutElsewhere(); return false; }
      if (r.state !== 'conflict') return false;
      await this._readOther();
    }
    return false;
  }

  /** The stored session changed or was signed out in another tab (also without a message: asked when the tab wakes up). */
  checkSession() {
    if (!this.stay || !this._stamp) return Promise.resolve();
    const p = this._saveP.then(async () => {
      if (!this.stay || !this._stamp) return;
      const cur = await storedStamp();
      if (!cur || (cur.sid && this._stamp.sid && cur.sid !== this._stamp.sid)) this._signedOutElsewhere();
      else if (cur.sid !== this._stamp.sid || cur.rev !== this._stamp.rev) await this._readOther();
    });
    this._saveP = p.catch(() => {});
    return p;
  }

  _channelOpen() {
    this._channel ??= sessionChannel((m) => {
      if (!this.stay || !this._stamp || !m?.stamp) return;
      // the store decides, the message only says when to look
      if (m.type === 'out' || m.stamp.sid !== this._stamp.sid || m.stamp.rev > this._stamp.rev) this.checkSession();
    });
    return this._channel;
  }

  _signedOutElsewhere() {
    this._dropAll();
    this.onSignedOut?.();
  }

  /** Read the stored session another tab wrote and take in what this one does not know. */
  async _readOther() {
    const got = await readSession();
    if (!got) return; // deleted just now: the next write or check finds out
    // a session of the old format has no name: it keeps the one this tab knows
    this._stamp = got.stamp.sid || !this._stamp ? got.stamp : { ...got.stamp, keep: this._stamp.sid || this._stamp.keep };
    if (got.data?.tags) this._takeOther(got.data);
    else { this._baseIds.clear(); this._goneIds.clear(); } // unreadable: nothing in it to compare with
  }

  _takeOther(h) {
    const theirs = new Set(h.tags.map((s) => s.id));
    // someone else's session in the same browser: its tags are kept, but never written to this owner's backup
    const foreign = (this.signer && h.signer && this.signer.pubkey !== h.signer.pubkey)
      || (this.aDerived && h.S && bytesToHex(this.aDerived.S) !== bytesToHex(Uint8Array.from(h.S)));
    // a tag both tabs knew and the other no longer has was removed there; one only this tab has was added here
    for (const t of [...this.tags]) if (!theirs.has(t.id) && this._baseIds.has(t.id)) { this._closeSub(t); this._stopQueue(t.id); this.tags = this.tags.filter((x) => x !== t); }
    const added = [];
    for (const s of h.tags) {
      const t = this.tag(s.id) ?? (s.share ? this.tags.find((x) => sameShare(x.share, s.share)) : null);
      if (t) {
        if (t.share && s.share) this._takeShare(t, s.share);
        const had = t.pending;
        const dropped = mergeTag(t, s, MAX_POSITIONS);
        if (dropped) {
          if (dropped === had) this._stopQueue(t.id);
          const dels = cancelEvents(dropped.sent, t.chain);
          if (dels.length) this._publishDeletions(t, dels);
        } else if (had && !t.pending) this._stopQueue(t.id);
        if (t.pending && t.pending !== had) this._confirmFromHistory(t);
      } else if (!this._goneIds.has(s.id)) {
        const rec = this._savedTag(s);
        if (foreign) rec.imported = true;
        this.tags.push(rec); added.push(rec);
      }
    }
    this._keepDeletions(h.dels);
    if (!foreign) {
      if (h.meta) {
        this.meta.d ||= h.meta.d ?? null; this.meta.owner ||= h.meta.owner ?? null;
        for (const x of h.meta.tombstones ?? []) {
          const y = this.meta.tombstones.find((z) => z.k0 === x.k0);
          if (!y) this.meta.tombstones.push(x); else if (x.removed > y.removed) y.removed = x.removed;
        }
      }
      if (h.S && !this.aDerived) this.aDerived = deriveFromS(Uint8Array.from(h.S));
      if (h.signer && !this.signer) this.signer = lazySigner(h.signer, this.pool);
      this.backupPending ||= !!h.backupPending;
      const bi = h.backupInfo ?? {};
      if ((bi.a ?? 0) > (this.backupInfo.a ?? 0)) this.backupInfo.a = bi.a;
      if ((bi.b ?? 0) > (this.backupInfo.b ?? 0)) { this.backupInfo.b = bi.b; this.backupInfo.bId = bi.bId; }
    }
    this._baseIds = theirs;
    for (const id of [...this._goneIds]) if (!theirs.has(id)) this._goneIds.delete(id);
    this.emit();
    for (const t of added) this.syncTag(t);
    this._watchClaims();
  }

  /** On load: open the stored session without any signer round-trip. The signer reconnects when it is needed. */
  async restoreStay() {
    const got = await readSession();
    const h = got?.data;
    if (!h?.tags) return false;
    this.stay = true;
    this._stamp = got.stamp;
    this._baseIds = new Set(h.tags.map((s) => s.id));
    this._channelOpen();
    if (h.S) this.aDerived = deriveFromS(Uint8Array.from(h.S));
    if (h.meta) this.meta = { d: h.meta.d ?? null, owner: h.meta.owner ?? null, tombstones: h.meta.tombstones ?? [] };
    if (h.signer) this.signer = lazySigner(h.signer, this.pool);
    this.backupPending = !!h.backupPending;
    if (h.backupInfo) this.backupInfo = { a: null, b: null, bId: null, ...h.backupInfo };
    this._keepDeletions(h.dels);
    this._loadSaved(h.tags);
    return true;
  }

  /** The old passphrase-locked blob (versions before this one): unlock it once, then it is converted. Returns 'ok' | 'wrong' | 'none'. */
  async unlockCache(passphrase) {
    const blob = readCacheBlob();
    if (!blob) return 'none';
    const d = await derive(normalizeMnemonic(checkMnemonic(passphrase) === 'ok' ? passphrase : '') || passphrase);
    let key = cacheKey(d.S);
    let data = await openCache(key, blob);
    let used = d;
    if (!data) { // a free-form lock passphrase is not lowercased
      const d2 = await derive(passphrase);
      key = cacheKey(d2.S); data = await openCache(key, blob); used = d2;
    }
    if (!data) return 'wrong';
    if (data.lockIsPhrase) this.aDerived = used;
    if (data.meta) this.meta = { d: data.meta.d ?? null, owner: data.meta.owner ?? null, tombstones: data.meta.tombstones ?? [] };
    this._loadSaved(data.tags);
    return 'ok';
  }

  /** The tag record of a stored one (vault.js serializeTag). */
  _savedTag(s) {
    const parsed = s.k0 ? { k0: s.k0, name: s.name, type: s.type, mark: s.mark }
      : { shared: s.share, name: s.name, type: s.type, mark: s.mark };
    const { chain, tag } = makeTag(parsed, [], s.name);
    // the id of a shared tag stays when a later link moved its keys to another epoch
    return { ...tag, id: s.id ?? tag.id, chain, sharedBy: s.sharedBy, shares: s.shares ?? [], positions: s.positions ?? [], lastN: s.lastN ?? -1, cmdSeq: s.cmdSeq,
      pending: s.pending, lastCommand: s.lastCommand, ended: s.ended ?? [], endedRan: s.endedRan ?? null, lastExpired: s.lastExpired ?? null, modeUntil: s.modeUntil,
      modeIntervalS: s.modeIntervalS, intervalMin: s.intervalMin ?? null, updated: s.updated ?? 0, imported: !!s.imported,
      extra: s.extra ?? {}, zones: s.zones ?? [], alarm: s.alarm ?? null, inZone: s.inZone ?? null, syncedTo: s.syncedTo ?? null,
      mbAnchors: s.mbAnchors ?? {}, anchor: s.anchor ?? null, lastAck: s.lastAck ?? null, leftPlace: s.leftPlace ?? null, leftAt: s.leftAt ?? null, guardAlerted: !!s.guardAlerted,
      counterBackAt: s.counterBackAt ?? null };
  }

  _loadSaved(list) {
    for (const s of list) this.tags.push(this._savedTag(s));
    this.emit();
    for (const t of this.tags) this.syncTag(t);
  }

  // ---------------------------------------------------------------- reload handoff (automatic version refresh)

  /**
   * Without "stay signed in", keys, reports and the session cross the automatic reload in
   * sessionStorage (gone when the tab closes) and are deleted when read. With it, the IndexedDB
   * session is simply written before the reload.
   */
  stashForReload() {
    if (this.stay) return this.persistNow();
    if (!this.tags.length && !this._dels.size) return;
    saveHandoff({
      tags: this.tags.map(serializeTag), meta: this.meta, dels: [...this._dels.values()],
      S: this.aDerived ? Array.from(this.aDerived.S) : null,
      signer: this.signer?.session() ?? null,
    });
  }

  takeStash() {
    const h = takeHandoff();
    this._keepDeletions(h?.dels);
    if (!h?.tags?.length) return false;
    if (h.S) this.aDerived = deriveFromS(Uint8Array.from(h.S));
    if (h.meta) this.meta = h.meta;
    this._loadSaved(h.tags);
    if (h.signer) restoreSession(h.signer, this.pool).then((s) => { if (s) this.setSigner(s); });
    return true;
  }

  // ---------------------------------------------------------------- reading reports

  _closeSub(t) { this._subs.get(t.id)?.close(); this._subs.delete(t.id); }

  _window(t) {
    if (!t._win) t._win = new ReportWindow(t.chain, t.lastN, exactNs(t.positions));
    return t._win;
  }

  /**
   * Reading reports (audit 3.1, "metadata on relays"). By default the relays are asked for every
   * kind 4243 since the last sync, without any #y filter, and the events are matched here against each
   * tag's window: a relay learns only that someone reads LibreTag reports, not which tags belong
   * together. Paginated per relay (`until` + `limit`), deduplicated by id. When one relay has more than
   * FETCH_ALL_MAX events in that span (about 6 MB at ~300 B each, roughly a day of 800 tags at one
   * report an hour), downloading everything costs more than it hides, and the app falls back to the
   * old per-tag #y window queries for the rest of the session ('y' mode).
   * syncTag() calls coalesce into one sync for all tags that asked.
   */
  syncTag(t) {
    this._needSync.add(t.id);
    this.syncing.add(t.id);
    this.emit();
    if (!this._syncP) {
      this._syncP = (async () => {
        await Promise.resolve();
        try {
          while (this._needSync.size) {
            const ids = [...this._needSync];
            this._needSync.clear();
            const tags = ids.map((id) => this.tag(id)).filter(Boolean);
            try { await this._syncTags(tags); } catch { /* next sync tries again */ }
            for (const x of tags) {
              this.syncing.delete(x.id);
              this.firstSyncDone.add(x.id);
              if (x.pending) this.publishPending(x).catch(() => {}); // resume what a closed tab left unpublished
              this.publishAnchors(x).catch(() => {});
            }
            for (const id of ids) this.syncing.delete(id);
            this._startLive();
            this._watchClaims();
            this.retryDeletions();
            this.emit();
          }
        } finally { this._syncP = null; }
      })();
    }
    return this._syncP;
  }

  async _syncTags(tags) {
    if (this.queryMode === 'all') {
      const now = nowS();
      const from = Math.max(now - SYNC_BACK_S, Math.min(...tags.map((t) => (t.syncedTo ? t.syncedTo - SYNC_OVERLAP_S : now - SYNC_BACK_S))));
      const fetch = (since) => fetchAllReports(this.pool, this.relays, since, { max: FETCH_ALL_MAX, page: FETCH_PAGE, maxWait: this.queryWaitMs });
      // the first sync of a tag in this page looks further back, for reports a bridge published late
      const wide = tags.some((t) => !t._scanned) ? Math.min(from, now - SYNC_OPEN_S) : from;
      let r = await fetch(wide);
      if (r.overflow && wide < from) r = await fetch(from); // too many reports for the extra span: do without it
      this._unanswered = !r.answered && !r.overflow;
      if (r.stale.length) this._dropStale(r.stale);
      if (!r.overflow) {
        await this._matchAll(tags, r.events);
        // only a fetch some relay answered in full covers the range: otherwise the next catch-up asks again
        if (r.answered) for (const t of tags) { t.syncedTo = now; t._scanned = true; }
        this.persist();
        return;
      }
      this.queryMode = 'y';
    }
    for (const t of tags) await this._syncTagByY(t);
  }

  /**
   * Relays that count as connected but did not answer: their socket is dead (the computer slept). Close
   * them so the next query connects anew; the live subscriptions that ran over them are opened again after the sync.
   */
  _dropStale(urls) {
    try { this.pool.close(urls); } catch { /* gone already */ }
    this._closeLive();
    for (const t of this.tags) this._closeSub(t);
  }

  /** Match a batch of relay events against tags locally; stale tags search further (resync in blocks). */
  async _matchAll(tags, events) {
    const items = [];
    for (const ev of events.sort((x, y) => x.created_at - y.created_at)) {
      let p;
      try { p = b64decode(ev.content); } catch { continue; }
      if (!isReportLen(p.length)) continue; // 61 / 67 B: a report copy (Wi-Fi and BLE packets are not opened here)
      items.push({ ev, p, x: bytesToHex(p.slice(0, 4)), used: false });
    }
    for (const t of tags) {
      t._win = new ReportWindow(t.chain, t.lastN, exactNs(t.positions));
      // the window slides only on rebuild: repeat until a pass finds nothing new
      for (let pass = 0; pass < 40; pass++) {
        let n = 0;
        for (const it of items) {
          if (it.used || (!t._win.table.has(it.x) && !t._win.second.has(it.x))) continue;
          if (await this._onEvent(t, it.ev, false, it.p)) { it.used = true; n++; }
        }
        t._win.rebuild();
        if (!n) break;
      }
      // only a tag that is overdue (or never heard) searches further: ~130 000 HMACs per tag
      const st = statusOf(t, Date.now());
      if (st.kind !== 'SILENT' && st.kind !== 'WAITING') continue;
      const rest = items.filter((it) => !it.used && it.ev.created_at > (t._resyncChecked ?? 0));
      if (!rest.length) continue;
      const hit = await findBeyondWindow(t.chain, t.lastN, rest, { cap: RESYNC_CAP });
      t._resyncChecked = Math.max(...rest.map((it) => it.ev.created_at));
      if (!hit) continue;
      { const tm = reportTimeMs(hit.item.ev); await this._addReport(t, hit.n, hit.report, tm.at, tm.until); }
      hit.item.used = true;
      t._win = new ReportWindow(t.chain, t.lastN, exactNs(t.positions));
      for (const it of items) if (!it.used && t._win.table.has(it.x) && await this._onEvent(t, it.ev, false, it.p)) it.used = true;
      t._win.rebuild();
    }
  }

  /** 'y' mode: query the relays for the counters we expect next (250 #y per REQ), as before. */
  async _syncTagByY(t) {
    const win = (t._win = new ReportWindow(t.chain, t.lastN, exactNs(t.positions)));
    const since = nowS() - SYNC_BACK_S;
    const pass = async (lo, hi) => {
      const ranges = [];
      for (let a = lo; a <= hi; a += CHUNK_N) ranges.push([a, Math.min(hi, a + CHUNK_N - 1)]);
      const found = [];
      let i = 0;
      const worker = async () => {
        while (i < ranges.length) {
          const [a, b] = ranges[i++];
          const tags = win.tagsRange(a, b);
          try {
            const evs = await this.pool.querySync(this.relays, { kinds: [NOSTR_REPORT_KIND], '#y': tags, since }, { maxWait: 6000 });
            found.push(...evs);
          } catch { /* a relay may be down; the others answer */ }
        }
      };
      await Promise.all([worker(), worker(), worker(), worker()]);
      found.sort((x, y) => x.created_at - y.created_at);
      let n = 0;
      for (const ev of found) if (await this._onEvent(t, ev, false)) n++;
      win.rebuild();
      return { n, found };
    };
    const floor = t.chain.minEpoch * 64;
    const before0 = t.lastN;
    if (t.lastN < 0) await pass(floor, floor + FIRST_SYNC - 1);
    for (let guard = 0; guard < 20; guard++) {
      const before = t.lastN;
      const { n: got } = await pass(Math.max(floor, t.lastN + 1), t.lastN + 256);
      if (!got && t.lastN >= 0 && guard === 0) await pass(t.lastN + 257, t.lastN + WINDOW_AHEAD);
      if (t.lastN === before) break;
    }
    // resync beyond the window, in blocks, once per session and only for a tag silent for 12 h:
    // each block costs ~17 REQs here and shows the relays more tags of the same tag
    const last = t.positions.at(-1)?.receivedAt ?? 0;
    if (t.lastN === before0 && !t._resyncByY && Date.now() - last > 12 * 3600_000) {
      t._resyncByY = true;
      const base = t.lastN < 0 ? floor + FIRST_SYNC : t.lastN + 1 + WINDOW_AHEAD;
      for (let lo = base; lo < base - WINDOW_AHEAD + RESYNC_CAP; lo += RESYNC_BLOCK) {
        const { found } = await pass(lo, lo + RESYNC_BLOCK - 1);
        const items = found.map((ev) => { try { const p = b64decode(ev.content); return { ev, p, x: bytesToHex(p.slice(0, 4)) }; } catch { return null; } }).filter(Boolean);
        const hit = items.length && await findBeyondWindow(t.chain, lo - 1 - WINDOW_AHEAD, items, { cap: WINDOW_AHEAD + RESYNC_BLOCK });
        if (hit) {
          { const tm = reportTimeMs(hit.item.ev); await this._addReport(t, hit.n, hit.report, tm.at, tm.until); }
          t._win = new ReportWindow(t.chain, t.lastN, exactNs(t.positions));
          for (const it of items) await this._onEvent(t, it.ev, false, it.p);
          break;
        }
      }
    }
  }

  /** Live: one subscription for all kind 4243 ('all' mode), or one #y subscription per tag ('y' mode). */
  _startLive() {
    this._ensureBridgeSub();
    if (this.queryMode === 'all') {
      // a relay that was down when this began gets its subscription once it answers
      if (this._globalSub) { this._globalSub.renew(); return; }
      // a relay sends a new event only when its created_at is inside the filter: a bridge publishes a late one with the
      // time it heard the report
      this._globalSub = new LiveSub(this.pool, this.relays, [{ kinds: [NOSTR_REPORT_KIND], since: nowS() - SYNC_OVERLAP_S }], async (ev) => {
        // no sync mark here: a live report says nothing about the ones a missed catch-up did not fetch
        for (const t of this.tags) if (this.firstSyncDone.has(t.id) && await this._onEvent(t, ev, true)) break;
      });
      return;
    }
    this._globalSub?.close(); this._globalSub = null;
    for (const t of this.tags) {
      if (!this.firstSyncDone.has(t.id)) continue;
      if (this._subs.has(t.id)) this._subs.get(t.id).renew(); else this._live(t);
    }
  }

  _live(t) {
    this._closeSub(t);
    const win = this._window(t);
    const tags = win.tagsAhead(128);
    this._subs.set(t.id, new LiveSub(this.pool, this.relays, [{ kinds: [NOSTR_REPORT_KIND], '#y': tags, since: nowS() - SYNC_OVERLAP_S }], async (ev) => {
      if (await this._onEvent(t, ev, true) && this.tags.includes(t)) this._live(t);
    }));
  }

  /** Opens one relay event for a tag. true when it carried a new report. */
  async _onEvent(t, ev, live, decoded = null) {
    let p = decoded;
    if (!p) { try { p = b64decode(ev.content); } catch { return false; } }
    if (!isReportLen(p.length)) return false;
    const tm = reportTimeMs(ev);
    const win = this._window(t);
    const hit = await win.open(p, live, tm.until != null, tm.at);
    if (hit) {
      await this._addReport(t, hit.n, hit.report, tm.at, tm.until, hit.j, bytesToHex(p.slice(0, 4)), live);
      return true;
    }
    if (tm.until != null) return false;
    const sec = await win.openSecond(p, tm.at);
    if (!sec) return false;
    await this._onSecondCopy(t, sec.n, sec.j, tm.at, sec.report, bytesToHex(p.slice(0, 4)));
    return true;
  }

  /**
   * Second copy of an already-opened report (e.g. a flood copy after a hello copy): updates anchor and vias (P8). It is
   * no new position and no notification, but a sibling copy (another x of the newest n) gets its own live ACK entry
   * while no "ack sent" note settled one of n's entries (siblingAckPlan): a bridge that heard only it cannot use an
   * entry that names another copy's x.
   */
  async _onSecondCopy(t, n, j, receivedAt, r, x) {
    const addVia = () => { for (const g of [t.anchor.a, ...(t.anchor.cands ?? [])]) if (g && g.n === n && x && !(g.vias ?? []).includes(x)) g.vias = [...(g.vias ?? []), x].slice(-5); };
    t.anchor = anchorOnReport(t.anchor ?? emptyAnchor(), n, j, receivedAt, r.anchorDelta, false, r.schedMismatch, r.mustFlood);
    addVia();
    const ack = n === t.lastN && this.firstSyncDone.has(t.id) ? siblingAckPlan(t, n, j, x, receivedAt, r, Date.now()) : null;
    // the first live ACK for n (the first copy got none, or only timed ones): the tag anchors on n unless KEEP_ANCHOR
    const firstLive = ack && !(t.lastAck?.n === n && t.lastAck.live !== false);
    if (firstLive && !ack.keepAnchor) { t.anchor = anchorOnReport(t.anchor, n, j, receivedAt, r.anchorDelta, true, r.schedMismatch, r.mustFlood); addVia(); }
    else if (firstLive && ack.keepAnchor) t.anchor = refreshAnchorVias(t.anchor, n, x);
    this.persist();
    this.emit();
    if (ack) this.publishAck(t, ack).catch(() => {});
    if (t.pending && this.firstSyncDone.has(t.id)) this.publishPending(t).catch(() => {});
  }

  /** approxUntil (ms): a bridge drained the report late, the time lies in [receivedAt, approxUntil] (0.8.1) */
  async _addReport(t, n, r, receivedAt, approxUntil = null, j = -1, x = null, live = false) {
    if (approxUntil != null) receivedAt = notBeforeFix(r, receivedAt, approxUntil);
    const isNew = n > t.lastN;
    const pos = { n, receivedAt, ...r, j, ...(x ? { x } : {}) };
    delete pos.neighbours; delete pos.wifi;
    pos.neighbourCount = r.neighbours.length;
    if (approxUntil != null) pos.approxUntil = Math.max(approxUntil, receivedAt);
    // the first exact copy of the newest report: its checks can be scheduled now
    const upgrade = upgrades(t, pos);
    if (counterBack(t.positions, pos)) t.counterBackAt = receivedAt; // a second tag on this key, or a restored state
    mergeReport(t.positions, pos, MAX_POSITIONS);
    // the latest time it can have been heard
    const heardBy = pos.approxUntil ?? receivedAt;
    t.lastN = Math.max(t.lastN, n);
    if (isNew && r.hasFix && t.zones?.length) {
      const step = zoneStep(t.zones, t.inZone, r);
      // leaving a place is an event shown for 12 h (Android 0.9), not a latched alarm; leaving with your own device is none
      if (step.left && r.quietReason !== 'owner') { t.leftPlace = step.left; t.leftAt = receivedAt; }
      t.inZone = step.inZone;
      if (step.inZone) { t.leftPlace = null; t.leftAt = null; }
    }
    // the guard: a fix further than the radius from the guarded spot raises the alarm once
    const guard = guardOf(t);
    const moved = !!guard && r.hasFix && approxUntil == null && distanceM(guard.lat, guard.lon, r.lat, r.lon) > Math.max(guard.r_m || GUARD_M, 3 * (r.haccM ?? 0));
    if (guardFires(moved, t.guardAlerted, isNew, upgrade)) {
      t.alarm = { guard: true, at: receivedAt };
      t.guardAlerted = true;
    }
    let confirmed = false;
    let refused = false;
    let superseded = null;
    const pend = t.pending;
    let supAction = null;
    // the counters seen while it is pending: a superseded command is queued again only without a gap
    addSeen(pend, n);
    // PROTOCOL.md 3: any report above the one the command was queued after that shows its (cmd_seq, cmd_fp) confirms
    // it, CMD_ACK or not; the newest one with the same or a newer cmd_seq and another pair supersedes it
    const decision = decide(pend, pendingFp(pend), n, isNew, r.cmdSeq, r.cmdFp);
    if (decision === 'confirmed' && r.cmdRefused) {
      // tag 0.12.0: it took the command but does not know its opcode (byte 43 bit 6). Nothing changed on the tag;
      // the rest of the entries are deleted as after a confirmation and the slip says it is not supported.
      refused = true;
      t.lastExpired = { kind: pend.kind, at: receivedAt, why: 'refused' };
      const rest = cancelEvents(pend.sent, t.chain);
      t.pending = null;
      this._stopQueue(t.id);
      if (rest.length) this._publishDeletions(t, rest);
      this._watchClaims();
    } else if (decision === 'confirmed') {
      confirmed = true;
      this._confirmed(t, pend, receivedAt);
      // the send it answered was on one of the grids: that grid is the tag's (R32). Not when the report's time is only
      // approximate: the report moved the tag's anchor on, and its own grid can't be built without an exact time.
      if (pend.sentForGrid != null && t.anchor && approxUntil == null) {
        const gridN = [t.anchor.a, ...(t.anchor.cands ?? [])].find((g) => g && (g.n === pend.sentForGrid || g.viaN === pend.sentForGrid))?.n ?? pend.sentForGrid;
        t.anchor = anchorOnConfirmed(t.anchor, gridN);
      }
      this._watchClaims();
    } else if (decision === 'superseded') {
      // another device's command reached the tag first: this one can no longer run. It goes out once more with the
      // next number when every report since it was queued was seen (else its answer may have been lost and it may
      // have run: the owner decides, "Send again"); the second time the owner is told it was not carried out.
      superseded = pend;
      supAction = supersededAction(pend.queuedAtN, pend.seenNs, n, !!pend.requeued);
      const dels = this._endPending(t, 'superseded');
      if (dels.length) this._publishDeletions(t, dels);
      if (supAction === 'told') t.lastExpired = { kind: pend.kind, at: receivedAt, why: 'superseded' };
      else if (supAction === 'unknown') {
        t.lastExpired = { kind: pend.kind, at: receivedAt, why: 'superseded_unknown',
          again: { kind: pend.kind, intervalS: pend.intervalS, durationMin: pend.durationMin, wakeMin: pend.wakeMin, every: pend.every, checkS: pend.checkS } };
      }
    } else if (pend && isNew && heardBy > pend.queuedAt) {
      pend.reportsSince = (pend.reportsSince ?? 0) + 1;
      if (pend.reportsSince >= 2) { pend.notConfirmed = true; pend.sentAt = null; }
    }
    // a command this app ended (cancelled, replaced, expired) that the tag carried out anyway: a bridge sent it
    // before the deletion reached it. The owner is told, and the mode it set counts from this report.
    const ran = confirmed || refused || superseded || r.cmdRefused ? { hit: null } : ranAfterEnd(t.ended, n, r.cmdSeq, r.cmdFp);
    if (ran.hit) {
      const e = ran.hit;
      t.ended = ran.rest;
      t.endedRan = { kind: e.kind, why: e.why, at: heardBy, n };
      if (isNew && e.kind === 'LOST' && r.mode === 'LOST') { t.modeUntil = receivedAt + LOST_MIN * 60_000; t.modeIntervalS = 600; }
      else if (isNew && e.kind === 'TRACK' && r.mode === 'TRACK') { t.modeUntil = receivedAt + (e.durationMin ?? TRACK_MIN) * 60_000; t.modeIntervalS = e.intervalS ?? 300; }
    }
    if (r.mode === 'IDLE' && isNew && !confirmed) { t.modeUntil = null; t.modeIntervalS = null; }
    // Settle the anchor (anchor_delta, flood) and vias on the new report FIRST, then decide KEEP_ANCHOR against
    // the post-report anchor, and only add n as the candidate when the live ACK does NOT set KEEP_ANCHOR.
    const updateVias = (anc) => {
      const iv = intervalMinOf(t);
      for (const g of [anc.a, ...(anc.cands ?? [])]) {
        if (!g) continue;
        if (g.intervalMin == null && iv > 0) g.intervalMin = iv;
        if (g.n === n && x && !(g.vias ?? []).includes(x)) g.vias = [...(g.vias ?? []), x].slice(-5);
        else if (!g.vias?.length) {
          const pv = [...new Set((t.positions ?? []).filter((p) => p.n === g.n && p.x).map((p) => p.x))].slice(-5);
          if (pv.length) g.vias = pv;
        }
      }
    };
    if (approxUntil == null && (isNew || upgrade)) {
      t.anchor = anchorOnReport(withSeen(t, n), n, j, receivedAt, r.anchorDelta, false, r.schedMismatch, r.mustFlood);
      updateVias(t.anchor);
    }
    const ack = isNew && approxUntil == null && x != null && this.firstSyncDone.has(t.id) ? ackPlan(t, pos, Date.now()) : null;
    if (approxUntil == null && (isNew || upgrade) && ack?.live === true && !ack.keepAnchor) {
      t.anchor = anchorOnReport(t.anchor ?? emptyAnchor(), n, j, receivedAt, r.anchorDelta, true, r.schedMismatch, r.mustFlood);
      updateVias(t.anchor);
    } else if (approxUntil == null && (isNew || upgrade) && ack?.live === true && ack.keepAnchor && x) {
      t.anchor = refreshAnchorVias(t.anchor, n, x);
    }
    // another controller's ACK for n whose "ack sent" note came before the report itself
    if (approxUntil == null && (isNew || upgrade) && this._earlyAckNotes.delete(`${t.id}:${n}`)) this._applyForeignAck(t, n);
    // entries sealed for an earlier report, or timed for a grid the app no longer holds, can no longer reach the
    // tag: delete them before a bridge floods them at their time (PROTOCOL.md 4). After the first sync only: while
    // it reads old reports, the anchor is not the current one yet.
    if (isNew && t.pending?.sent?.length && this.firstSyncDone.has(t.id)) {
      const old = obsoleteSent(t.pending.sent, n, gridNsOf(t.anchor));
      if (old.length) {
        t.pending.sent = t.pending.sent.filter((x) => !old.includes(x));
        const dels = cancelEvents(old, t.chain);
        if (dels.length) this._publishDeletions(t, dels);
      }
    }
    this.persist();
    this.emit();
    if (ack) this.publishAck(t, ack).catch(() => {});
    if (isNew && this.firstSyncDone.has(t.id)) this._watchClaims();
    // keep the mailbox ahead of the tag while a command waits
    if (t.pending && (isNew || upgrade) && this.firstSyncDone.has(t.id)) this.publishPending(t).catch(() => {});
    // and the anchors for the next reports (PROTOCOL.md 4.2), whether a command waits or not
    if (isNew && this.firstSyncDone.has(t.id)) this.publishAnchors(t).catch(() => {});
    if (superseded && supAction === 'requeue') this.requeueCommand(t, superseded).catch(() => {});
  }

  /** The tag took the pending command, as the report of `at` shows. */
  _confirmed(t, pend, at) {
    t.lastCommand = { kind: pend.kind, confirmedAt: at };
    if (pend.kind === 'LOST') { t.modeUntil = at + LOST_MIN * 60_000; t.modeIntervalS = 600; }
    else if (pend.kind === 'TRACK') { t.modeUntil = at + (pend.durationMin ?? TRACK_MIN) * 60_000; t.modeIntervalS = pend.intervalS ?? 300; }
    else if (pend.kind === 'NORMAL') { t.modeUntil = null; t.modeIntervalS = null; }
    else if (pend.kind === 'INTERVAL') this._intervalTaken(t, pend);
    // the tag took it: entries for later checks would only flood the mesh for nothing
    const rest = cancelEvents(pend.sent, t.chain);
    t.pending = null;
    this._stopQueue(t.id);
    if (rest.length) this._publishDeletions(t, rest);
  }

  /** A pending command learned from another tab: a report this tab has read may have confirmed it already. */
  _confirmFromHistory(t) {
    const pend = t.pending, fp = pendingFp(pend);
    for (const p of t.positions) {
      addSeen(pend, p.n);
      if (!p.cmdRefused && decide(pend, fp, p.n, false, p.cmdSeq, p.cmdFp) === 'confirmed') { this._confirmed(t, pend, p.receivedAt); return; }
    }
  }

  /**
   * Anchors (PROTOCOL.md 4.2): kind 4244 with empty content, signed by sk_n, naming the tags of the next
   * reports, so a bridge knows the key a report commits to before the report is on air. Only for tags
   * this browser can command; published when missing or past half their lifetime, remembered in t.mbAnchors.
   */
  async publishAnchors(t, nowSec = nowS()) {
    if (!t?.chain?.canCommand || this._anchoring.has(t.id)) return 0;
    this._anchoring.add(t.id);
    try {
      t.mbAnchors = pruneAnchors(t.mbAnchors, t.lastN, nowSec);
      const entries = anchorEntries(t, t.mbAnchors, nowSec);
      if (!entries.length) return 0;
      const evs = entries.map((e) => signEntry(e, t.chain, nowSec));
      const ok = await this.publish(evs);
      if (ok) {
        for (const e of entries) t.mbAnchors[e.n] = Number(e.tags.find((x) => x[0] === 'expiration')[1]);
        this.persist();
      }
      return ok;
    } finally { this._anchoring.delete(t.id); }
  }

  // ---------------------------------------------------------------- the ACK (PROTOCOL.md 3.3, 4.3)

  /** Publish the ACK entries ackPlan() made: one live entry, or timed ones for the next slots. */
  async publishAck(t, plan) {
    const nowSec = nowS();
    const entries = ackEntries(t, plan, nowSec);
    if (!entries.length) return 0;
    const evs = [];
    for (const e of entries) { try { evs.push(signEntry(e, t.chain, nowSec)); } catch { /* no key */ } }
    // known as ours before any bridge can answer for them
    for (const ev of evs) this._ownAckIds.add(ev.id);
    while (this._ownAckIds.size > 200) this._ownAckIds.delete(this._ownAckIds.values().next().value);
    const ok = evs.length ? await this.publish(evs) : 0;
    if (ok) {
      // the attempts for one report add up (sibling copies), a note already in stays
      t.lastAck = recordAck(t.lastAck, plan, evs.map((ev) => ev.id), Date.now());
      this.persist();
    }
    if (ok && !plan.live) {
      (this._timedAcks ??= new Map()).set(t.id, { plan, sent: sentOf(evs), lastAt: Math.max(...entries.map((e) => e.at ?? 0)) });
      if (t.pending) await this.timedAcksWithMore(t); // a command came in while they went out
    }
    return ok;
  }

  /** Timed ACKs without MORE and a command queued after them: delete them and publish them again with MORE. */
  async timedAcksWithMore(t) {
    const set = this._timedAcks?.get(t.id);
    const plan = moreRepublish(set, t, nowS());
    if (!plan) return 0;
    this._timedAcks.delete(t.id);
    const dels = cancelEvents(set.sent, t.chain);
    if (dels.length) await this._publishDeletions(t, dels);
    return this.publishAck(t, plan);
  }

  // ---------------------------------------------------------------- commands

  /** Queue a command: sealed for the next reports (and checks), published to the mailbox signed with sk_n (PROTOCOL.md 4.2). */
  async queueCommand(id, kind, arg = 0, durationMin = 0, opts = {}) {
    const t = this.tag(id);
    if (!t || !t.chain.canCommand || !QUEUE_KINDS.includes(kind)) return { ok: 0, events: 0 };
    const seq = nextSeq(t);
    t.cmdSeq = seq;
    this._stopQueue(t.id);
    // the new command replaces the old one: bridges must not deliver the old one any more (PROTOCOL.md 4)
    const dels = this._endPending(t, 'replaced');
    t.pending = { seq, kind, queuedAtN: t.lastN, body: [...buildCommand(kind, seq, arg, durationMin, opts)].map((b) => b.toString(16).padStart(2, '0')).join(''),
      g: newGroup(), queuedAt: Date.now(), notConfirmed: false, reportsSince: 0, ...(opts.requeued ? { requeued: true } : {}),
      ...(kind === 'TRACK' ? { intervalS: arg > 0 ? arg : 300, durationMin: durationMin > 0 ? durationMin : TRACK_MIN } : {}),
      ...(kind === 'INTERVAL' ? { wakeMin: arg, every: opts.every ?? 1, checkS: opts.checkS ?? CHECK_S_DEFAULT } : {}) };
    // written before the first entry goes out: closing the page now must not forget a command that is on its way
    this.persistNow(); this.emit();
    if (dels.length) this._publishDeletions(t, dels);
    this.publishAnchors(t).catch(() => {});
    this.timedAcksWithMore(t).catch(() => {});
    // a tag on 0.11.x runs an older command after a newer one: the replaced command's deletions go to the relays
    // first, so a bridge that gets the new entries from a relay has the deletions already
    const last = t.positions?.length ? t.positions[t.positions.length - 1] : null;
    if (mayRunOlder(t.firmware, last?.cmdSeq ?? 0, last?.cmdFp ?? 0)) await this._awaitDeletions(t);
    return this.publishPending(t);
  }

  /**
   * Publish the deletions of mailbox entries. Each is kept, also in the stored session, until every relay took it: an
   * entry that stays on one relay can still make a bridge send the command, up to 48 h later. Remembered per tag until
   * the relays answered, too (a 0.11.x tag waits for them).
   */
  _publishDeletions(t, dels) {
    for (const ev of dels) this._dels.delete(ev.tags.find((x) => x[0] === 'e')[1]); // sent once more: owed by every relay again
    this._keepDeletions(dels.map((ev) => ({ ev, exp: Number(ev.tags.find((x) => x[0] === 'expiration')?.[1] ?? 0),
      left: Object.fromEntries(this.relays.map((u) => [u, 0])) })));
    this.persistNow();
    const p = this._sendDeletions(dels, this.relays);
    const m = (this._delWaits ??= new Map());
    const all = [...(m.get(t.id) ?? []), p];
    m.set(t.id, all);
    p.finally(() => { const l = (m.get(t.id) ?? []).filter((x) => x !== p); if (l.length) m.set(t.id, l); else m.delete(t.id); });
    return p;
  }

  /** Take over deletions still to be sent (also those a stored session or another tab holds). */
  _keepDeletions(list) {
    for (const d of list ?? []) {
      const id = d?.ev?.tags?.find((x) => x[0] === 'e')?.[1];
      if (id && !this._dels.has(id)) this._dels.set(id, d);
    }
    // a relay that is gone for good must not make the list grow: the oldest entries expire first
    while (this._dels.size > DELS_MAX) this._dels.delete(this._dels.keys().next().value);
  }

  /**
   * nostr-tools waits for one answer per event and relay: the same deletion sent twice at once would leave the first
   * send waiting for ever, so a second one follows the first.
   */
  _sendDeletions(evs, relays) {
    const idOf = (ev) => ev.tags.find((x) => x[0] === 'e')[1];
    const onAnswer = (ev, url, error) => {
      const id = idOf(ev), d = this._dels.get(id);
      if (!d) return;
      if (error == null) delete d.left[url];
      // a relay that cannot be reached is asked again without end, one that keeps refusing is not
      else if (!error.startsWith('connection failure')) { d.left[url] = (d.left[url] ?? 0) + 1; if (d.left[url] >= DEL_TRIES) delete d.left[url]; }
      if (!Object.keys(d.left).length) this._dels.delete(id);
      this.persist();
    };
    const send = async (list, urls, after) => {
      const keys = list.flatMap((ev) => urls.map((u) => idOf(ev) + ' ' + u));
      const go = () => this.publish(list, urls, onAnswer);
      const p = (after ? after.then(go) : go()).catch(() => 0); // at once when nothing is under way: before any new entry
      for (const k of keys) this._delBusy.set(k, p);
      const ok = await p;
      for (const k of keys) if (this._delBusy.get(k) === p) this._delBusy.delete(k);
      return ok;
    };
    const free = evs.filter((ev) => !relays.some((u) => this._delBusy.has(idOf(ev) + ' ' + u)));
    const jobs = free.length ? [send(free, relays)] : [];
    for (const ev of evs) if (!free.includes(ev)) for (const u of relays) jobs.push(send([ev], [u], this._delBusy.get(idOf(ev) + ' ' + u)));
    return Promise.all(jobs).then((l) => l.reduce((x, y) => x + y, 0));
  }

  /** Deletions some relay has not taken yet go out again to the relays that are connected now, or to all when none is (on connect, and every minute). */
  retryDeletions(nowSec = nowS()) {
    const jobs = new Map(); // url -> events
    const up = this._dels.size ? new Set(this.relayStatus().filter((r) => r.ok).map((r) => r.url)) : null;
    for (const [id, d] of this._dels) {
      // expired with its entry, or only owed to relays the owner took out
      if ((d.exp && d.exp <= nowSec) || !Object.keys(d.left).some((u) => this.relays.includes(u))) { this._dels.delete(id); continue; }
      for (const url of Object.keys(d.left)) if ((up.has(url) || !up.size) && !this._delBusy.has(id + ' ' + url)) jobs.set(url, [...(jobs.get(url) ?? []), d.ev]);
    }
    return Promise.all([...jobs].map(([url, evs]) => this._sendDeletions(evs, [url])));
  }

  /** Wait (at most 15 s) until the relays answered the tag's deletions under way. */
  async _awaitDeletions(t, maxMs = 15_000) {
    const l = this._delWaits?.get(t.id);
    if (!l?.length) return;
    let timer;
    await Promise.race([Promise.all(l), new Promise((r) => { timer = setTimeout(r, maxMs); })]);
    clearTimeout(timer);
  }

  /**
   * Another device's command reached the tag before `old` (PROTOCOL.md 3): queue it once more with the next number,
   * the same command otherwise; the slip says why.
   */
  async requeueCommand(t, old, requeued = true) {
    if (t.pending) return { ok: 0, events: 0 };
    const opts = old.kind === 'INTERVAL' ? { every: old.every, checkS: old.checkS } : {};
    const arg = old.kind === 'TRACK' ? old.intervalS : old.kind === 'INTERVAL' ? old.wakeMin : 0;
    return this.queueCommand(t.id, old.kind, arg ?? 0, old.durationMin ?? 0, { ...opts, ...(requeued ? { requeued: true } : {}) });
  }

  /** "Send again" on a command that may or may not have run (superseded with a report missing): the owner decided. */
  async sendAgain(id) {
    const t = this.tags.find((x) => x.id === id);
    const again = t?.lastExpired?.why === 'superseded_unknown' ? t.lastExpired.again : null;
    if (!t || !again || t.pending) return { ok: 0, events: 0 };
    t.lastExpired = null;
    return this.requeueCommand(t, again, false);
  }

  /**
   * End the pending command without a confirmation (why: cancelled, replaced, expired): remember it for 48 h (a
   * bridge may have sent it before the deletion arrived, see ranAfterEnd) and return the NIP-09 deletions of its
   * entries, for the caller to publish.
   */
  _endPending(t, why, now = Date.now()) {
    const old = t.pending;
    if (!old) return [];
    t.ended = endCommand(t.ended, old, pendingFp(old), why, now);
    t.lastExpired = why === 'expired' ? { kind: old.kind, at: now } : null;
    const dels = cancelEvents(old.sent, t.chain);
    t.pending = null;
    this._stopQueue(t.id);
    return dels;
  }

  /** A command whose lifetime ran out ends (PROTOCOL.md 4): its entries are deleted, the slip says it was not delivered. */
  expireCommands(now = Date.now()) {
    let n = 0;
    for (const t of this.tags) {
      // after the first sync: a confirmation may be among the reports it reads
      if (!t.pending || !pendingExpired(t.pending, now) || !this.firstSyncDone.has(t.id)) continue;
      const dels = this._endPending(t, 'expired', now);
      if (dels.length) this._publishDeletions(t, dels);
      n++;
    }
    if (n) { this.persist(); this.emit(); this._watchClaims(); }
    return n;
  }

  /**
   * Publish the entries of the pending command that are not out yet, one at a time and in order
   * (untimed, then ascending `at`): sign it with sk_n of its report (PROTOCOL.md 4.2), publish it, go on.
   * Resolves after the first entry ({ ok, events }), which is when the UI says the command is on its
   * way; the rest follow in the background. If the tab closes, what is left is simply not published:
   * on the next open, after the first sync, this runs again and publishes what is still useful
   * (checks still ahead, the next report counters). A new report while it runs makes it recompute.
   */
  publishPending(t) {
    const pend = t.pending;
    if (!pend) return Promise.resolve({ ok: 0, events: 0 });
    pend.g ||= newGroup();
    const running = this._queues.get(t.id);
    if (running && running.pend === pend) { running.again = true; return running.first; }
    running?.abort.abort();
    const q = { pend, again: false, abort: new AbortController() };
    let resolveFirst;
    q.first = new Promise((r) => { resolveFirst = r; });
    this._queues.set(t.id, q);
    const live = () => t.pending === pend && !q.abort.signal.aborted;
    (async () => {
      let first = null;
      try {
        do {
          q.again = false;
          const entries = notYetOut(await mailboxEntries(t, pend), pend.sent, nowS());
          for (const entry of entries) {
            if (!live() || q.again) break;
            const now = nowS();
            if (entry.at != null && entry.at <= now + 5) continue; // its check has passed
            let ev;
            try { ev = signEntry(entry, t.chain, now); } catch { continue; }
            if (!live()) return;
            // Subscribe for ephemeral kind 24244 claims before publish(): a fast bridge can claim a
            // late entry while slower relays are still finishing their OK.
            const prevYs = pend.ys;
            pend.ys = [...new Set([...(pend.ys ?? []), ...entry.ys])].slice(-400);
            this._watchClaims();
            // remembered before it goes out: a relay may hold it although its OK never came, and when the command ends
            // meanwhile it has to be deleted like the others. Until an OK came it is published again (notYetOut).
            const rec = { ...sentOf([ev])[0], unsure: true };
            pend.sent = [...(pend.sent ?? []).filter((x) => !x.exp || x.exp > now), rec].slice(-SENT_MAX);
            this.persistNow();
            let left = false; // it may have reached a relay
            const ok = await this.publish([ev], this.relays, (_e, _u, error) => { if (!error?.startsWith('connection failure')) left = true; });
            if (ok) { left = true; delete rec.unsure; }
            // the command ended, or this entry became useless, while it was on its way: a relay may have got the
            // deletion before the entry
            if (left && (t.pending !== pend || !pend.sent.some((x) => x.id === rec.id))) this._publishDeletions(t, cancelEvents([rec], t.chain));
            if (!left) pend.sent = pend.sent.filter((x) => x.id !== rec.id);
            this.persist();
            if (!left && !pend.sentAt) {
              pend.ys = prevYs;
              this._watchClaims();
            }
            if (!first) { first = { ok, events: 1 }; resolveFirst(first); }
            if (!ok) return; // no relay took it: the rest waits for the next report or the next open
          }
        } while (q.again && live());
      } finally {
        if (this._queues.get(t.id) === q) this._queues.delete(t.id);
        if (!first) resolveFirst({ ok: 0, events: 0 });
      }
    })();
    return q.first;
  }

  _stopQueue(id) { this._queues.get(id)?.abort.abort(); this._queues.delete(id); }

  recordKnownBridge(pk) {
    if (pk) this._knownBridges.add(pk);
  }

  /**
   * The keys that count as a bridge: an LT3 announcement (38244), or a receipt (4245) for a report of one of our
   * tags (a bridge that heard it directly; its key may be one the announcement does not show).
   */
  _ensureBridgeSub() {
    if (!this.relays.length) return;
    if (this._bridgeSub) { this._bridgeSub.renew(); return; }
    // LT3: only a bridge that announces ["v", "3"] speaks this wire format
    this._bridgeSub = new LiveSub(this.pool, this.relays, [{ kinds: [38244], since: nowS() - 4 * 3600, limit: 32 }],
      (ev) => { if (ev?.pubkey && isLt3Bridge(ev)) this.recordKnownBridge(ev.pubkey); });
  }

  /**
   * Kind 24244 from bridges, by y: claims for the tags of our pending commands (a bridge is about to transmit, so
   * it is "sent" and can no longer be cancelled), and "ack sent" notes for the copies of each tag's newest report
   * and the next three (PROTOCOL.md 4.3): a note for an ACK that is not ours means another controller re-anchored
   * the tag. Resubscribes only when the set of y changes.
   */
  _watchClaims() {
    // every pending command, also one shown as sent: a later send (after "not confirmed") has its own note
    const cmdYs = this.tags.filter((t) => t.pending).flatMap((t) => t.pending.ys ?? []);
    const reportYs = new Map();
    for (const t of this.tags) {
      if (!(t.lastN >= 0) || !t.chain?.view) continue;
      for (let n = t.lastN; n <= t.lastN + 3; n++) {
        let v;
        try { v = t.chain.view(epoch(n)); } catch { v = null; }
        if (!v) continue;
        for (const j of J_ON_AIR) reportYs.set(bytesToHex(reportTag(v, n, j)), { id: t.id, n });
      }
    }
    this._reportYs = reportYs;
    if (reportYs.size) this._ensureBridgeSub();
    // the entries of a pending command: its "command sent" notes (by e) come under these y or its group's x
    // the command claims last: they are kept when the filter is cut
    const ys = [...new Set([...reportYs.keys(), ...cmdYs])].slice(-250);
    // 'all' mode (audit 3.1): the report tags of every tag in one filter would tell a relay which tags are whose,
    // so every kind 24244 is read and matched here
    const all = this.queryMode === 'all' && reportYs.size > 0;
    const key = all ? '*' : ys.join(',');
    if (key === this._claimKey && this._claimSub) { this._claimSub.renew(); return; }
    this._claimSub?.close(); this._claimSub = null;
    this._claimKey = key;
    if (!ys.length) return;
    const filters = all ? [{ kinds: [24244], since: nowS() - 60 }, { kinds: [4245], since: nowS() - 600 }]
      : [{ kinds: [24244], '#y': ys, since: nowS() - 60 },
        ...(reportYs.size ? [{ kinds: [4245], '#y': [...reportYs.keys()].slice(-250), since: nowS() - 3600 }] : [])];
    this._claimSub = new LiveSub(this.pool, this.relays, filters, (ev) => {
      if (ev?.kind === 4245) { this.onReceipt(ev); return; }
      if (this.markSentFromClaim(ev)) this._watchClaims();
    });
  }

  /** A receipt (kind 4245) for a copy of one of our tags' reports: its author is a bridge (PROTOCOL.md 4.1). */
  onReceipt(ev) {
    const y = ev?.tags?.find((x) => x[0] === 'y')?.[1];
    if (ev?.pubkey && y && this._reportYs?.has(y)) this.recordKnownBridge(ev.pubkey);
  }

  /** Another controller's ACK for report n of tag t (its "ack sent" note): n becomes the candidate (anchorOnForeignAck). */
  _applyForeignAck(t, n) {
    const before = t.anchor ?? emptyAnchor();
    const next = anchorOnForeignAck(before, n);
    if (next === before) return false;
    const iv = intervalMinOf(t);
    const xs = [...new Set((t.positions ?? []).filter((p) => p.n === n && p.x && p.approxUntil == null).map((p) => p.x))].slice(-5);
    for (const g of next.cands ?? []) {
      if (g.n !== n) continue;
      if (g.intervalMin == null && iv > 0) g.intervalMin = iv;
      if (xs.length) g.vias = xs;
    }
    t.anchor = next;
    return true;
  }

  /**
   * A claim for one of our command tags, or an "ack sent" note (PROTOCOL.md 4.3) from a known bridge for a live ACK
   * of a tag's newest report that is not this app's own: n becomes the candidate, whatever this app sent itself.
   * Returns the tag id or null.
   */
  markSentFromClaim(ev) {
    if (ev.tags.some((x) => x[0] === 'ack')) {
      if (!ev.pubkey || !this._knownBridges.has(ev.pubkey)) return null;
      // the note for one of our own entries (by its e): that report is settled, no more sibling entries for it
      for (const t of this.tags) {
        const settled = ackNoteSettles(t.lastAck, ev);
        if (!settled) continue;
        if (settled !== t.lastAck) { t.lastAck = settled; this.persist(); }
        return null;
      }
      if (!foreignAckNote(ev, (id) => this._ownAckIds.has(id) || this.tags.some((t) => ackIds(t.lastAck).includes(id)))) return null;
      const hit = this._reportYs.get(ev.tags.find((x) => x[0] === 'y')?.[1]);
      const t = hit ? this.tag(hit.id) : null;
      if (!t) return null;
      if (hit.n > (t.anchor?.lastN ?? -1)) {
        // the note came before the report: applied when it arrives
        const now = Date.now();
        for (const [k, at] of this._earlyAckNotes) if (now - at > 300_000) this._earlyAckNotes.delete(k);
        this._earlyAckNotes.set(`${t.id}:${hit.n}`, now);
        // F14: a report this app does not have was ACKed: no exact schedule until it (or a later one) arrives
        const hidden = anchorOnForeignAckAhead(t.anchor ?? emptyAnchor(), hit.n);
        if (hidden === t.anchor || !t.anchor) return null;
        t.anchor = hidden;
        this.persist(); this.emit();
        return null;
      }
      if (!this._applyForeignAck(t, hit.n)) return null;
      this.persist(); this.emit();
      return t.id;
    }
    // only a known bridge counts (announcement or receipt, PROTOCOL.md 4.1): random keys are anyone's
    if (!ev.pubkey || !this._knownBridges.has(ev.pubkey)) return null;
    // "command sent" (PROTOCOL.md 4.1): a bridge's radio took the frame of one of our entries, named by its e
    const e = cmdNoteEntry(ev);
    if (e) {
      const t = this.tags.find((x) => x.pending && (x.pending.sent ?? []).some((s) => s.id === e));
      if (!t) return null;
      const p = t.pending;
      const hit = p.sent.find((s) => s.id === e);
      const at = Math.max(ev.created_at * 1000, p.queuedAt);
      // a send after "not confirmed" (a later report) is a new send
      if (p.sentAt && !p.notConfirmed && (p.sentNoteN == null || hit.n == null || hit.n <= p.sentNoteN)) return null;
      p.sentAt = at;
      if (p.notConfirmed) { p.notConfirmed = false; p.reportsSince = 0; }
      if (hit.n != null) p.sentNoteN = hit.n;
      if (hit.at != null) p.sentForGrid = hit.n;
      this.persist(); this.emit();
      return t.id;
    }
    // miss and done notes share kind 24244 and the y: not a command claim; nor is a routed ACK's claim (["a", "1"])
    if (ev.tags.some((x) => ['miss', 'done'].includes(x[0])) || isAckClaim(ev)) return null;
    // a claim: a bridge is about to send it (softer than "sent"; bridges older than the note never say more)
    const claimed = ev.tags.filter((x) => x[0] === 'y').map((x) => x[1]);
    const t = this.tags.find((x) => x.pending && !x.pending.sentAt && (x.pending.ys ?? []).some((y) => claimed.includes(y)));
    if (!t) return null;
    t.pending.claimedAt = Math.max(ev.created_at * 1000, t.pending.queuedAt);
    this.persist(); this.emit();
    return t.id;
  }

  /**
   * Cancel: a NIP-09 kind 5 per mailbox event, signed with that event's key (sk_n), to the same relays. Also after a
   * bridge claimed it (the UI asks first): it may still run, and if a report shows it did, the owner is told.
   */
  async cancelCommand(id) {
    const t = this.tag(id);
    if (!t?.pending) return 0;
    const dels = this._endPending(t, 'cancelled');
    this.persist(); this.emit(); this._watchClaims();
    return dels.length ? this._publishDeletions(t, dels) : 0;
  }

  statusOf(t, now = Date.now()) { return statusOf(t, now); }
}
