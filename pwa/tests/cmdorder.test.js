import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { addSeen, decide, fpSame, mayRunOlder, nextSeq, seqNewer, supersededAction } from '../src/lib/cmdorder.js';
import { hexToBytes } from '../src/lib/bytes.js';
import { commandFp, commandFp24 } from '../src/lib/lt2.js';
import { buildCommand } from '../src/lib/mailbox.js';

// docs/vectors/command-order-v1.json: shared with the firmware, the Python reference and the Android app
const V = JSON.parse(readFileSync(new URL('../../docs/vectors/command-order-v1.json', import.meta.url)));

// the tag's rules: 0.12.0 (order) and 0.11.x (one pair), to model a new app against either
function order(lastSeq, lastFp, seq, fp) {
  if (seq === 0) return 'stale';
  if (!lastSeq) return 'new';
  const d = (((seq - lastSeq) % 255) + 255) % 255;
  if (d === 0) return fpSame(fp, lastFp) ? 'repeat' : 'stale';
  return d <= 127 ? 'new' : 'stale';
}
const oldOrder = (lastSeq, lastFp, seq, fp) => (lastSeq && seq === lastSeq && (fp & 0xff) === (lastFp & 0xff) ? 'repeat' : 'new');

describe('command order vectors', () => {
  for (const c of V.order) {
    it(`tag rule: ${c.name}`, () => {
      expect(order(c.last_seq, c.last_fp, c.seq, c.fp)).toBe(c.result);
      expect(oldOrder(c.last_seq, c.last_fp, c.seq, c.fp)).toBe(c.old_firmware);
    });
  }
  for (const c of V.next_seq) it(`next_seq: ${c.name}`, () => expect(nextSeq(c.tag_seq, c.own_seq)).toBe(c.seq));
  for (const c of V.old_order) it(`old_order: ${c.name}`, () => expect(mayRunOlder(c.firmware, c.cmd_seq, c.cmd_fp)).toBe(c.result));
  for (const c of V.superseded) {
    it(`superseded: ${c.name}`, () => {
      expect(supersededAction(c.queued_at_n, c.seen, c.n, c.requeued)).toBe(c.result);
      const pend = { queuedAtN: c.queued_at_n };
      for (const n of c.seen) addSeen(pend, n);
      expect(supersededAction(c.queued_at_n, pend.seenNs, c.n, c.requeued)).toBe(c.result);
    });
  }
  for (const c of V.app) {
    it(`app: ${c.name}`, () => {
      const r = c.report;
      const fp = r.cmd_fp | (r.cmd_fp_ext[0] << 8) | (r.cmd_fp_ext[1] << 16);
      expect(decide({ seq: c.pending.seq, queuedAtN: c.pending.queued_at_n }, c.pending.fp, r.n, r.newest, r.cmd_seq, fp)).toBe(c.result);
    });
  }
  for (const f of V.fingerprints) {
    it(`fingerprint ${f.pt.slice(0, 8)}`, () => {
      const pt = hexToBytes(f.pt);
      expect(commandFp24(pt)).toBe(f.fp);
      expect(commandFp(pt)).toBe(f.byte38);
    });
  }
  it('newer', () => { expect(seqNewer(2, 250)).toBe(2); expect(seqNewer(null, 0)).toBe(null); });
});

describe('a new app against a tag on 0.11.x', () => {
  it('every command runs and is confirmed by byte 38 alone, CMD_ACK or not', () => {
    let tagSeq = 200, tagFp = 7, own = 0;
    for (let i = 0; i < 300; i++) {
      const seq = nextSeq(tagSeq, own);
      own = seq;
      const body = buildCommand(i % 2 ? 'BEEP' : 'TRACK', seq);
      const fp = commandFp24(body);
      expect(oldOrder(tagSeq, tagFp, seq, fp)).toBe('new');
      tagSeq = seq; tagFp = fp & 0xff; // the old tag reports byte 38 only
      expect(decide({ seq, queuedAtN: 10 + i }, fp, 11 + i, true, tagSeq, tagFp)).toBe('confirmed');
    }
  });
});
