import { describe, expect, it } from 'vitest';
import { App, isLt3Bridge } from '../src/lib/app.js';
import { makeTag, parseKeyInput } from '../src/lib/keys.js';
import { setLang } from '../src/lib/i18n.js';
import { slip, statusOf } from '../src/lib/status.js';
import { cancelEvents } from '../src/lib/mailbox.js';
import * as L from '../src/lib/lt2.js';

setLang('en');

function appWithTag() {
  const app = new App();
  const { chain, tag } = makeTag(parseKeyInput('00'.repeat(31) + '01'), []);
  const rec = { ...tag, chain, positions: [], lastN: 5, pending: { kind: 'BEEP', seq: 3, queuedAt: 1_000_000, ys: ['aa11bb22', 'cc33dd44'], sent: [] } };
  app.tags.push(rec);
  return { app, rec };
}

describe('bridge announcements (kind 38244)', () => {
  it('only one with ["v", "3"] is an LT3 bridge', () => {
    expect(isLt3Bridge({ tags: [['d', 'x'], ['v', '3'], ['k', '4244']] })).toBe(true);
    expect(isLt3Bridge({ tags: [['d', 'x'], ['k', '4244']] })).toBe(false);
    expect(isLt3Bridge({ tags: [['v', '2']] })).toBe(false);
    expect(isLt3Bridge({})).toBe(false);
  });
});

describe('a bridge claim and its "command sent" note (PROTOCOL.md 4.1)', () => {
  it('a claim alone is "a bridge is sending it"; the note makes it sent; cancelling still deletes it', async () => {
    const { app, rec } = appWithTag();
    rec.pending.body = '01'.repeat(17);
    rec.pending.sent = [{ id: 'entry1', n: 5, ys: ['cc33dd44'] }];
    app.recordKnownBridge('b');
    expect(slip(rec, statusOf(rec), 2_000_000).state).toBe('wait');
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1500, tags: [['y', 'cc33dd44'], ['hops', '1']] })).toBe(rec.id);
    expect(rec.pending.sentAt).toBeUndefined();
    expect(slip(rec, statusOf(rec), 1_600_000)).toMatchObject({ state: 'wait', text: expect.stringContaining('a bridge is sending it') });
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1501, tags: [['y', 'cc33dd44'], ['cmd', '1'], ['e', 'entry1']] })).toBe(rec.id);
    expect(rec.pending.sentAt).toBe(1_501_000);
    expect(slip(rec, statusOf(rec), 2_000_000)).toMatchObject({ state: 'sent' });
    await app.cancelCommand(rec.id);
    expect(rec.pending).toBeNull();
    expect(rec.ended).toHaveLength(1);
    expect(rec.ended[0]).toMatchObject({ seq: 3, kind: 'BEEP', why: 'cancelled' });
  });
  it('a note for another entry, or from a key that is no known bridge, is not "sent"', () => {
    const { app, rec } = appWithTag();
    rec.pending.sent = [{ id: 'entry1', n: 5, ys: ['cc33dd44'] }];
    app.recordKnownBridge('b');
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1501, tags: [['y', 'cc33dd44'], ['cmd', '1'], ['e', 'other']] })).toBeNull();
    expect(app.markSentFromClaim({ pubkey: 'stranger', created_at: 1501, tags: [['y', 'cc33dd44'], ['cmd', '1'], ['e', 'entry1']] })).toBeNull();
    expect(app.markSentFromClaim({ pubkey: 'stranger', created_at: 1500, tags: [['y', 'cc33dd44'], ['hops', '0']] })).toBeNull();
    expect(rec.pending.sentAt).toBeUndefined();
    expect(rec.pending.claimedAt).toBeUndefined();
  });
  it('a receipt for one of our report copies makes its author a known bridge', () => {
    const { app, rec } = appWithTag();
    const y = Array.from(L.reportTag(rec.chain.view(L.epoch(5)), 5, 0), (b) => b.toString(16).padStart(2, '0')).join('');
    app._watchClaims();
    app.onReceipt({ kind: 4245, pubkey: 'r1', tags: [['y', 'ffffffff']] });
    app.onReceipt({ kind: 4245, pubkey: 'r2', tags: [['y', y]] });
    expect(app._knownBridges.has('r1')).toBe(false);
    expect(app._knownBridges.has('r2')).toBe(true);
  });
  it('ignores an "ack sent", miss or done note that shares the y', () => {
    const { app, rec } = appWithTag();
    app.recordKnownBridge('b');
    for (const t of [['ack', '1'], ['miss', 'radio'], ['done', 'cc33dd44']]) {
      expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1500, tags: [['y', 'cc33dd44'], t] })).toBeNull();
    }
    expect(rec.pending.sentAt).toBeUndefined();
    expect(rec.pending.claimedAt).toBeUndefined();
  });
  it('ignores a routed ACK claim (["a", "1"]) that shares the y of a command entry', () => {
    const { app, rec } = appWithTag();
    app.recordKnownBridge('b');
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1500, tags: [['y', 'cc33dd44'], ['hops', '2'], ['a', '1']] })).toBeNull();
    expect(rec.pending.claimedAt).toBeUndefined();
    // the same claim without ["a", "1"] is a command claim
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1500, tags: [['y', 'cc33dd44'], ['hops', '2']] })).toBe(rec.id);
  });
  it('ignores a claim for something that is not ours', () => {
    const { app, rec } = appWithTag();
    app.recordKnownBridge('b');
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1500, tags: [['y', 'ffffffff']] })).toBeNull();
    expect(rec.pending.sentAt).toBeUndefined();
  });
  it('a foreign "ack sent" note makes the newest report the candidate, only from a known bridge', () => {
    const { app, rec } = appWithTag();
    const y = (n, j) => Array.from(L.reportTag(rec.chain.view(L.epoch(n)), n, j), (b) => b.toString(16).padStart(2, '0')).join('');
    rec.anchor = { a: { n: 4, t0: 1_000_000, vias: ['11223344'], intervalMin: 60 }, cands: [], lastN: 5, seen: { 4: 1_000_000, 5: 1_500_000 }, known: true };
    rec.positions = [{ n: 5, j: 9, x: y(5, 9), receivedAt: 1_500_000, anchorDelta: 1 }];
    rec.lastAck = { n: 5, x: y(5, 9), at: 1_500_000, hold: 4, live: true, keepAnchor: true, eventId: 'own_ack_ev' };
    app._watchClaims();
    const note = (pk, e, more = []) => ({ pubkey: pk, created_at: 1501, tags: [['ack', '1'], ['y', y(5, 9)], ['e', e], ...more] });
    // a stranger's note is ignored
    expect(app.markSentFromClaim(note('stranger_pk', 'other_ack_ev'))).toBeNull();
    app.recordKnownBridge('known_bridge_pk');
    // the note for our own KEEP_ANCHOR ACK, and a timed note, change nothing
    expect(app.markSentFromClaim(note('known_bridge_pk', 'own_ack_ev'))).toBeNull();
    expect(app.markSentFromClaim(note('known_bridge_pk', 'other_ack_ev', [['at', '1600']]))).toBeNull();
    expect(rec.anchor.cands).toEqual([]);
    // another controller's ACK: candidate 5 with the time of its first copy and its vias
    expect(app.markSentFromClaim(note('known_bridge_pk', 'other_ack_ev'))).toBe(rec.id);
    expect(rec.anchor.cands).toEqual([{ n: 5, t0: 1_500_000, vias: [y(5, 9)] }]);
    expect(rec.anchor.a.n).toBe(4);
  });
  it('a foreign note also counts when this app did not ACK the report (routed copy)', () => {
    const { app, rec } = appWithTag();
    const y = (n, j) => Array.from(L.reportTag(rec.chain.view(L.epoch(n)), n, j), (b) => b.toString(16).padStart(2, '0')).join('');
    rec.anchor = { a: { n: 4, t0: 1_000_000, vias: [] }, cands: [], lastN: 5, seen: { 4: 1_000_000, 5: 1_500_000 }, known: true };
    rec.positions = [{ n: 5, j: 11, x: y(5, 11), receivedAt: 1_500_000, anchorDelta: 1 }];
    rec.lastAck = null;
    app.recordKnownBridge('b');
    app._watchClaims();
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1501, tags: [['ack', '2'], ['y', y(5, 11)], ['e', 'theirs'], ['via', 'aabbccdd']] })).toBe(rec.id);
    expect(rec.anchor.cands.map((c) => [c.n, c.t0])).toEqual([[5, 1_500_000]]);
    // a note for an older report or a y that is not a report copy of ours: nothing
    const { app: app2, rec: rec2 } = appWithTag();
    rec2.anchor = { a: { n: 4, t0: 1_000_000 }, cands: [], lastN: 5, seen: { 4: 1_000_000, 5: 1_500_000 }, known: true };
    app2.recordKnownBridge('b');
    app2._watchClaims();
    expect(app2.markSentFromClaim({ pubkey: 'b', created_at: 1501, tags: [['ack', '1'], ['y', y(4, 9)], ['e', 'theirs']] })).toBeNull();
    expect(app2.markSentFromClaim({ pubkey: 'b', created_at: 1501, tags: [['ack', '1'], ['y', 'ffffffff'], ['e', 'theirs']] })).toBeNull();
    expect(rec2.anchor.cands).toEqual([]);
  });
  it('a foreign note that comes before its report is applied when the report arrives', () => {
    const { app, rec } = appWithTag();
    const y = (n, j) => Array.from(L.reportTag(rec.chain.view(L.epoch(n)), n, j), (b) => b.toString(16).padStart(2, '0')).join('');
    rec.anchor = { a: { n: 4, t0: 1_000_000 }, cands: [], lastN: 5, seen: { 4: 1_000_000, 5: 1_500_000 }, known: true };
    app.recordKnownBridge('b');
    app._watchClaims();
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: 1501, tags: [['ack', '1'], ['y', y(6, 9)], ['e', 'theirs']] })).toBeNull();
    expect(app._earlyAckNotes.has(`${rec.id}:6`)).toBe(true);
    // F14: a report this app does not have was ACKed: no exact schedule until it arrives
    expect(rec.anchor.known).toBe(false);
    expect(rec.anchor.a.n).toBe(4);
  });
  it('cancelling a waiting command clears it and nothing needs the relays when no event was sent', async () => {
    const { app, rec } = appWithTag();
    expect(cancelEvents([])).toEqual([]);
    await app.cancelCommand(rec.id);
    expect(rec.pending).toBeNull();
  });
});

describe('a shared tag stays out of the owner backup', () => {
  it('is marked imported, has no K0, and is not in the backup payload', () => {
    const app = new App();
    const ve = '11'.repeat(32);
    const [sh] = app.addFromParsed(parseKeyInput(`libretag://share?v=1&name=Bike&type=thing&mark=red-diag&e=2&ve=${ve}`));
    expect(sh.imported).toBe(true);
    expect(sh.k0).toBeUndefined();
    expect(sh.share.ve).toBe(ve);
    expect(app._localPayload().tags).toEqual([]);
  });
});

describe('publishing a command entry by entry', () => {
  const setup = () => {
    const { app, rec } = appWithTag();
    rec.pending = null;
    rec.positions = [{ n: 5, receivedAt: Date.now() - 60_000, mode: 'IDLE', cmdAck: false, cmdSeq: 0, quiet: false, checks: false, nextInS: 3600, hasFix: false }];
    const published = [];
    let gate = null;
    app.pool = { publish: (_r, ev) => [(gate ?? Promise.resolve()).then(() => { published.push(ev); return 'ok'; })], subscribeMany: () => ({ close() {} }),
      querySync: async () => [], listConnectionStatus: () => new Map(), close() {} };
    return { app, rec, published, hold: () => { let open; gate = new Promise((r) => { open = r; }); return () => { gate = null; open(); }; } };
  };
  const settle = async (app, id) => { for (let i = 0; i < 200 && app._queues.has(id); i++) await new Promise((r) => setTimeout(r, 5)); };

  const commands = (published) => published.filter((e) => e.kind === 4244 && e.content !== '');
  const anchors = (published) => published.filter((e) => e.kind === 4244 && e.content === '');
  const pkOf = (rec, n) => L.mailboxPk(rec.chain.cmd(L.epoch(n)), n);

  it('answers after the first entry, then publishes the rest, one group tag, signed by sk_n, no work', async () => {
    const { app, rec, published } = setup();
    const r = await app.queueCommand(rec.id, 'BEEP');
    expect(r).toEqual({ ok: 1, events: 1 });
    await settle(app, rec.id);
    await new Promise((r2) => setTimeout(r2, 20));
    // report 5 came 60 s ago: too late for a late entry (P6, 40 s), so the next ten counters
    const cmds = commands(published);
    expect(cmds).toHaveLength(10);
    const ns = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15];
    cmds.forEach((e, i) => {
      expect(e.pubkey).toBe(pkOf(rec, ns[i]));
      expect(e.tags).toContainEqual(['v', '3']);
      expect(e.tags.some((t) => t[0] === 'nonce')).toBe(false);
    });
    const gs = new Set(cmds.map((e) => e.tags.find((t) => t[0] === 'g')[1]));
    expect(gs.size).toBe(1);
    expect([...gs][0]).toBe(rec.pending.g);
    expect(rec.pending.sent).toHaveLength(10);
    expect(rec.pending.sent.every((x) => !('sk' in x) && Number.isInteger(x.n))).toBe(true);
    // anchors for 6..21, the reboot checkpoint 32 (16 is among them) and the next epoch's first counter (64)
    const want = [...Array(16).keys()].map((i) => 6 + i).concat([32, 64]);
    const an = anchors(published);
    expect(an.map((e) => e.pubkey).sort()).toEqual(want.map((n) => pkOf(rec, n)).sort());
    expect(Object.keys(rec.mbAnchors).map(Number).sort((a, b) => a - b)).toEqual(want);
  });
  it('anchors are not published again while they live, and a view share publishes none', async () => {
    const { app, rec, published } = setup();
    rec.pending = null;
    expect(await app.publishAnchors(rec)).toBeGreaterThan(0);
    const n = published.length;
    expect(await app.publishAnchors(rec)).toBe(0);
    expect(published).toHaveLength(n);
    const share = { ...rec, id: 'v', chain: L.KeyChain.fromShare(0, rec.chain.view(0)), mbAnchors: {} };
    expect(await app.publishAnchors(share)).toBe(0);
  });
  it('resuming (next open) publishes only what is not out yet', async () => {
    const { app, rec, published } = setup();
    await app.queueCommand(rec.id, 'BEEP');
    await settle(app, rec.id);
    published.length = 0;
    rec.lastN = 6; // one report later: one more counter ahead
    await app.publishPending(rec);
    await settle(app, rec.id);
    expect(commands(published)).toHaveLength(1);
    expect(commands(published)[0].tags.find((t) => t[0] === 'g')[1]).toBe(rec.pending.g);
  });
  it('cancelling stops the queue: nothing more goes out', async () => {
    const { app, rec, published, hold } = setup();
    const release = hold();
    const first = app.queueCommand(rec.id, 'BEEP');
    await new Promise((r) => setTimeout(r, 50));
    release();
    await first;
    await app.cancelCommand(rec.id);
    const n = published.filter((e) => e.kind === 4244).length;
    await new Promise((r) => setTimeout(r, 100));
    expect(published.filter((e) => e.kind === 4244).length).toBe(n);
    expect(app._queues.has(rec.id)).toBe(false);
  });
});

describe('sibling ACKs (finding 1)', () => {
  it('copy 0 ACKed, then copy 10 with another x: a second live entry; after a note, no third', async () => {
    const app = new App();
    const { chain, tag } = makeTag(parseKeyInput('00'.repeat(31) + '01'), []);
    const hx = (b) => Array.from(b, (v) => v.toString(16).padStart(2, '0')).join('');
    const y = (n, j) => hx(L.reportTag(chain.view(L.epoch(n)), n, j));
    const now = Date.now();
    const rec = { ...tag, chain, positions: [{ n: 5, j: 0, x: y(5, 0), receivedAt: now - 15_000, mode: 'IDLE' }], lastN: 5, intervalMin: 60, extra: {},
      anchor: { a: { n: 5, t0: now - 15_000, vias: [y(5, 0)] }, cands: [], lastN: 5, seen: { 5: now - 15_000 }, known: true } };
    app.tags.push(rec);
    app.firstSyncDone.add(rec.id);
    const published = [];
    app.publish = async (evs) => { published.push(...evs); return 1; };
    app.persist = () => {};
    // the first copy's live ACK
    await app.publishAck(rec, { n: 5, j: 0, x: y(5, 0), form: 'both', live: true, hold: 4, more: false, keepAnchor: false });
    expect(published).toHaveLength(1);
    const e0 = published[0].id;
    // copy 10 arrives (another x): its own entry
    await app._onSecondCopy(rec, 5, 10, now - 3000, { anchorDelta: 0 }, y(5, 10));
    await new Promise((r) => setTimeout(r, 0));
    expect(published).toHaveLength(2);
    expect(published[1].tags).toContainEqual(['y', y(5, 10)]);
    expect(rec.lastAck.ids).toEqual([e0, published[1].id]);
    // the same copy again: nothing
    await app._onSecondCopy(rec, 5, 10, now - 2000, { anchorDelta: 0 }, y(5, 10));
    await new Promise((r) => setTimeout(r, 0));
    expect(published).toHaveLength(2);
    // a known bridge's "ack sent" note for the first entry settles report 5
    app.recordKnownBridge('b');
    expect(app.markSentFromClaim({ pubkey: 'b', created_at: Math.floor(now / 1000), tags: [['y', y(5, 0)], ['ack', '2'], ['e', e0], ['hops', '3']] })).toBeNull();
    expect(rec.lastAck.settledBy).toBe(e0);
    // copy 9 after it: no third entry
    await app._onSecondCopy(rec, 5, 9, now - 1000, { anchorDelta: 0 }, y(5, 9));
    await new Promise((r) => setTimeout(r, 0));
    expect(published).toHaveLength(2);
  });
});
