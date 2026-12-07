// The ACK sender while the web app is open (SPEC.md 3.2 "PWA", PROTOCOL.md 3.3, 4.3): the same ACK entries as
// the Android app. A live entry for a report under 40 s old, else timed entries for the next slots of the
// anchor's grids (2 for the near form). Copy 11 (along a path) needs the path record and the bridge of the last
// routed ACK, which only the Android app follows; the web app leaves it to it. Never a flood.
import { bytesToHex } from './bytes.js';
import { epoch, reportTag } from './lt2.js';
import { distanceM } from './geo.js';
import { HOLD_DEFAULT, J_FLOODS, J_ROUTED, KEEP_ANCHOR_MAX_AGE_MS, LIVE_ACK_MAX_AGE_MS, MOVE_M, ackEntryContent, ackRoute, ackTag, formFor, holdS, slotSendAt, supportsKeepAnchor } from './quietmesh.js';
import { guardOf, sendGrids } from './status.js';

export const ACK_LIVE_TTL_S = 600, ACK_TIMED_TTL_S = 120;

/** The tag stands where it stood: a fix in both reports within max(300 m, 3 x accuracy), and no BOOT. */
export function still(prev, cur) {
  if (!prev || !cur || cur.boot || !cur.hasFix || !prev.hasFix) return false;
  return distanceM(prev.lat, prev.lon, cur.lat, cur.lon) <= Math.max(MOVE_M, 3 * Math.max(prev.haccM ?? 0, cur.haccM ?? 0));
}

/** A heartbeat (24 h) or the hold flood fell due between two reports `gapMs` apart. */
export function dueInGap(gapMs, holdUnits, periodS) {
  if (gapMs >= 24 * 3600_000) return true;
  const h = holdS(holdUnits, periodS);
  return h == null ? gapMs > periodS * 1000 : gapMs >= h * 1000;
}

/**
 * 0.10.7 KEEP_ANCHOR (PROTOCOL.md 3.3, bit 6 of ACK info): keep the tag's current anchor instead of
 * moving it on a routine hello, so the schedule stays uniquely known. Only sent when firmware >= 0.10.7,
 * copy is not a flood, anchor is uniquely confirmed with a valid `via` and younger than 12 h, hold > 0,
 * and the tag did not reboot or move.
 */
export function shouldKeepAnchor(t, j, pos, prev, now, hold) {
  if (!supportsKeepAnchor(t?.extra?.fw)) return false;
  if (J_FLOODS.includes(j) || hold <= 0 || pos?.boot) return false;
  if (prev && prev.hasFix && pos?.hasFix && !still(prev, pos)) return false;
  const a = t?.anchor?.a;
  if (!a || t.anchor.known === false || (t.anchor.cands?.length ?? 0) > 0 || !(a.vias?.length > 0)) return false;
  return now - a.t0 >= 0 && now - a.t0 < KEEP_ANCHOR_MAX_AGE_MS;
}

/**
 * What to ACK for a new report opened with an exact time: { n, j, x, form, live, hold, more, keepAnchor }
 * or null (a view share, a copy 11, or a copy that is not a report copy). `now` in ms; the age is the
 * report's radio time.
 */
export function ackPlan(t, prev, pos, now) {
  if (!t.chain?.canCommand || pos.j == null || pos.j < 0 || pos.j === J_ROUTED || ![0, 1, 9, 10].includes(pos.j)) return null;
  const form = formFor(pos.j);
  const live = now - pos.receivedAt < LIVE_ACK_MAX_AGE_MS;
  const hold = guardOf(t) ? 0 : HOLD_DEFAULT;
  const keepAnchor = live && shouldKeepAnchor(t, pos.j, pos, prev, now, hold);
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
      tags: [['v', '2'], ['a', '1'], ['y', x], ['route', ackRoute(plan.form)], ['expiration', String(nowS + ACK_LIVE_TTL_S)]] }];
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
      const posVias = (t.positions ?? []).filter((p) => p.n === g.n && p.x).map((p) => p.x);
      const ve = t.chain.view(epoch(g.n));
      const vias = g.vias?.length ? g.vias
        : posVias.length ? [...new Set(posVias)].slice(-5)
        : ve ? [bytesToHex(reportTag(ve, g.n, 0))] : [];
      if (!vias.length) continue;
      out.push({ n: g.n, at, ys: [xa], content: ackEntryContent(ce, plan.n, k, plan.form, plan.hold, plan.more),
        tags: [['v', '2'], ['a', '1'], ['y', xa], ['route', ackRoute(plan.form)], ['at', String(at)], ...vias.map((v) => ['via', v]),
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
