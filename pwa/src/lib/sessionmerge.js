// Two tabs of one browser share the stored session (session.js). When one finds that the other has written since,
// it takes in what the other knows: per tag, nothing either tab learned is dropped. Pure functions on the tag
// records of app.js and their stored form (vault.js serializeTag).
import { fpSame, seqNewer } from './cmdorder.js';
import { commandFp24 } from './lt2.js';
import { hexToBytes } from './bytes.js';
import { endCommand } from './ended.js';
import { mergeReport } from './reports.js';
import { SENT_MAX } from './mailbox.js';

const later = (a, b, k) => ((b?.[k] ?? -1) > (a?.[k] ?? -1) ? b : a) ?? null;
const fpOf = (p) => (p?.body ? commandFp24(hexToBytes(p.body)) : null);
const sameCommand = (a, b) => a.seq === b.seq && a.body === b.body;

const guardJson = (x) => JSON.stringify(x.extra?.guard ?? null);

/** Everything the owner sets: from the side that changed it last. The guard's alarm belongs to the guard it is for. */
function mergeSettings(t, s, ahead) {
  const newer = (s.updated ?? 0) > (t.updated ?? 0);
  if (guardJson(t) === guardJson(s) ? ahead : newer) { t.alarm = s.alarm ?? null; t.guardAlerted = !!s.guardAlerted; }
  if (!newer) return;
  for (const k of ['name', 'type', 'mark', 'updated', 'zones', 'intervalMin']) if (s[k] !== undefined) t[k] = s[k];
  t.extra = s.extra ?? {};
}

/**
 * The command state. The newer cmd_seq wins; for the same command a tab that ended it knows more than one that still
 * waits. Returns the pending command that lost (its mailbox entries must be deleted), or null. Also when the other tab
 * ended the same command: it did not know the entries this one published meanwhile.
 */
function mergeCommand(t, s, now) {
  const mine = t.pending, theirs = s.pending;
  let dropped = null, known = false;
  let take = false;
  if (mine && theirs && sameCommand(mine, theirs)) {
    // the same object stays in use: a publish may be running over it
    const sent = new Map([...(theirs.sent ?? []), ...(mine.sent ?? [])].map((x) => [x.id, x]));
    for (const x of theirs.sent ?? []) if (!x.unsure) delete sent.get(x.id).unsure;
    if (sent.size) mine.sent = [...sent.values()].slice(-SENT_MAX);
    mine.ys = [...new Set([...(theirs.ys ?? []), ...(mine.ys ?? [])])].slice(-400);
    mine.seenNs = [...new Set([...(theirs.seenNs ?? []), ...(mine.seenNs ?? [])])].sort((a, b) => a - b);
    if ((theirs.sentAt ?? 0) > (mine.sentAt ?? 0)) Object.assign(mine, { sentAt: theirs.sentAt, sentNoteN: theirs.sentNoteN, sentForGrid: theirs.sentForGrid, notConfirmed: theirs.notConfirmed });
    mine.claimedAt = Math.max(mine.claimedAt ?? 0, theirs.claimedAt ?? 0) || undefined;
  } else {
    const a = t.cmdSeq ?? null, b = s.cmdSeq ?? null;
    if (a === b) take = mine && theirs ? theirs.queuedAt > mine.queuedAt : !!mine && !theirs;
    else take = seqNewer(a, b) !== a;
    dropped = (take ? mine : theirs) ?? null;
    // one command that a tab waits for and the other saw end: how it ended is known already
    known = a === b && !(take ? theirs : mine);
    if (take) { t.pending = theirs ?? null; t.cmdSeq = b; }
  }
  const ended = [...(t.ended ?? [])];
  for (const e of s.ended ?? []) if (!ended.some((x) => x.seq === e.seq && x.queuedAtN === e.queuedAtN && fpSame(x.fp, e.fp))) ended.push(e);
  t.ended = ended.sort((x, y) => x.at - y.at).slice(-8);
  if (dropped && !known) t.ended = endCommand(t.ended, dropped, fpOf(dropped), 'replaced', now);
  t.lastCommand = later(t.lastCommand, s.lastCommand, 'confirmedAt');
  t.endedRan = later(t.endedRan, s.endedRan, 'at');
  if (take || (t.cmdSeq ?? null) === (s.cmdSeq ?? null)) t.lastExpired = take ? s.lastExpired ?? null : later(t.lastExpired, s.lastExpired, 'at');
  return dropped;
}

/**
 * Take the stored record `s` of the same tag into `t`, in place. Keys are the caller's business (a share may carry
 * more rights). Returns the pending command that was dropped, or null.
 */
export function mergeTag(t, s, maxPositions, now = Date.now()) {
  const n0 = t.lastN, hadCommand = t.lastCommand?.confirmedAt ?? 0;
  const ahead = (s.lastN ?? -1) > n0;
  mergeSettings(t, s, ahead);
  if (!s.imported) t.imported = false;
  for (const p of s.positions ?? []) mergeReport(t.positions, p, maxPositions);
  t.lastN = Math.max(t.lastN, s.lastN ?? -1);
  const dropped = mergeCommand(t, s, now);
  // what follows from the newest report: from the tab that read it
  if (ahead) for (const k of ['anchor', 'lastAck', 'inZone', 'leftPlace', 'leftAt', 'counterBackAt']) t[k] = s[k] ?? null;
  if (ahead || ((s.lastN ?? -1) === n0 && (s.lastCommand?.confirmedAt ?? 0) > hadCommand)) { t.modeUntil = s.modeUntil ?? null; t.modeIntervalS = s.modeIntervalS ?? null; }
  for (const [n, exp] of Object.entries(s.mbAnchors ?? {})) t.mbAnchors = { ...(t.mbAnchors ?? {}), [n]: Math.max(exp, t.mbAnchors?.[n] ?? 0) };
  const shares = new Map([...(s.shares ?? []), ...(t.shares ?? [])].map((x) => [x.since, x]));
  t.shares = [...shares.values()].sort((a, b) => a.since - b.since);
  return dropped;
}
