// Several tabs of one browser share the stored session. No interleaving may lose a key, and none may bring back a
// session that was signed out. Each App here is a tab; the "page" of a tab signs out by app.onSignedOut.
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../src/lib/app.js';
import { parseKeyInput } from '../src/lib/keys.js';
import { clearSession, readSession, storedStamp, writeSession } from '../src/lib/session.js';
import { mergeTag } from '../src/lib/sessionmerge.js';
import { b64encode, concatBytes, utf8ToBytes } from '../src/lib/bytes.js';
import { answering, until } from './helpers.js';

const K = (i) => i.toString(16).padStart(2, '0').repeat(32);
const tabs = [];
function tab() {
  const app = new App();
  app.pool.publish = (rs) => rs.map(() => Promise.resolve(''));
  app.pool.ensureRelay = answering();
  app.pool.subscribeMap = () => ({ close() {} });
  app.syncTag = () => {};
  app.out = 0;
  app.onSignedOut = () => { app.out++; };
  tabs.push(app);
  return app;
}
const add = (app, i) => app.addFromParsed(parseKeyInput(K(i)))[0];
const keys = (app) => app.tags.map((t) => t.k0).sort();
const stored = async () => ((await readSession())?.data?.tags ?? []).map((t) => t.k0).sort();
/** Two tabs that both know tag 1. */
async function pair() {
  const a = tab();
  add(a, 1);
  expect(await a.enableStay()).toBe(true);
  const b = tab();
  expect(await b.restoreStay()).toBe(true);
  return [a, b];
}
afterEach(async () => {
  for (const x of tabs.splice(0)) { x.stay = false; clearTimeout(x._saveTimer); await x._saveP; x._channel?.close(); }
  vi.unstubAllGlobals();
  await clearSession();
});

for (const withChannel of [true, false]) {
  describe(withChannel ? 'tabs that hear each other (BroadcastChannel)' : 'tabs without BroadcastChannel', () => {
    beforeEach(() => { if (!withChannel) vi.stubGlobal('BroadcastChannel', undefined); });

    it('sign-out in one: the other writes nothing back and drops its keys', async () => {
      const [a, b] = await pair();
      await b.forgetAll();
      await a.persistNow(); // a report came in
      await until(() => a.out);
      expect(a.tags).toEqual([]);
      expect(await readSession()).toBeNull();
      expect(await tab().restoreStay()).toBe(false);
    });
    it('sign-out while the other tab is writing', async () => {
      const [a, b] = await pair();
      await Promise.all([a.persistNow(), b.forgetAll(), a.persistNow(), a.persistNow()]);
      await a.checkSession();
      expect(await readSession()).toBeNull();
      expect(a.tags).toEqual([]);
    });
    it('signed out and in again: the old tab does not write into the new session', async () => {
      const [a, b] = await pair();
      await b.forgetAll();
      const c = tab();
      add(c, 7);
      expect(await c.enableStay()).toBe(true);
      await a.persistNow();
      await until(() => a.out);
      expect(await stored()).toEqual([K(7)]);
    });
    it('a tag added in one tab stays when the other writes', async () => {
      const [a, b] = await pair();
      add(b, 2); await b.persistNow();
      b.stay = false; // closed
      await a.persistNow();
      expect(await stored()).toEqual([K(1), K(2)]);
      expect(keys(a)).toEqual([K(1), K(2)]);
    });
    it('tags added in both at the same time', async () => {
      const [a, b] = await pair();
      add(a, 2); add(b, 3);
      await Promise.all([a.persistNow(), b.persistNow(), a.persistNow()]);
      await a.checkSession(); await b.checkSession();
      expect(await stored()).toEqual([K(1), K(2), K(3)]);
      await until(async () => { await a.checkSession(); await b.checkSession(); return keys(a).length === 3 && keys(b).length === 3; });
    });
    it('a tag removed in one is not brought back by the other, unless it was added again', async () => {
      const [a, b] = await pair();
      add(a, 2); await a.persistNow(); await b.checkSession();
      await b.removeTag(b.tags.find((t) => t.k0 === K(1)).id); await b.persistNow();
      await a.persistNow();
      expect(await stored()).toEqual([K(2)]);
      expect(keys(a)).toEqual([K(2)]);
      add(a, 1); await a.persistNow();
      await b.persistNow();
      expect(await stored()).toEqual([K(1), K(2)]);
    });
    it('a tag removed here while the other tab changed it stays removed', async () => {
      const [a, b] = await pair();
      await b.editTag(b.tags[0].id, { name: 'Bike' }); await b.persistNow();
      await a.removeTag(a.tags[0].id); await a.persistNow();
      expect(await stored()).toEqual([]);
    });
    it('a rename and a report from different tabs are both kept', async () => {
      const [a, b] = await pair();
      await b.editTag(b.tags[0].id, { name: 'Bike' }); await b.persistNow();
      a.tags[0].positions.push({ n: 9, receivedAt: 5000 }); a.tags[0].lastN = 9;
      await a.persistNow();
      const [t] = (await readSession()).data.tags;
      expect(t).toMatchObject({ name: 'Bike', lastN: 9 });
    });
    it('a command queued in one tab survives a write of the other', async () => {
      const [a, b] = await pair();
      await b.queueCommand(b.tags[0].id, 'BEEP');
      const seq = b.tags[0].cmdSeq;
      await b.persistNow();
      await a.persistNow();
      expect((await readSession()).data.tags[0].pending).toMatchObject({ kind: 'BEEP', seq });
      expect(a.tags[0].pending).toMatchObject({ kind: 'BEEP', seq });
    });
  });
}

describe('the stored session', () => {
  it('takes a write only over the revision it was read at', async () => {
    const one = await writeSession({ x: 1 }, null);
    expect(one.state).toBe('ok');
    expect((await writeSession({ x: 2 }, null)).state).toBe('conflict');
    const two = await writeSession({ x: 2 }, one.stamp);
    expect(two.state).toBe('ok');
    expect((await writeSession({ x: 3 }, one.stamp)).state).toBe('conflict');
    await clearSession();
    expect((await writeSession({ x: 4 }, two.stamp)).state).toBe('gone');
    expect(await storedStamp()).toBeNull();
  });
  it('of up to version 0.7.0 is read, and written on in the new form', async () => {
    const key = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
    const src = tab(); add(src, 1);
    await src.enableStay();
    const data = (await readSession()).data;
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: utf8ToBytes('LibreTag web session v1') }, key, utf8ToBytes(JSON.stringify(data))));
    src.stay = false;
    const db = await new Promise((r) => { const q = indexedDB.open('libretag-session'); q.onsuccess = () => r(q.result); });
    await new Promise((r) => { const x = db.transaction('kv', 'readwrite'); x.objectStore('kv').put(key, 'key'); x.objectStore('kv').put(b64encode(concatBytes(Uint8Array.of(1), iv, ct)), 'blob'); x.oncomplete = r; });
    db.close();
    const a = tab(), b = tab();
    expect(await a.restoreStay()).toBe(true);
    expect(await b.restoreStay()).toBe(true);
    add(a, 2); await a.persistNow();
    add(b, 3); await b.persistNow();
    expect(a.out + b.out).toBe(0);
    expect(await stored()).toEqual([K(1), K(2), K(3)]);
  });
});

describe('two states of one tag', () => {
  const T = (o) => ({ name: 'Car', updated: 10, extra: {}, positions: [], lastN: 5, cmdSeq: 3, pending: null, ended: [], ...o });
  const cmd = (seq, o) => ({ seq, kind: 'BEEP', body: '0' + seq + '01'.repeat(16), queuedAt: seq, queuedAtN: 5, sent: [], ys: [], ...o });
  it('the newer command wins, and the older one is handed back to be deleted', () => {
    const t = T({ pending: cmd(3) });
    const dropped = mergeTag(t, T({ cmdSeq: 4, pending: cmd(4) }), 400);
    expect(t.pending.seq).toBe(4);
    expect(t.cmdSeq).toBe(4);
    expect(dropped.seq).toBe(3);
    expect(t.ended).toHaveLength(1);
  });
  it('a command the other tab ended is over here too; what this tab published of it is handed back', () => {
    const mine = cmd(3, { sent: [{ id: 'x', n: 6 }] });
    const t = T({ pending: mine });
    const ended = { seq: 3, fp: 1, kind: 'BEEP', why: 'cancelled', at: 100, queuedAtN: 5 };
    expect(mergeTag(t, T({ ended: [ended] }), 400)).toBe(mine);
    expect(t.pending).toBeNull();
    expect(t.ended).toEqual([ended]);
  });
  it('the same command in both: the entries of both, and one OK is enough', () => {
    const t = T({ pending: cmd(3, { sent: [{ id: 'x', n: 6, unsure: true }, { id: 'y', n: 7, unsure: true }] }) });
    mergeTag(t, T({ pending: cmd(3, { sent: [{ id: 'x', n: 6 }, { id: 'z', n: 8 }] }) }), 400);
    expect(t.pending.sent.sort((a, b) => a.n - b.n)).toEqual([{ id: 'x', n: 6 }, { id: 'y', n: 7, unsure: true }, { id: 'z', n: 8 }]);
  });
});
