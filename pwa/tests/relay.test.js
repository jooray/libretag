// The app against a relay over a real WebSocket: the shape of its REQs is what nostr-tools puts on the wire, and the
// relay (tools/devrelay.mjs) refuses a malformed one as public relays do.
import { afterEach, describe, expect, it } from 'vitest';
import { finalizeEvent, generateSecretKey, getPublicKey } from 'nostr-tools/pure';
import { SimplePool } from 'nostr-tools/pool';
import { App, SYNC_OPEN_S, SYNC_OVERLAP_S } from '../src/lib/app.js';
import { b64encode, bytesToHex, hexToBytes } from '../src/lib/bytes.js';
import { parseKeyInput } from '../src/lib/keys.js';
import * as L from '../src/lib/lt2.js';
import { readFileSync } from 'node:fs';
import { startRelay, until } from './helpers.js';

const V = JSON.parse(readFileSync(new URL('../../host/tests/vectors/lt2.json', import.meta.url)));
const PT = hexToBytes(V.reports[0].pt);
const chain = new L.KeyChain(hexToBytes(V.k0));
const nowS = () => Math.floor(Date.now() / 1000);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const bridge = generateSecretKey();

const report = async (n, at) => {
  const p = await L.sealReportChain(chain, n, 0, PT);
  return finalizeEvent({ kind: 4243, created_at: at, tags: [['y', bytesToHex(p.slice(0, 4))]], content: b64encode(p) }, generateSecretKey());
};

const open = [];
const cleanup = (fn) => open.push(fn);
afterEach(async () => { for (const f of open.splice(0).reverse()) await f(); });

const pub = new SimplePool();
const put = (url, ev) => Promise.all(pub.publish([url], ev));
const newApp = (relays) => {
  const app = new App();
  app.relays = relays;
  cleanup(() => app.forgetAll());
  return app;
};

describe('over a real WebSocket', () => {
  it('the relay refuses a list where a filter belongs', async () => {
    const r = await startRelay(); cleanup(r.stop);
    const ws = new WebSocket(r.url);
    await new Promise((res) => { ws.onopen = res; });
    const got = new Promise((res) => { ws.onmessage = (m) => res(JSON.parse(m.data)); });
    ws.send(JSON.stringify(['REQ', 'x', [{ kinds: [1] }, { kinds: [2] }]]));
    expect((await got)[0]).toBe('CLOSED');
    ws.close();
  });

  it('receives a bridge announcement, its receipt and its "command sent" note', async () => {
    const r = await startRelay(); cleanup(r.stop);
    await put(r.url, await report(10, nowS() - 600));
    await put(r.url, finalizeEvent({ kind: 38244, created_at: nowS(), tags: [['d', 'b'], ['v', '3']], content: '' }, bridge));
    const app = newApp([r.url]);
    const [t] = app.addFromParsed(parseKeyInput(V.k0));
    await until(() => t.lastN === 10 && app._knownBridges.has(getPublicKey(bridge)));
    await app.queueCommand(t.id, 'BEEP');
    await until(() => t.pending?.sent?.length);
    await wait(300); // the subscription for its notes is on the relay
    const entry = t.pending.sent[0];
    await put(r.url, finalizeEvent({ kind: 24244, created_at: nowS(), tags: [['y', entry.ys[0]], ['cmd', '1'], ['e', entry.id]], content: '' }, bridge));
    await until(() => t.pending.sentAt);
    // a receipt for a report copy, from a bridge that announced nothing
    const other = generateSecretKey();
    const y = bytesToHex(L.reportTag(chain.view(L.epoch(10)), 10, 0));
    await put(r.url, finalizeEvent({ kind: 4245, created_at: nowS(), tags: [['y', y]], content: '' }, other));
    await until(() => app._knownBridges.has(getPublicKey(other)));
    // cancelled: every entry the relay holds has its deletion, and the app got every answer
    await app.cancelCommand(t.id);
    await until(() => !app._queues.size && !app._dels.size && !app._delWaits?.size);
    const held = await pub.querySync([r.url], { kinds: [4244, 5] });
    const gone = new Set(held.filter((e) => e.kind === 5).flatMap((e) => e.tags.filter((x) => x[0] === 'e').map((x) => x[1])));
    const entries = held.filter((e) => e.kind === 4244 && e.content !== '');
    expect(entries.length).toBeGreaterThan(0);
    expect(entries.filter((e) => !gone.has(e.id))).toEqual([]);
  }, 90_000);

  it('a relay that was down when the page opened gets its live subscriptions once it is back', async () => {
    const first = await startRelay();
    const port = Number(first.url.split(':').at(-1));
    await first.stop();
    const app = newApp([first.url]);
    const [t] = app.addFromParsed(parseKeyInput(V.k0));
    await until(() => app.firstSyncDone.has(t.id));
    expect(app._unanswered).toBe(true);
    const r = await startRelay(port); cleanup(r.stop);
    app.catchUp(true);
    await until(() => !app._unanswered && !app.syncing.size);
    await wait(300);
    await put(r.url, await report(10, nowS()));
    await until(() => t.lastN === 10);
  }, 90_000);
});

describe('a report a bridge publishes late, with the time it heard it', () => {
  it('arrives live up to an hour late', async () => {
    const r = await startRelay(); cleanup(r.stop);
    const app = newApp([r.url]);
    const [t] = app.addFromParsed(parseKeyInput(V.k0));
    await until(() => app._globalSub);
    await wait(300);
    await put(r.url, await report(11, nowS() - SYNC_OVERLAP_S + 120));
    await until(() => t.lastN === 11);
  }, 90_000);

  it('older ones when the page opens, although an earlier sync covered that time', async () => {
    const r = await startRelay(); cleanup(r.stop);
    const at = nowS() - SYNC_OPEN_S + 600;
    await put(r.url, await report(11, at));
    const app = newApp([r.url]);
    app.syncTag = () => {};
    const [t] = app.addFromParsed(parseKeyInput(V.k0));
    delete app.syncTag;
    t.syncedTo = nowS() - 60; // what a stored session brings back
    await app.syncTag(t);
    expect(t.lastN).toBe(11);
    // the next sync of the same page is narrow again
    await put(r.url, await report(12, at));
    await app.syncTag(t);
    expect(t.lastN).toBe(11);
  }, 90_000);
});
