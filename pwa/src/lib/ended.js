// Commands that ended without a confirmation (cancelled, replaced, expired), and the mailbox entries a
// pending command no longer needs. PROTOCOL.md 4: delete on replace, on expiry, and the entries for
// reports that are past. A bridge can still send an entry between the app's decision and the deletion's
// arrival, so the app remembers an ended command for 48 h: a report after it that shows the command's
// (cmd_seq, cmd_fp) means the tag carried it out, and the owner is told so. Mirrors the Android app.
import { ttlS } from './mailbox.js';
import { fpSame } from './cmdorder.js';

/** how long an ended command is remembered: the longest lifetime of a mailbox entry */
export const ENDED_KEEP_MS = 48 * 3600_000;
/** how long the "carried out after all" line stays on the tag's page */
export const ENDED_RAN_SHOW_MS = 6 * 3600_000;

/** The pending command's lifetime ran out (Beep 1 h, Track and Normal 12 h, Lost and the interval 48 h). */
export const pendingExpired = (pend, now = Date.now()) => !!pend?.queuedAt && now >= pend.queuedAt + ttlS(pend.kind) * 1000;

/** The list of ended commands with `pend` added (why: cancelled, replaced, expired); older than 48 h dropped. */
export function endCommand(ended, pend, fp, why, now = Date.now()) {
  const keep = (ended ?? []).filter((e) => now - e.at < ENDED_KEEP_MS);
  if (!pend || pend.seq == null || fp == null) return keep;
  return [...keep, { seq: pend.seq, fp, kind: pend.kind, why, at: now, queuedAtN: pend.queuedAtN ?? -1,
    ...(pend.intervalS ? { intervalS: pend.intervalS } : {}), ...(pend.durationMin ? { durationMin: pend.durationMin } : {}) }].slice(-8);
}

/**
 * Report n with the tag's (cmdSeq, cmdFp): the ended command it shows as carried out (a report after the one the
 * command was queued after), and the list without it. The CMD_ACK flag is not needed: the pair is the tag's
 * record of what it last executed, and the app picked a cmd_seq unlike the tag's at queueing time.
 */
export function ranAfterEnd(ended, n, cmdSeq, cmdFp, now = Date.now()) {
  const live = (ended ?? []).filter((e) => now - e.at < ENDED_KEEP_MS);
  const hit = live.find((e) => n > e.queuedAtN && e.seq === cmdSeq && fpSame(e.fp, cmdFp)) ?? null;
  return { hit, rest: hit ? live.filter((e) => e !== hit) : live };
}

/**
 * Entries of the pending command (its `sent` list) that can no longer reach the tag once report n is in: an
 * untimed entry for an earlier report, and a timed entry whose grid (the report that signs it) is no longer one
 * the app holds. The entries for n itself stay: a bridge may be sending one in this report's window right now.
 */
export function obsoleteSent(sent, n, gridNs) {
  return (sent ?? []).filter((x) => (x.at == null ? x.n < n : !gridNs.has(x.n)));
}

/** The grids the app holds (the confirmed anchor and the candidates), by anchor counter and by the counter that
 *  signs their timed entries (viaN after a KEEP_ANCHOR hello). */
export const gridNsOf = (anchor) => new Set([anchor?.a, ...(anchor?.cands ?? [])].filter(Boolean).flatMap((g) => [g.n, g.viaN ?? g.n]));
