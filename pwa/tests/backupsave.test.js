// Saving and reading the key backup: nothing another device or an earlier import put there may get lost.
import { describe, expect, it } from 'vitest';
import { App } from '../src/lib/app.js';
import { parseKeyInput } from '../src/lib/keys.js';
import { mergePayloads, parsePlaintext, plaintextOf } from '../src/lib/merge.js';
import { answering } from './helpers.js';

const A = '11'.repeat(32), B = '22'.repeat(32), C = '33'.repeat(32), PK = 'ab'.repeat(32), D = 'd'.repeat(32);

/** An app with a signer whose copy B lives on one relay. */
function rig() {
  const app = new App(), store = [];
  const signer = { pubkey: PK, session: () => null, close() {}, refuse: false,
    nip44Encrypt: async (x) => Buffer.concat([Buffer.from([2]), Buffer.from(x)]).toString('base64'),
    nip44Decrypt: async (c) => { if (signer.refuse) throw new Error('timeout'); return Buffer.from(c, 'base64').subarray(1).toString(); },
    signEvent: async (t) => ({ ...t, pubkey: PK, id: Math.random().toString(16).slice(2).padEnd(64, '0') }) };
  const net = { down: false };
  app.relays = ['wss://a'];
  app.pool = {
    ensureRelay: async (u) => { if (net.down) throw new Error('down'); return answering(() => store)(u); },
    publish: (rs, e) => rs.map(async () => {
      if (net.down) throw new Error('down');
      const i = store.findIndex((x) => x.kind === e.kind && e.kind === 30078 && x.tags[0][1] === e.tags[0][1]);
      if (i >= 0) store.splice(i, 1);
      store.push(e);
    }),
    querySync: async () => [], listConnectionStatus: () => new Map(), subscribeMap: () => ({ close() {} }), close() {},
  };
  app.syncTag = () => {};
  const seed = async (tags, at) => {
    for (let i = store.length - 1; i >= 0; i--) if (store[i].kind === 30078) store.splice(i, 1);
    store.push({ kind: 30078, pubkey: PK, created_at: at, id: 'e' + at, tags: [['d', D]],
      content: await signer.nip44Encrypt(plaintextOf({ created: at, d: D, tags: tags.map(([name, k0, updated]) => ({ name, k0, type: 'thing', mark: { color: 'red', symbol: 'stripe' }, updated, extra: {} })) })) });
  };
  const names = () => parsePlaintext(Buffer.from(store.find((e) => e.kind === 30078).content, 'base64').subarray(1).toString()).tags.map((t) => t.name).sort();
  const signIn = async () => { const f = await app.restoreFromSigner(signer); app.addFromBackup(f.payload); };
  return { app, signer, net, seed, names, signIn };
}
const byKey = (app, k0) => app.tags.find((t) => t.k0 === k0);

describe('the backup keeps every tag', () => {
  it('a tag added by its key before signing in belongs to the backup that holds it', async () => {
    const r = rig();
    await r.seed([['Car', A, 100], ['Bag', B, 100]], 1000);
    r.app.addFromParsed(parseKeyInput(A));
    expect(byKey(r.app, A).imported).toBe(true);
    await r.signIn();
    expect(byKey(r.app, A)).toMatchObject({ imported: false, name: 'Car' });
    await r.app.editTag(byKey(r.app, B).id, { name: 'Bag2' });
    expect(r.names()).toEqual(['Bag2', 'Car']);
    expect((await r.app.checkBackup()).changes).toBe(0);
  });
  it('a single tag added by key later stays out of it', async () => {
    const r = rig();
    await r.seed([['Bag', B, 100]], 1000);
    await r.signIn();
    r.app.addFromParsed(parseKeyInput(C));
    await r.app.editTag(byKey(r.app, B).id, { name: 'Bag2' });
    expect(r.names()).toEqual(['Bag2']);
  });
  it('a copy the signer did not decrypt is not written over, and the change waits', async () => {
    const r = rig();
    await r.seed([['Bag', B, 100]], 1000);
    await r.signIn();
    await r.seed([['Bag', B, 100], ['Added on the phone', C, 2000]], 2000);
    r.signer.refuse = true;
    expect(await r.app.checkBackup()).toMatchObject({ offline: true, why: 'signer' });
    const out = await r.app.editTag(byKey(r.app, B).id, { name: 'Bag2' });
    expect(out.deferred).toBe(true);
    expect(r.app.backupNote).toBe('bk.waiting');
    r.signer.refuse = false;
    expect(r.names()).toEqual(['Added on the phone', 'Bag']);
    await r.app.retryPending();
    expect(r.names()).toEqual(['Added on the phone', 'Bag2']);
    expect(r.app.backupNote).toBeNull();
  });
  it('no relay reachable: it says so, and the change is saved later', async () => {
    const r = rig();
    await r.seed([['Bag', B, 100]], 1000);
    await r.signIn();
    r.net.down = true;
    expect(await r.app.checkBackup()).toMatchObject({ offline: true, why: 'relays' });
    await r.app.editTag(byKey(r.app, B).id, { name: 'Bag2' });
    expect(r.app.backupPending).toBe(true);
    r.net.down = false;
    await r.app.retryPending();
    expect(r.names()).toEqual(['Bag2']);
    expect(r.app.backupPending).toBe(false);
  });
  it('signing in with no relay reachable is an error, not "no backup"', async () => {
    const r = rig();
    r.net.down = true;
    await expect(r.app.restoreFromSigner(r.signer)).rejects.toThrow('no relay');
    expect(await r.app.restoreFromPhrase('abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about', () => {})).toEqual({ state: 'offline' });
  });
  it('a tag and its removal with the same time: the tag stays, as on Android', () => {
    for (const l of [[{ k0: A, name: 'x', updated: 5 }, { k0: A, removed: 5 }], [{ k0: A, removed: 5 }, { k0: A, name: 'x', updated: 5 }]]) {
      expect(mergePayloads(l.map((e) => ({ tags: [e] })), 10).tags).toEqual([expect.objectContaining({ name: 'x' })]);
    }
  });
  it('a change in the second of the last one still counts as later', async () => {
    const r = rig();
    await r.signIn().catch(() => {});
    r.app.addFromParsed(parseKeyInput(A));
    const t = byKey(r.app, A);
    await r.app.editTag(t.id, { name: 'One' }); const first = t.updated;
    await r.app.editTag(t.id, { name: 'Two' });
    expect(t.updated).toBeGreaterThan(first);
  });
});
