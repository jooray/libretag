// The ACK sender while the web app is open (SPEC.md 3.2 "PWA", PROTOCOL.md 3.3, 4.3): the same ACK entries as
// the Android app. A live entry for a report under 40 s old, else timed entries for the next slots of the
// anchor's grids (2 for the near form). Copy 11 (along a path) needs the path record and the bridge of the last
// routed ACK, which only the Android app follows; the web app leaves it to it. Never a flood.
import { bytesToHex } from './bytes.js';
import { epoch, reportTag } from './lt2.js';
import { HOLD_DEFAULT, J_FLOODS, J_ROUTED, KEEP_ANCHOR_BRIDGE_BUDGET_MS, KEEP_ANCHOR_MAX_AGE_MS, LIVE_ACK_MAX_AGE_MS, ackEntryContent, ackRoute, ackTag, formFor, slotSendAt } from './quietmesh.js';
import { guardOf, reportPeriodMin, sendGrids } from './status.js';

export const ACK_LIVE_TTL_S = 600, ACK_TIMED_TTL_S = 120;

/**
 * KEEP_ANCHOR (PROTOCOL.md 2.6, 3.3, bit 6 of the ACK info; every LT3 tag takes it): confirm the link without moving
 * the tag's anchor, so the schedule stays known. Decided against the anchor AFTER report `pos` was applied. Only for a
 * hello or routed copy with MUST_FLOOD 0 and SCHED_MISMATCH 0, not BOOT or CMD_ACK, in IDLE, with the grid A known and
 * its vias, A younger than 6 h, and A's age + next_in under 20 h.
 */
export function shouldKeepAnchor(t, j, pos, now) {
  if (J_FLOODS.includes(j) || pos?.mustFlood || pos?.schedMismatch || pos?.boot || pos?.cmdAck) return false;
  if ((pos?.mode ?? 'IDLE') !== 'IDLE') return false;
  const a = t?.anchor?.a;
  if (!a || t.anchor.known === false || !(a.vias?.length > 0)) return false;
  const ageMs = now - a.t0;
  if (ageMs < 0 || ageMs >= KEEP_ANCHOR_MAX_AGE_MS) return false;
  const nextInMs = (pos?.nextInS != null ? pos.nextInS : reportPeriodMin(t) * 60) * 1000;
  return ageMs + nextInMs < KEEP_ANCHOR_BRIDGE_BUDGET_MS;
}

/** Refresh the kept anchor's `viaN` and `vias` to the latest KEEP_ANCHOR hello (matching `sk_n`) without moving `n` or `t0` (Audit 2.1 C & D). */
export function refreshAnchorVias(anchor, n, x) {
  const a = anchor?.a;
  if (!a || !x) return anchor;
  const curViaN = a.viaN ?? a.n;
  const nextVias = curViaN === n ? [...new Set([...(a.vias ?? []), x])].slice(-5) : [x];
  return { ...anchor, a: { ...a, vias: nextVias, viaN: n } };
}

/**
 * Is a kind 24244 note (PROTOCOL.md 4.3) an "ack sent" note for a live ACK that is not this app's own? `isOwn(id)`
 * tells whether an entry id is one of this app's ACK entries. A note with ["at"] is for a timed ACK, sent at a slot,
 * which never moves the anchor. A note without ["e"] cannot be shown to be ours, so it counts as foreign.
 */
export function foreignAckNote(ev, isOwn) {
  const tags = ev?.tags ?? [];
  if (!tags.some((x) => x[0] === 'ack') || tags.some((x) => x[0] === 'at')) return false;
  const e = tags.find((x) => x[0] === 'e')?.[1];
  return !(e && isOwn(e));
}

/**
 * What to ACK for a new report opened with an exact time: { n, j, x, form, live, hold, more, keepAnchor }
 * or null (a view share, a copy 11, or a copy that is not a report copy). `now` in ms; the age is the
 * report's radio time.
 */
export function ackPlan(t, pos, now) {
  if (!t.chain?.canCommand || pos.j == null || pos.j < 0 || pos.j === J_ROUTED || ![0, 1, 9, 10].includes(pos.j)) return null;
  const form = formFor(pos.j);
  const live = now - pos.receivedAt < LIVE_ACK_MAX_AGE_MS;
  const hold = guardOf(t) ? 0 : HOLD_DEFAULT;
  const keepAnchor = live && shouldKeepAnchor(t, pos.j, pos, now);
  return { n: pos.n, j: pos.j, x: pos.x ?? null, form, live, hold, more: !!t.pending, keepAnchor };
}

/** The unsigned ACK entries of a plan: { n (whose key signs it), at, ys, tags, content }. */
export function ackEntries(t, plan, nowS) {
  if (!plan || !t.chain?.canCommand) return [];
  const ce = t.chain.cmd(epoch(plan.n));
  if (!ce) return [];
  if (plan.live) {
    const x = plan.x ?? t.positions.findLast?.((p) => p.n === plan.n)?.x;
    if (!x) return [];
    return [{ n: plan.n, at: null, ys: [x], content: ackEntryContent(ce, plan.n, 0, plan.form, plan.hold, plan.more, !!plan.keepAnchor),
      tags: [['v', '3'], ['a', '1'], ['y', x], ['route', ackRoute(plan.form)], ['expiration', String(nowS + ACK_LIVE_TTL_S)]] }];
  }
  // timed: the next slots on every grid, 2 for the near and the 26 B forms, capped at 25 h after anchor (P2.11)
  const out = [];
  for (const g of sendGrids(t, nowS * 1000)) {
    const t0s = Math.floor(g.t0 / 1000);
    const maxAt = t0s + 25 * 3600 - 60;
    let c = 0;
    for (let i = 0; i < g.offsetsS.length && c < 2; i++) {
      const at = slotSendAt(t0s, g.offsetsS[i]);
      if (at <= nowS + 10) continue;
      if (at > maxAt) break;
      const k = i + 1;
      const xa = bytesToHex(ackTag(ce, plan.n, k));
      const signN = g.viaN ?? g.n;
      const posVias = (t.positions ?? []).filter((p) => p.n === signN && p.x).map((p) => p.x);
      const ve = t.chain.view(epoch(signN));
      const vias = g.vias?.length ? g.vias
        : posVias.length ? [...new Set(posVias)].slice(-5)
        : ve ? [bytesToHex(reportTag(ve, signN, 0))] : [];
      if (!vias.length) continue;
      out.push({ n: signN, at, ys: [xa], content: ackEntryContent(ce, plan.n, k, plan.form, plan.hold, plan.more),
        tags: [['v', '3'], ['a', '1'], ['y', xa], ['route', ackRoute(plan.form)], ['at', String(at)], ...vias.map((v) => ['via', v]),
          ['expiration', String(at + ACK_TIMED_TTL_S)]] });
      c++;
    }
  }
  return out;
}

/**
 * A command was queued after timed ACK entries without MORE went out (`set`: { plan, sent, lastAt }): a tag at a
 * listen-only slot closes its receiver right after such an ACK and misses the command 300 ms behind it. Returns
 * the plan to publish again with MORE (after deleting `set.sent`), or null when nothing is left to fix.
 */
export function moreRepublish(set, t, nowS) {
  if (!set || set.plan.live || set.plan.more || !t?.pending || t.lastN !== set.plan.n || !(set.lastAt > nowS + 2)) return null;
  return { ...set.plan, more: true };
}

/**
 * The entry id of a "command sent" note (kind 24244 with ["cmd", "1"|"2"] and ["e", id], PROTOCOL.md 4.1): a bridge's
 * radio took that entry's frame. Null for any other 24244.
 */
export function cmdNoteEntry(ev) {
  const tags = ev?.tags ?? [];
  const form = tags.find((x) => x[0] === 'cmd')?.[1];
  if (form !== '1' && form !== '2') return null;
  return tags.find((x) => x[0] === 'e')?.[1] ?? null;
}

/**
 * A kind 24244 claim for a routed ACK (PROTOCOL.md 4.1, 4.3) carries ["a", "1"] like the ACK entries. Its y is a report
 * copy's x, which the command entries for that report name too: it never means "command sent".
 */
export function isAckClaim(ev) {
  return (ev?.tags ?? []).some((x) => x[0] === 'a' && x[1] === '1');
}

/**
 * Sibling ACKs (finding 1): may this app publish a live ACK entry for copy `x` of report `n` in `form`? Positions and
 * notifications go by n, live ACK attempts by (n, x, form): a copy of an n already ACKed gets its own entry (a live
 * entry names one copy's x, a bridge that heard only a sibling cannot use it) while no "ack sent" note has settled
 * one of n's entries; once one did, no more.
 */
export function siblingAckAllowed(lastAck, n, x, form) {
  if (!lastAck || lastAck.n !== n) return true;
  if (lastAck.noteAt != null || lastAck.settledBy) return false;
  const tries = lastAck.tries ?? (lastAck.x ? [{ x: lastAck.x, form: lastAck.form }] : []);
  return !tries.some((t) => t.x === x && t.form === form);
}

/** The entry ids of an ACK record (live and timed entries of its report). */
export function ackIds(lastAck) {
  return lastAck ? [...new Set([...(lastAck.ids ?? []), ...(lastAck.eventId ? [lastAck.eventId] : [])])] : [];
}

/**
 * The record after ACK entries `ids` of `plan` were published: for the same report the attempts and ids add up and
 * a note already recorded stays; a new report starts a new record.
 */
export function recordAck(lastAck, plan, ids, now) {
  const fresh = { n: plan.n, at: now, hold: plan.hold, form: plan.form, live: plan.live, keepAnchor: !!plan.keepAnchor,
    eventId: ids[0] ?? '', x: plan.x ?? null, ids: [...ids], tries: plan.live && plan.x ? [{ x: plan.x, form: plan.form, id: ids[0] ?? '' }] : [] };
  if (!lastAck || lastAck.n !== plan.n) return fresh;
  const merged = { ids: [...new Set([...ackIds(lastAck), ...ids])],
    tries: [...(lastAck.tries ?? (lastAck.x ? [{ x: lastAck.x, form: lastAck.form, id: lastAck.eventId ?? '' }] : [])), ...fresh.tries] };
  // a live record (or one a note settled) stays; timed entries only add their ids
  if (lastAck.noteAt != null || !plan.live) return { ...lastAck, ...merged };
  return { ...fresh, ...merged, noteAt: lastAck.noteAt, settledBy: lastAck.settledBy };
}

/** PROTOCOL.md 3.4: a routed ACK over at most this many repeaters leaves a path on the tag. */
const PATH_MAX_HOPS = 2;

/**
 * The form an "ack sent" note says the ACK went in: '1' near, '2' routed that left a path on the tag (["hops"] 1 or
 * 2; an older bridge's note without it: 1), null for a routed one over 3 repeaters (evidence only) or a malformed one.
 */
export function ackNoteForm(tags) {
  const form = tags.find((x) => x[0] === 'ack')?.[1];
  if (form === '1') return '1';
  if (form !== '2') return null;
  const h = tags.find((x) => x[0] === 'hops');
  const hops = h ? Number(h[1]) : 1;
  return Number.isInteger(hops) && hops >= 1 && hops <= PATH_MAX_HOPS ? '2' : null;
}

/**
 * An "ack sent" note (kind 24244 with ["ack"]) for one of this app's own entries, matched by its ["e"] to the record
 * (so to its report window, never by the counter alone): the first one sets noteAt and settledBy; every one adds its
 * form to noteForms (F15). Returns the new record, or null when the note does not belong to `lastAck`.
 */
export function ackNoteSettles(lastAck, ev) {
  const tags = ev?.tags ?? [];
  const e = tags.find((x) => x[0] === 'e')?.[1];
  if (!lastAck || !e || !ackIds(lastAck).includes(e)) return null;
  const form = ackNoteForm(tags);
  const forms = lastAck.noteForms ?? [];
  const next = form && !forms.includes(form) ? { ...lastAck, noteForms: [...forms, form] } : lastAck;
  if (lastAck.noteAt != null) return next;
  return { ...next, noteAt: (ev.created_at ?? 0) * 1000, settledBy: e };
}

/**
 * F15: this browser's ACK for the tag's newest report got both a near note and a routed note that left a path. The
 * tag may have missed the near one; the next commands go with route `both`, so a zero-hop send is followed by a
 * flood. The next report (its own link bits) ends it.
 */
export function nearAndRouted(tag) {
  const a = tag?.lastAck;
  if (!a || a.live === false || a.n !== tag.lastN) return false;
  const f = a.noteForms ?? [];
  return f.includes('1') && f.includes('2');
}

/**
 * The live ACK plan for a second copy (copy `j`, tag `x`) of the newest report `n`, or null: only while
 * siblingAckAllowed, only live (a late copy has the timed entries of the first, which name every copy), never copy 11.
 * A sibling carries the KEEP_ANCHOR choice of the first entry of n, so whichever copy's ACK lands, the tag does the same.
 */
export function siblingAckPlan(t, n, j, x, receivedAt, r, now) {
  if (!x || j == null || j === J_ROUTED || ![0, 1, 9, 10].includes(j)) return null;
  if (!siblingAckAllowed(t.lastAck, n, x, formFor(j))) return null;
  const base = [...(t.positions ?? [])].reverse().find((p) => p.n === n) ?? {};
  if (base.approxUntil != null) return null;
  const plan = ackPlan(t, { ...(r ?? {}), ...base, n, j, x, receivedAt }, now);
  if (!plan?.live) return null;
  const prev = t.lastAck?.n === n ? t.lastAck : null;
  return prev ? { ...plan, keepAnchor: !!prev.keepAnchor } : plan;
}
