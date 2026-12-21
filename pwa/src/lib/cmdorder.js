// Command order (PROTOCOL.md 3, tag firmware 0.12.0; docs/vectors/command-order-v1.json). cmd_seq is a serial
// number 1..255 (0 = no command yet); the tag runs only a newer one. Mirrors the Android app (QuietPlan) and
// host/src/libretag/lt2.py.

/** The newer of two cmd_seq values ((a - b) mod 255 in 1..127: a is newer); null and 0 are unknown, a when equal. */
export function seqNewer(a, b) {
  const x = a ? a & 0xff : 0, y = b ? b & 0xff : 0;
  if (!x) return y || null;
  if (!y) return x;
  return (((x - y) % 255) + 255) % 255 <= 127 ? x : y;
}

/** The number of a new command: one after the newer of the tag's (its newest report) and this browser's last; 255 -> 1. */
export const nextSeq = (tagSeq, ownSeq) => ((seqNewer(tagSeq, ownSeq) ?? 0) % 255) + 1;

/** Two 24-bit fingerprints name the same command; when either has bits 8..23 all 0 (a tag on 0.11.x, a record
 *  saved by an older version), only byte 38 counts. */
export function fpSame(a, b) {
  if (!(a >>> 8) || !(b >>> 8)) return (a & 0xff) === (b & 0xff);
  return (a & 0xffffff) === (b & 0xffffff);
}

/**
 * May the tag run an older command after a newer one (firmware up to 0.11.x, one remembered pair)?
 * docs/vectors/command-order-v1.json `old_order`: a report with a command decides by its fingerprint (bits 8..23 all
 * 0: yes); else the firmware version, if known (0.12.0 or later: no); unknown: yes.
 */
export function mayRunOlder(firmware, cmdSeq, cmdFp) {
  if (cmdSeq) return ((cmdFp >>> 8) & 0xffff) === 0;
  const v = String(firmware ?? '').split('.').slice(0, 2);
  if (v.length < 2 || !v.every((x) => /^\d+$/.test(x))) return true;
  return Number(v[0]) === 0 && Number(v[1]) < 12;
}

/** How many report counters after queuedAtN a pending command remembers (pend.seenNs). */
export const SEEN_MAX = 64;

/** Report counter n added to the counters a pending command saw (above its queuedAtN, at most SEEN_MAX). */
export function addSeen(pend, n) {
  if (!pend || !(n > pend.queuedAtN) || n - pend.queuedAtN > SEEN_MAX) return;
  const s = pend.seenNs ?? [];
  if (!s.includes(n)) pend.seenNs = [...s, n].sort((a, b) => a - b);
}

/**
 * What to do with a command report n superseded (docs/vectors/command-order-v1.json `superseded`): 'requeue' only
 * when every counter from queuedAtN + 1 to n - 1 was seen and it was not queued again before (the tag cannot have
 * run it: a report would show its pair); 'unknown' with a gap (its answer may have been lost: it may have run, the
 * owner decides); 'told' when it was queued again once already.
 */
export function supersededAction(queuedAtN, seen, n, requeued) {
  const have = new Set(seen ?? []);
  if (n - queuedAtN > SEEN_MAX) return 'unknown';
  for (let k = queuedAtN + 1; k < n; k++) if (!have.has(k)) return 'unknown';
  return requeued ? 'told' : 'requeue';
}

/**
 * What report n says about a pending command (seq, 24-bit fp, queuedAtN): 'confirmed' when any report above
 * queuedAtN shows its pair (CMD_ACK is not needed), 'superseded' when the newest report above queuedAtN shows the
 * same or a newer cmd_seq with another pair (another device's command ran; a 0.12.0 tag never runs this one),
 * else 'none'.
 */
export function decide(pend, fp, n, newest, cmdSeq, cmdFp) {
  if (!pend || fp == null || !(n > pend.queuedAtN)) return 'none';
  const seq = cmdSeq & 0xff;
  if (seq === (pend.seq & 0xff) && fpSame(cmdFp, fp)) return 'confirmed';
  if (newest && seq && (((seq - (pend.seq & 0xff)) % 255) + 255) % 255 <= 127) return 'superseded';
  return 'none';
}
