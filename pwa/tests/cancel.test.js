// A command that ended (cancelled, replaced, expired) must leave the relays: an entry left on one can make a bridge
// send the command up to 48 h later (PROTOCOL.md 4).
import 'fake-indexeddb/auto';
import { afterEach, describe, expect, it } from 'vitest';
import { App } from '../src/lib/app.js';
import { makeTag, parseKeyInput } from '../src/lib/keys.js';
import { notYetOut } from '../src/lib/mailbox.js';
import { clearSession } from '../src/lib/session.js';
import { until } from './helpers.js';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
afterEach(() => clearSession());

/** Relays that store an event at once and answer OK after `okMs`; a relay in `down` cannot be reached. */
function relays(...urls) {
  const net = { urls, down: new Set(), okMs: 5, mute: false, store: new Map(urls.map((u) => [u, []])) };
  net.pool = {
    publish: (rs, ev) => rs.map((u) => new Promise((res, rej) => {
      if (net.down.has(u)) { rej('connection failure: offline'); return; }
      net.store.get(u).push(ev);
      if (net.mute) setTimeout(() => rej(new Error('publish timed out')), net.okMs); else setTimeout(() => res(''), net.okMs);
    })),
    subscribeMap: () => ({ close() {} }), listConnectionStatus: () => new Map(urls.map((u) => [u, !net.down.has(u)])), close() {},
  };
  /** command entries on relay u that no deletion covers */
  net.alive = (u) => {
    const all = net.store.get(u);
    const gone = new Set(all.filter((e) => e.kind === 5).flatMap((e) => e.tags.filter((t) => t[0] === 'e').map((t) => t[1])));
    return all.filter((e) => e.kind === 4244 && e.content !== '' && !gone.has(e.id));
  };
  return net;
}
function appOn(net) {
  const app = new App();
  app.relays = net.urls;
  app.pool = net.pool;
  app.syncTag = () => {};
  return app;
}
function withTag(app) {
  const { chain, tag } = makeTag(parseKeyInput('00'.repeat(31) + '01'), []);
  const rec = { ...tag, chain, lastN: 5, pending: null, extra: {}, zones: [], updated: 1,
    positions: [{ n: 5, receivedAt: Date.now() - 60_000, mode: 'IDLE', cmdAck: false, cmdSeq: 0, hasFix: false, nextInS: 3600 }] };
  app.tags.push(rec);
  app.firstSyncDone.add(rec.id);
  return rec;
}
const idle = (app, rec) => until(() => !app._queues.has(rec.id) && !app._delWaits?.size);

describe('a command that ends while its entries go out', () => {
  for (const wait of [0, 5, 50, 120]) {
    it(`cancelled ${wait} ms after the first entry: nothing stays`, async () => {
      const net = relays('wss://a'); net.okMs = 30;
      const app = appOn(net), rec = withTag(app);
      await app.queueCommand(rec.id, 'LOST');
      await sleep(wait);
      await app.cancelCommand(rec.id);
      await sleep(80); await idle(app, rec);
      expect(net.store.get('wss://a').some((e) => e.kind === 4244 && e.content !== '')).toBe(true);
      expect(net.alive('wss://a')).toEqual([]);
    });
  }
  it('replaced: only entries of the new command stay', async () => {
    const net = relays('wss://a'); net.okMs = 30;
    const app = appOn(net), rec = withTag(app);
    await app.queueCommand(rec.id, 'LOST');
    await sleep(40);
    const g = rec.pending.g;
    await app.queueCommand(rec.id, 'BEEP');
    await idle(app, rec); await sleep(80);
    const left = net.alive('wss://a');
    expect(left.length).toBeGreaterThan(0);
    expect(left.some((e) => e.tags.some((t) => t[0] === 'g' && t[1] === g))).toBe(false);
  });
  it('expired: nothing stays', async () => {
    const net = relays('wss://a'); net.okMs = 30;
    const app = appOn(net), rec = withTag(app);
    await app.queueCommand(rec.id, 'LOST');
    await sleep(40);
    expect(app.expireCommands(Date.now() + 49 * 3600_000)).toBe(1);
    await sleep(80); await idle(app, rec);
    expect(net.alive('wss://a')).toEqual([]);
  });
  it('an entry whose OK never came is deleted too, and is published again while the command waits', async () => {
    const net = relays('wss://a'); net.mute = true;
    const app = appOn(net), rec = withTag(app);
    await app.queueCommand(rec.id, 'LOST');
    expect(rec.pending.sent).toMatchObject([{ unsure: true }]);
    expect(notYetOut([{ ys: rec.pending.sent[0].ys }], rec.pending.sent, Date.now() / 1000)).toHaveLength(1);
    net.mute = false;
    await app.publishPending(rec); await idle(app, rec);
    expect(rec.pending.sent.length).toBeGreaterThan(5);
    await app.cancelCommand(rec.id);
    expect(net.alive('wss://a')).toEqual([]);
  });
  it('an entry that reached no relay at all is not remembered', async () => {
    const net = relays('wss://a'); net.down.add('wss://a');
    const app = appOn(net), rec = withTag(app);
    await app.queueCommand(rec.id, 'LOST');
    expect(rec.pending.sent).toEqual([]);
  });
});

describe('deletions no relay took', () => {
  it('go out once the relay is back, and only then are forgotten', async () => {
    const net = relays('wss://a');
    const app = appOn(net), rec = withTag(app);
    await app.queueCommand(rec.id, 'LOST'); await idle(app, rec);
    net.down.add('wss://a');
    await app.cancelCommand(rec.id);
    await app.retryDeletions();
    expect(net.alive('wss://a').length).toBeGreaterThan(5);
    net.down.clear();
    await app.retryDeletions();
    expect(net.alive('wss://a')).toEqual([]);
    expect(app._dels.size).toBe(0);
  });
  it('one relay of two was away: that one gets them later', async () => {
    const net = relays('wss://a', 'wss://b');
    const app = appOn(net), rec = withTag(app);
    await app.queueCommand(rec.id, 'LOST'); await idle(app, rec);
    net.down.add('wss://b');
    await app.cancelCommand(rec.id);
    expect(net.alive('wss://a')).toEqual([]);
    expect(net.alive('wss://b').length).toBeGreaterThan(5);
    const before = net.store.get('wss://a').length;
    net.down.clear();
    await app.retryDeletions();
    expect(net.alive('wss://b')).toEqual([]);
    expect(net.store.get('wss://a')).toHaveLength(before); // it has them already
  });
  it('survive closing the page, also when the tag was removed', async () => {
    const net = relays('wss://a');
    const app = appOn(net), rec = withTag(app);
    await app.enableStay();
    await app.queueCommand(rec.id, 'LOST'); await idle(app, rec);
    net.down.add('wss://a');
    await app.removeTag(rec.id);
    await idle(app, rec); await app.persistNow();
    net.down.clear();
    const next = appOn(net);
    await next.restoreStay();
    expect(next.tags).toEqual([]);
    await next.retryDeletions();
    expect(net.alive('wss://a')).toEqual([]);
  });
  it('the same deletion never goes to a relay twice at once (nostr-tools would lose the first answer)', async () => {
    const net = relays('wss://a'); net.okMs = 20;
    const app = appOn(net), rec = withTag(app);
    await app.queueCommand(rec.id, 'LOST'); await idle(app, rec);
    let most = 0; const open = new Map();
    const publish = net.pool.publish;
    net.pool.publish = (rs, ev) => { open.set(ev.id, (open.get(ev.id) ?? 0) + 1); most = Math.max(most, open.get(ev.id)); return publish(rs, ev).map((p) => p.finally(() => open.set(ev.id, open.get(ev.id) - 1))); };
    const p = app.cancelCommand(rec.id);
    await Promise.all([p, app.retryDeletions(), app._publishDeletions(rec, [...app._dels.values()].map((d) => d.ev))]);
    expect(most).toBe(1);
    expect(net.alive('wss://a')).toEqual([]);
    expect(app._delBusy.size).toBe(0);
  });
  it('a relay that keeps refusing is not asked for ever, and an expired entry needs no deletion', async () => {
    const net = relays('wss://a');
    const app = appOn(net), rec = withTag(app);
    await app.queueCommand(rec.id, 'LOST'); await idle(app, rec);
    net.mute = true;
    await app.cancelCommand(rec.id);
    for (let i = 0; i < 40 && app._dels.size; i++) await app.retryDeletions();
    expect(app._dels.size).toBe(0);
    app._keepDeletions([{ ev: { tags: [['e', 'x']] }, exp: 100, left: { 'wss://a': 0 } }]);
    await app.retryDeletions(101);
    expect(app._dels.size).toBe(0);
  });
});
