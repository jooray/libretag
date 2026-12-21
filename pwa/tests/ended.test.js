import { describe, expect, it } from 'vitest';
import { App } from '../src/lib/app.js';
import { setLang } from '../src/lib/i18n.js';
import { makeTag, parseKeyInput } from '../src/lib/keys.js';
import { ENDED_KEEP_MS, endCommand, gridNsOf, obsoleteSent, pendingExpired, ranAfterEnd } from '../src/lib/ended.js';
import { slip, statusOf, endedRanNote } from '../src/lib/status.js';
import { commandFp } from '../src/lib/lt2.js';
import { buildCommand } from '../src/lib/mailbox.js';

setLang('en');
const hex = (b) => Array.from(b, (v) => v.toString(16).padStart(2, '0')).join('');

function setup() {
  const app = new App();
  const { chain, tag } = makeTag(parseKeyInput('00'.repeat(31) + '01'), []);
  const rec = { ...tag, chain, lastN: 5, intervalMin: 60, extra: {},
    positions: [{ n: 5, receivedAt: Date.now() - 60_000, mode: 'IDLE', cmdAck: false, cmdSeq: 0, quiet: false, checks: false, nextInS: 3600, hasFix: false }] };
  app.tags.push(rec);
  app.firstSyncDone.add(rec.id);
  const published = [];
  app.publish = async (evs) => { published.push(...evs); return 1; };
  app.persist = () => {};
  return { app, rec, published };
}
const settle = async (app, id) => { for (let i = 0; i < 200 && app._queues.has(id); i++) await new Promise((r) => setTimeout(r, 5)); };
const deletions = (published) => published.filter((e) => e.kind === 5);
const rep = (o) => ({ hasFix: false, battery: 70, mode: 'IDLE', cmdAck: false, cmdSeq: 0, cmdFp: 0, lowBatt: false, nbTotal: 0, neighbours: [],
  quiet: false, quietReason: null, checks: false, nextInS: 3600, ...o });

describe('ended commands (pure rules)', () => {
  const pend = { seq: 7, kind: 'LOST', queuedAtN: 10 };
  it('remembers an ended command for 48 h, at most 8', () => {
    let e = endCommand([], pend, 0x42, 'cancelled', 1_000);
    expect(e).toEqual([{ seq: 7, fp: 0x42, kind: 'LOST', why: 'cancelled', at: 1_000, queuedAtN: 10 }]);
    e = endCommand(e, { ...pend, seq: 8 }, 1, 'replaced', 1_000 + ENDED_KEEP_MS);
    expect(e.map((x) => x.seq)).toEqual([8]);
    for (let i = 0; i < 12; i++) e = endCommand(e, { ...pend, seq: 20 + i }, 1, 'replaced', 2_000 + ENDED_KEEP_MS);
    expect(e).toHaveLength(8);
  });
  it('a later report with the pair shows it ran; the CMD_ACK flag is not needed', () => {
    const e = endCommand([], pend, 0x42, 'cancelled', 1_000);
    expect(ranAfterEnd(e, 10, 7, 0x42, 2_000).hit).toBeNull();      // the report it was queued after
    expect(ranAfterEnd(e, 11, 7, 0x41, 2_000).hit).toBeNull();      // another cmd_fp
    expect(ranAfterEnd(e, 11, 6, 0x42, 2_000).hit).toBeNull();      // another cmd_seq
    const r = ranAfterEnd(e, 11, 7, 0x42, 2_000);
    expect(r.hit).toMatchObject({ seq: 7, why: 'cancelled' });
    expect(r.rest).toEqual([]);
    expect(ranAfterEnd(e, 11, 7, 0x42, 1_000 + ENDED_KEEP_MS).hit).toBeNull(); // forgotten after 48 h
  });
  it('expiry follows the command lifetime', () => {
    expect(pendingExpired({ kind: 'BEEP', queuedAt: 1 }, 3_600_000)).toBe(false);
    expect(pendingExpired({ kind: 'BEEP', queuedAt: 1 }, 3_600_001)).toBe(true);
    expect(pendingExpired({ kind: 'LOST', queuedAt: 1 }, 47 * 3_600_000)).toBe(false);
  });
  it('obsolete: untimed entries for earlier reports, timed ones of a grid the app no longer holds', () => {
    const sent = [{ id: 'u4', n: 4 }, { id: 'u5', n: 5 }, { id: 'u6', n: 6 }, { id: 'tA', n: 3, at: 100 }, { id: 'tB', n: 2, at: 100 }, { id: 'tV', n: 9, at: 100 }];
    const grids = gridNsOf({ a: { n: 3, t0: 0 }, cands: [{ n: 8, t0: 0, viaN: 9 }] });
    expect(obsoleteSent(sent, 5, grids).map((x) => x.id)).toEqual(['u4', 'tB']);
  });
});

describe('replace, cancel and expiry delete the entries (F3)', () => {
  it('a replace deletes every published entry of the old command and remembers it', async () => {
    const { app, rec, published } = setup();
    await app.queueCommand(rec.id, 'BEEP');
    await settle(app, rec.id);
    const old = rec.pending;
    const oldIds = old.sent.map((x) => x.id);
    expect(oldIds.length).toBeGreaterThan(0);
    published.length = 0;
    await app.queueCommand(rec.id, 'LOST');
    await settle(app, rec.id);
    const deleted = deletions(published).map((e) => e.tags.find((t) => t[0] === 'e')[1]);
    expect(deleted.sort()).toEqual(oldIds.sort());
    expect(rec.pending.kind).toBe('LOST');
    expect(rec.ended).toEqual([expect.objectContaining({ seq: old.seq, kind: 'BEEP', why: 'replaced' })]);
  });
  it('a command past its lifetime ends after the first sync, its entries deleted, the slip says not delivered', async () => {
    const { app, rec, published } = setup();
    await app.queueCommand(rec.id, 'BEEP');
    await settle(app, rec.id);
    const n = rec.pending.sent.length;
    published.length = 0;
    app.firstSyncDone.delete(rec.id);
    const later = rec.pending.queuedAt + 3_600_000;
    expect(app.expireCommands(later)).toBe(0); // not before the first sync
    app.firstSyncDone.add(rec.id);
    expect(app.expireCommands(later)).toBe(1);
    expect(rec.pending).toBeNull();
    // entries expire with the command, so only those still alive at `later` need a deletion (none here: real time)
    expect(deletions(published).length).toBeLessThanOrEqual(n);
    expect(rec.ended[0]).toMatchObject({ why: 'expired' });
    expect(slip(rec, statusOf(rec, later), later)).toMatchObject({ state: 'fail', text: 'Beep · not delivered. The tag did not confirm it in time.' });
  });
  it('a newer report deletes the entries for the reports that passed, and keeps the one for itself', async () => {
    const { app, rec, published } = setup();
    await app.queueCommand(rec.id, 'BEEP');
    await settle(app, rec.id);
    const byN = Object.fromEntries(rec.pending.sent.filter((x) => x.at == null).map((x) => [x.n, x.id]));
    published.length = 0;
    await app._addReport(rec, 8, rep({}), Date.now());
    const deleted = deletions(published).map((e) => e.tags.find((t) => t[0] === 'e')[1]);
    expect(deleted.sort()).toEqual([byN[6], byN[7]].sort());
    expect(rec.pending.sent.some((x) => x.id === byN[8])).toBe(true);
    expect(rec.pending.sent.some((x) => x.id === byN[6])).toBe(false);
  });
});

describe('a command that ran after it ended is told (F7)', () => {
  it('cancelled Lost, then a report shows its pair: the slip says it was carried out, and Lost counts from the report', async () => {
    const { app, rec } = setup();
    await app.queueCommand(rec.id, 'LOST');
    await settle(app, rec.id);
    const { seq } = rec.pending;
    const fp = commandFp(buildCommand('LOST', seq));
    await app.cancelCommand(rec.id);
    expect(rec.ended).toHaveLength(1);
    const at = Date.now();
    await app._addReport(rec, 6, rep({ mode: 'LOST', cmdSeq: seq, cmdFp: fp }), at);
    expect(rec.ended).toEqual([]);
    expect(rec.endedRan).toMatchObject({ kind: 'LOST', why: 'cancelled', n: 6 });
    expect(rec.modeUntil).toBe(at + 1440 * 60_000);
    expect(slip(rec, statusOf(rec, at), at).text).toMatch(/^Lost · carried out .*You had cancelled it/);
  });
  it('a replaced command that ran shows a line next to the new command', async () => {
    const { app, rec } = setup();
    await app.queueCommand(rec.id, 'BEEP');
    await settle(app, rec.id);
    const { seq } = rec.pending;
    await app.queueCommand(rec.id, 'NORMAL');
    await settle(app, rec.id);
    const at = Date.now();
    await app._addReport(rec, 6, rep({ cmdAck: true, cmdSeq: seq, cmdFp: commandFp(buildCommand('BEEP', seq)) }), at);
    expect(rec.pending.kind).toBe('NORMAL');
    expect(endedRanNote(rec, at)).toMatch(/You had replaced it/);
  });
  it('a report with an unrelated pair tells nothing', async () => {
    const { app, rec } = setup();
    await app.queueCommand(rec.id, 'BEEP');
    await settle(app, rec.id);
    const { seq } = rec.pending;
    await app.cancelCommand(rec.id);
    await app._addReport(rec, 6, rep({ cmdSeq: (seq % 255) + 1, cmdFp: hex([1]).length }), Date.now());
    expect(rec.endedRan ?? null).toBeNull();
    expect(rec.ended).toHaveLength(1);
  });
});
