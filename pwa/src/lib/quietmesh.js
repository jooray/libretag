// Quiet mesh (LT3, firmware 0.11.0): the ACK, schedule anchors and slots, as the web app needs
// them. Reference: host/src/libretag/quietmesh.py. Checked against docs/vectors/quiet-mesh-v1.json.
// PROTOCOL.md 2.6 (anchor, slots), 3.3 (ACK), 4.3 (ACK entries); SPEC.md 3.2.
import { b64encode, bytesToHex, concatBytes, equalBytes, u16, u32, utf8ToBytes } from './bytes.js';
import { CMD_P_LEN, TAG_LEN, decodeCommand, hm, open, seal } from './lt2.js';

export const J_NEAR = 9, J_WIDE = 10, J_ROUTED = 11;
export const J_FLOODS = [0, 1, 10];
export const HOLD_DEFAULT = 4; // 12 h
export const HOLD_UNIT_S = 3 * 3600;
export const LIVE_ACK_MAX_AGE_MS = 40_000;
/** LT3: the confirmed grid and at most one candidate (the next report's exact anchor_delta resolves it) */
export const MAX_CANDIDATES = 1;
/** LT3: exact receive times of the last 64 reports, so any anchor_delta up to 64 finds its t0 */
export const SEEN_KEEP = 64;
export const MOVE_M = 300;
/** Refresh the anchor at least this often (6 h; short enough to heal drift and stay well under the 25 h bridge window). */
export const KEEP_ANCHOR_MAX_AGE_MS = 6 * 3600_000;
/** Anchor age + next_in must stay below this (20 h) so a 24 h heartbeat cannot push the anchor past the 25 h bridge window. */
export const KEEP_ANCHOR_BRIDGE_BUDGET_MS = 20 * 3600_000;
const ascii = utf8ToBytes;

// ------------------------------------------------------------------ the ACK (PROTOCOL.md 3.3)

/** u32(n) || u16(k), u16(k) also for k = 0 */
const ck = (n, k) => concatBytes(u32(n), u16(k));
export const ackKey = (cmdE, n, k) => hm(cmdE, ascii('LT3-a'), ck(n, k));
export const ackTag = (cmdE, n, k) => hm(cmdE, ascii('LT3-ax'), ck(n, k)).slice(0, TAG_LEN);

/** Pa(n, k) = xa || ct || mac, 13 B. info: hold (0..15, units of 3 h) | MORE 0x10 | ROUTED 0x20 | KEEP_ANCHOR 0x40. */
export function ackSeal(cmdE, n, k, hold = HOLD_DEFAULT, more = false, routed = false, keepAnchor = false) {
  const ka = ackKey(cmdE, n, k), xa = ackTag(cmdE, n, k);
  const info = (hold & 0x0f) | (more ? 0x10 : 0) | (routed ? 0x20 : 0) | (keepAnchor ? 0x40 : 0);
  const ct = Uint8Array.of(info ^ ka[0]);
  return concatBytes(xa, ct, hm(ka.slice(16), xa, ct).slice(0, 8));
}

/** The tag's check of a 13 B Pa (for tests): { hold, more, routed, keepAnchor } or null. */
export function ackOpen13(cmdE, n, k, pa) {
  if (pa.length !== 13 || !equalBytes(pa.slice(0, 4), ackTag(cmdE, n, k))) return null;
  const ka = ackKey(cmdE, n, k);
  if (!equalBytes(hm(ka.slice(16), pa.slice(0, 5)).slice(0, 8), pa.slice(5))) return null;
  const i = pa[4] ^ ka[0];
  if (i & 0x80) return null;
  return { hold: i & 0x0f, more: !!(i & 0x10), routed: !!(i & 0x20), keepAnchor: !!(i & 0x40) };
}

/** ACK entry content (PROTOCOL.md 4.3): 'near' 13 B, 'both' 26 B (near || routed), 'routed' 13 B. */
export function ackEntryContent(cmdE, n, k, form, hold = HOLD_DEFAULT, more = false, keepAnchor = false) {
  const near = ackSeal(cmdE, n, k, hold, more, false, keepAnchor), routed = ackSeal(cmdE, n, k, hold, more, true, keepAnchor);
  return b64encode(form === 'both' ? concatBytes(near, routed) : form === 'routed' ? routed : near);
}

/** The form for copy j: a hello near; a flood both forms (also when moved, 0.14.3); copy 11 routed. */
export const formFor = (j) => (j === J_ROUTED ? 'routed' : J_FLOODS.includes(j) ? 'both' : 'near');
export const ackRoute = (form) => (form === 'near' ? 'near' : 'direct');

/** hold in seconds for a NEAR tag (null for 0: every report has to arrive); never under one period + 5 min. */
export const holdS = (hold, periodS) => (hold === 0 ? null : Math.max(hold * HOLD_UNIT_S, periodS + 300));

// ------------------------------------------------------------------ slots (PROTOCOL.md 2.6)

export const slotKey = (cmdE, nA) => hm(cmdE, ascii('LT3-slot'), u32(nA));
const slotKd = (ks, k) => hm(ks, ascii('LT3-c'), u16(k));
export const slotCommandTag = (ks, k) => hm(ks, ascii('LT3-cx'), u16(k)).slice(0, TAG_LEN);
export const sealSlotCommand = (ks, k, pt) => seal(slotKd(ks, k), slotCommandTag(ks, k), pt);

export async function openSlotCommand(ks, k, pc) {
  if (pc.length !== CMD_P_LEN || !equalBytes(pc.slice(0, TAG_LEN), slotCommandTag(ks, k))) return null;
  const pt = await open(slotKd(ks, k), pc);
  return pt && decodeCommand(pt);
}

export function slotJitter(ks, i, baseS) {
  const span = Math.floor(baseS / 5);
  if (span === 0) return 0;
  const h = hm(ks, ascii('LT3-w'), u16(i));
  return ((h[0] | (h[1] << 8)) % span) - Math.floor(span / 2);
}

/** t_k - t0 (s) for k = 1..count. */
export function slotOffsets(ks, baseS, count) {
  const out = [];
  let t = 0;
  for (let k = 1; k <= count; k++) { t += baseS + slotJitter(ks, k, baseS); out.push(t); }
  return out;
}

export const slotGuardMs = (offsetS) => 2000 + Math.floor(offsetS / 10);
export const slotSendAt = (t0S, offsetS) => t0S + offsetS + 1;

/** fb per send of one try over several grids: only the latest keeps the fallback, except Lost and Track (R3, R35). */
export function pairFallback(times, lostOrTrack) {
  if (lostOrTrack || !times.length) return times.map(() => true);
  const last = Math.max(...times);
  return times.map((t) => t === last);
}

/** Slots for timed command entries: the next 3, then every 3rd, until untilS; LOST every slot for 6 h; at most max. */
export function commandSlots(offsets, fromK, untilS, lost, max = 12) {
  const out = [];
  const start = offsets[fromK - 1];
  if (start == null) return out;
  let i = 0;
  for (let k = fromK; k <= offsets.length; k++) {
    const off = offsets[k - 1];
    if (off > untilS) break;
    if (i < 3 || (lost && off - start < 6 * 3600) || (i - 2) % 3 === 0) out.push(k);
    i++;
    if (out.length >= max) break;
  }
  return out;
}

// ------------------------------------------------------------------ the app's anchor (PROTOCOL.md 2.6, LT3)

/** { a: {n, t0, vias?, viaN?} | null, cands: [{n, t0}] (at most one), lastN, seen: {n: t0}, known } */
export const emptyAnchor = () => ({ a: null, cands: [], lastN: -1, seen: {}, known: true });

const grids = (s) => [...(s.a ? [s.a] : []), ...s.cands];

/**
 * The anchor after report n, copy j, exact time t (ms; approximate reports are not passed in). Pure: returns the new
 * state (quietmesh.AppAnchor.on_report). anchorDelta: the report's exact n - n_a (0 none, 65535 stale).
 * liveAck: the app sent a live ACK WITHOUT KEEP_ANCHOR for this report. schedMismatch: byte 2 bit 7.
 * mustFlood: MUST_FLOOD of a hello or routed copy. The tag moves its anchor to n either way (by the ACK, which never
 * keeps the anchor then, or by its flood, which the app may miss), so n becomes the candidate exactly as after a
 * re-anchoring live ACK (formal model S19).
 */
export function anchorOnReport(s0, n, j, t, anchorDelta = 0, liveAck = false, schedMismatch = false, mustFlood = false) {
  const s = { ...emptyAnchor(), ...s0 };
  const flood = J_FLOODS.includes(j);
  liveAck = liveAck || (mustFlood && !flood);
  if (n < s.lastN) return s; // older than the newest: history only
  if (n === s.lastN) {
    // the tag's t0 is its first flood copy: an A already on n keeps its time (copy 10, copy 1)
    if (flood) return { ...s, a: s.a?.n === n ? s.a : { n, t0: t }, cands: [], known: true };
    if (liveAck && !s.cands.some((c) => c.n === n) && s.a?.n !== n) return { ...s, cands: [{ n, t0: s.seen[n] ?? t }] };
    return s;
  }
  const seen = {};
  for (const [k, v] of Object.entries({ ...s.seen, [n]: t })) if (Number(k) >= n - SEEN_KEEP) seen[k] = v;
  const r = { ...s, seen, lastN: n };
  if (flood) return { ...r, a: { n, t0: t }, cands: [], known: true };
  // a hello or routed copy: the tag says exactly which report its grid is on
  let a = null;
  if (!schedMismatch && anchorDelta > 0 && anchorDelta < 65535) {
    const nA = n - anchorDelta;
    a = grids(s).find((x) => x.n === nA) ?? (seen[nA] != null ? { n: nA, t0: seen[nA] } : null);
  }
  const cands = liveAck && a?.n !== n ? [{ n, t0: t }] : [];
  return { ...r, a, cands, known: a != null };
}

/**
 * Another controller's live ACK for report n (its "ack sent" note, PROTOCOL.md 4.3) when this app's own ACK was not
 * it: the tag re-anchored on n (the note does not say whether KEEP_ANCHOR was set, so it counts as re-anchoring).
 * Only for the newest report n with the anchor not on n yet: n becomes the single candidate with the time of its
 * first copy, seen[n], exactly as a second sighting with liveAck. Report n + 1 resolves it through anchor_delta.
 * Returns s0 itself when nothing changes.
 */
export function anchorOnForeignAck(s0, n) {
  if (!s0 || n !== s0.lastN || s0.a?.n === n || (s0.cands ?? []).some((c) => c.n === n) || s0.seen?.[n] == null) return s0;
  return anchorOnReport(s0, n, J_NEAR, s0.seen[n], 0, true);
}

/**
 * Another controller's "ack sent" note for a report n the app does not have yet (above lastN): the tag moved its
 * anchor to a report this app has not seen, so it shows no exact schedule until that report or a later one arrives
 * (anchorOnReport sets known again). Sends keep using the grids. Returns s0 itself when nothing changes.
 */
export function anchorOnForeignAckAhead(s0, n) {
  if (!s0 || !(n > s0.lastN) || s0.known === false) return s0;
  return { ...s0, known: false };
}

/** A confirmed command settles the grids: the send it answered was on grid nGrid. */
export function anchorOnConfirmed(s, nGrid) {
  const g = grids(s).find((x) => x.n === nGrid);
  return g ? { ...s, a: g, cands: [], known: true } : s;
}

/**
 * May the UI show A as the tag's exact schedule at `now` (ms)? Only while known, with no candidate, and until the
 * report the newest one announced (`nextInS` after its time `lastT`) is overdue by more than half an interval: a
 * flood the app missed entirely may have moved the anchor (formal model S21). Sends may still use the grids.
 * (quietmesh.AppAnchor.claims_schedule)
 */
export function anchorClaimsSchedule(s, lastT, nextInS, intervalS, now) {
  if (!s || s.known === false || !s.a || (s.cands?.length ?? 0) > 0) return false;
  return now <= lastT + (nextInS + Math.floor(intervalS / 2)) * 1000;
}

export const anchorGrids = grids;
export { bytesToHex };
