import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { b64decode, bytesToHex, hexToBytes } from '../src/lib/bytes.js';
import * as L from '../src/lib/lt2.js';
import * as Q from '../src/lib/quietmesh.js';
import { ackEntries, ackNoteSettles, ackPlan, nearAndRouted, isAckClaim, moreRepublish, recordAck, refreshAnchorVias, shouldKeepAnchor, siblingAckAllowed, siblingAckPlan, foreignAckNote } from '../src/lib/acks.js';
import { buildCommand, checkSlotEntries } from '../src/lib/mailbox.js';
import { sendGrids } from '../src/lib/status.js';

// docs/vectors/quiet-mesh-v1.json: the contract the firmware, both bridges and the Android app share
const V = JSON.parse(readFileSync(new URL('../../docs/vectors/quiet-mesh-v1.json', import.meta.url)));
const chain = new L.KeyChain(hexToBytes(V.k0));
const hex = (b) => bytesToHex(b);
const ce = chain.cmd(L.epoch(300));

describe('copies on air (0, 1, 9, 10, 11)', () => {
  it('x, LT3 sealing (61 B), the window opens them and reads anchor_delta', async () => {
    for (const c of V.copies) {
      const ve = chain.view(L.epoch(c.n));
      for (const j of L.J_ON_AIR) expect(hex(L.reportTag(ve, c.n, j))).toBe(c.tags[String(j)]);
      for (const cp of c.copies) {
        expect(hex(await L.sealReportChain(chain, c.n, cp.j, hexToBytes(c.pt)))).toBe(cp.p);
        const w = new L.ReportWindow(chain, c.n - 1);
        const hit = await w.open(hexToBytes(cp.p));
        expect([hit.n, hit.j]).toEqual([c.n, cp.j]);
        expect(hit.report.anchorDelta).toBe(L.decodeReport(hexToBytes(c.pt)).anchorDelta);
        expect(hexToBytes(cp.p).length).toBe(61);
      }
      // P8: a second copy (flood after hello) of the same counter opens via openSecond
      if (c.copies.length >= 2) {
        const w2 = new L.ReportWindow(chain, c.n - 1);
        const first = await w2.open(hexToBytes(c.copies[0].p), true, false, 1000);
        expect(first.j).toBe(c.copies[0].j);
        const second = await w2.openSecond(hexToBytes(c.copies[1].p), 11_000);
        expect([second.n, second.j]).toEqual([c.n, c.copies[1].j]);
      }
    }
  });
});

describe('ACK (PROTOCOL.md 3.3)', () => {
  it('near form vectors and refusals', () => {
    for (const a of V.acks.valid) {
      expect(hex(Q.ackTag(ce, a.n, a.k))).toBe(a.tag);
      expect(hex(Q.ackSeal(ce, a.n, a.k, a.hold, a.more, a.routed, !!a.keep_anchor))).toBe(a.pa);
      expect(Q.ackOpen13(ce, a.n, a.k, hexToBytes(a.pa))).toEqual({ hold: a.hold, more: a.more, routed: a.routed, keepAnchor: !!a.keep_anchor });
    }
    for (const a of V.acks.invalid) {
      const d = hexToBytes(a.datagram);
      expect(d.length === 13 ? Q.ackOpen13(ce, a.n, a.k, d) : null).toBeNull();
    }
    for (const a of V.acks_routed.valid) expect(hex(Q.ackSeal(ce, a.n, a.k, 4, false, true))).toBe(a.pa);
  });
  it('ACK entry contents in the three forms', () => {
    for (const e of V.ack_entries) expect(Q.ackEntryContent(ce, e.n, e.k, e.form, e.hold, e.more)).toBe(e.content);
    expect(Q.formFor(9)).toBe('near');
    expect(Q.formFor(0)).toBe('both');
    expect(Q.formFor(1)).toBe('both');
    expect(Q.formFor(10)).toBe('both');
    expect(Q.formFor(11)).toBe('routed');
  });
  it('hold', () => {
    for (const [h, p, want] of V.hold) expect(Q.holdS(h, p)).toBe(want);
  });
});

describe('slots (PROTOCOL.md 2.6)', () => {
  it('slot keys, offsets, commands, windows, ACKs at a slot', async () => {
    for (const k of V.slots.keys) {
      const ks = Q.slotKey(chain.cmd(L.epoch(k.n_a)), k.n_a);
      expect(hex(ks)).toBe(k.ks);
      expect(Q.slotOffsets(ks, k.base_s, 6)).toEqual(k.offsets);
      expect(Q.slotOffsets(ks, 900, 4)).toEqual(k.offsets_900);
      expect(Q.slotOffsets(ks, k.base_s, 3).map((o) => Q.slotSendAt(1763500000, o))).toEqual(k.send_at);
    }
    const ks = Q.slotKey(ce, 300);
    for (const c of V.slots.commands) {
      expect(hex(Q.slotCommandTag(ks, c.k))).toBe(c.tag);
      expect(hex(await Q.sealSlotCommand(ks, c.k, hexToBytes(c.pt)))).toBe(c.pc);
      expect(await Q.openSlotCommand(ks, c.k, hexToBytes(c.pc))).not.toBeNull();
      expect(await Q.openSlotCommand(ks, c.k + 1, hexToBytes(c.pc))).toBeNull();
    }
    for (const w of V.slots.windows) expect(Q.slotGuardMs(w.offset_s)).toBe(w.guard_ms);
    for (const a of V.slots.acks_at_slot) expect(hex(Q.ackSeal(chain.cmd(L.epoch(a.n)), a.n, a.k, 4))).toBe(a.pa);
  });
});

describe("the app's anchor (LT3, PROTOCOL.md 2.6)", () => {
  for (const sc of V.app_anchor) {
    it(sc.name, () => {
      let s = Q.emptyAnchor();
      for (const st of sc.steps) {
        const ev = st.event;
        s = ev[0] === 'confirmed' ? Q.anchorOnConfirmed(s, ev[1]) : Q.anchorOnReport(s, ev[1], ev[2], ev[3], ev[4], ev[5], ev[6] ?? false, ev[7] ?? false);
        expect(s.a ? [s.a.n, s.a.t0] : null).toEqual(st.a);
        expect(s.cands.map((c) => [c.n, c.t0])).toEqual(st.cands);
        expect(s.known).toBe(st.known);
      }
    });
  }
});

describe('the claim on the exact schedule (formal model S21)', () => {
  const H = 3600_000;
  it('expires half an interval after the announced next report, and not while a candidate is pending', () => {
    let s = Q.anchorOnReport(Q.emptyAnchor(), 100, 0, 0);
    expect(Q.anchorClaimsSchedule(s, 0, 3 * 3600, 3600, 3 * H)).toBe(true);
    expect(Q.anchorClaimsSchedule(s, 0, 3 * 3600, 3600, 3 * H + 1800_000)).toBe(true);
    expect(Q.anchorClaimsSchedule(s, 0, 3 * 3600, 3600, 3 * H + 1800_001)).toBe(false);
    s = Q.anchorOnReport(s, 101, 9, 3 * H, 1, true);
    expect(Q.anchorClaimsSchedule(s, 3 * H, 3 * 3600, 3600, 3 * H + 1)).toBe(false);
  });
  it('a MUST_FLOOD hello makes n the candidate; a MUST_FLOOD flood copy does not', () => {
    const s = Q.anchorOnReport(Q.emptyAnchor(), 100, 0, 0);
    expect(Q.anchorOnReport(s, 101, 9, 3 * H, 1, false, false, true).cands).toEqual([{ n: 101, t0: 3 * H }]);
    expect(Q.anchorOnReport(s, 101, 0, 3 * H, 0, false, false, true)).toMatchObject({ a: { n: 101 }, cands: [] });
  });
});

describe('ACK entries while the web app is open (SPEC.md 3.2)', () => {
  const NOW = 1_800_000_000_000;
  const pos = (o) => ({ n: 300, j: 9, x: 'aabbccdd', receivedAt: NOW - 3000, hasFix: true, lat: 48.70, lon: 21.25, haccM: 5, ...o });
  const tag = (o = {}) => ({ chain, positions: [], intervalMin: 60, extra: {}, ...o });
  it('sibling copies (finding 1): one live entry per (n, x, form) until a note settles one', () => {
    const plan0 = ackPlan(tag(), pos({ j: 0, x: '00000000' }), NOW);
    let rec = recordAck(null, plan0, ['e0'], NOW);
    expect(rec).toMatchObject({ n: 300, ids: ['e0'], tries: [{ x: '00000000', form: 'both', id: 'e0' }] });
    // copy 10 with another x: allowed, and its plan is live with the same form rules
    expect(siblingAckAllowed(rec, 300, '10101010', 'both')).toBe(true);
    expect(siblingAckAllowed(rec, 300, '00000000', 'both')).toBe(false);
    const t = tag({ positions: [pos({ j: 0, x: '00000000' })], lastAck: rec });
    const plan10 = siblingAckPlan(t, 300, 10, '10101010', NOW - 1000, {}, NOW);
    expect(plan10).toMatchObject({ n: 300, j: 10, x: '10101010', form: 'both', live: true });
    rec = recordAck(rec, plan10, ['e10'], NOW + 12_000);
    expect(rec.ids).toEqual(['e0', 'e10']);
    expect(rec.tries.map((x) => x.x)).toEqual(['00000000', '10101010']);
    // copy 11 is never planned by the web app; a late sibling gets nothing (the timed entries name every copy)
    expect(siblingAckPlan({ ...t, lastAck: rec }, 300, 11, '11111111', NOW - 1000, {}, NOW)).toBeNull();
    expect(siblingAckPlan({ ...t, lastAck: rec }, 300, 9, '09090909', NOW - 120_000, {}, NOW)).toBeNull();
    // an "ack sent" note naming one of the entries settles n: no third entry
    expect(ackNoteSettles(rec, { created_at: 1_800_000_013, tags: [['y', '10101010'], ['ack', '2'], ['e', 'zz']] })).toBeNull();
    const noted = ackNoteSettles(rec, { created_at: 1_800_000_013, tags: [['y', '10101010'], ['ack', '2'], ['e', 'e10']] });
    expect(noted).toMatchObject({ noteAt: 1_800_000_013_000, settledBy: 'e10' });
    expect(siblingAckAllowed(noted, 300, '09090909', 'near')).toBe(false);
    expect(siblingAckPlan({ ...t, lastAck: noted }, 300, 9, '09090909', NOW - 1000, {}, NOW)).toBeNull();
    // a later live attempt for the same report keeps the note; a new report starts over
    expect(recordAck(noted, plan10, ['e11'], NOW).noteAt).toBe(1_800_000_013_000);
    expect(siblingAckAllowed(noted, 301, '00000000', 'both')).toBe(true);
  });
  it('F15: near and routed notes for one ACK: commands go both until the next report', () => {
    const rec = { n: 300, at: NOW, live: true, ids: ['e1'], tries: [] };
    const near = ackNoteSettles(rec, { created_at: 1_800_000_013, tags: [['y', 'aabbccdd'], ['ack', '1'], ['e', 'e1']] });
    expect(near.noteForms).toEqual(['1']);
    expect(nearAndRouted({ lastN: 300, lastAck: near })).toBe(false);
    // a routed note over 3 repeaters left no path: no escalation
    const far = ackNoteSettles(near, { created_at: 1_800_000_014, tags: [['y', 'aabbccdd'], ['ack', '2'], ['hops', '3'], ['e', 'e1']] });
    expect(far.noteForms).toEqual(['1']);
    const both = ackNoteSettles(near, { created_at: 1_800_000_014, tags: [['y', 'aabbccdd'], ['ack', '2'], ['hops', '1'], ['e', 'e1']] });
    expect(both.noteForms).toEqual(['1', '2']);
    expect(both.noteAt).toBe(near.noteAt);
    expect(nearAndRouted({ lastN: 300, lastAck: both })).toBe(true);
    // the next report's own link bits decide
    expect(nearAndRouted({ lastN: 301, lastAck: both })).toBe(false);
    expect(nearAndRouted({ lastN: 300, lastAck: { ...both, live: false } })).toBe(false);
  });
  it('a routed ACK claim (["a", "1"]) is told apart from a command claim', () => {
    expect(isAckClaim({ tags: [['y', 'aabbccdd'], ['hops', '2'], ['a', '1']] })).toBe(true);
    expect(isAckClaim({ tags: [['y', 'aabbccdd'], ['hops', '2']] })).toBe(false);
  });
  it('a hello under 40 s old: one live near entry, y = x of the copy, signed by sk_n', () => {
    const plan = ackPlan(tag(), pos(), NOW);
    expect(plan).toMatchObject({ n: 300, form: 'near', live: true, hold: 4 });
    const [e] = ackEntries(tag(), plan, NOW / 1000);
    expect(e.n).toBe(300);
    expect(e.tags).toEqual([['v', '3'], ['a', '1'], ['y', 'aabbccdd'], ['route', 'near'], ['expiration', String(NOW / 1000 + 600)]]);
    expect(hex(b64decode(e.content))).toBe(hex(Q.ackSeal(ce, 300, 0, 4)));
  });
  it('every flood copy gets both forms on route direct, also when moved; a guarded tag hold 0', () => {
    expect(ackPlan(tag(), pos({ j: 0 }), NOW)).toMatchObject({ form: 'both' });
    expect(ackPlan(tag(), pos({ j: 0, lat: 48.75 }), NOW)).toMatchObject({ form: 'both' });
    expect(ackPlan(tag({ extra: { guard: { lat: 48.7, lon: 21.25 } } }), pos(), NOW).hold).toBe(0);
  });
  it('late: timed entries for the next two slots of the anchor, signed by the anchor key, never copy 11, never a view share', () => {
    const t = tag({ anchor: { a: { n: 298, t0: NOW - 1800_000, vias: ['11223344'] }, cands: [], lastN: 300, seen: {}, known: true },
      positions: [pos({ receivedAt: NOW - 120_000 })] });
    const plan = ackPlan(t, pos({ receivedAt: NOW - 120_000 }), NOW);
    expect(plan.live).toBe(false);
    const es = ackEntries(t, plan, NOW / 1000);
    expect(es).toHaveLength(2);
    for (const e of es) {
      expect(e.n).toBe(298);
      expect(e.tags).toContainEqual(['via', '11223344']);
      expect(e.tags.some((x) => x[0] === 'at')).toBe(true);
    }
    expect(ackPlan(t, pos({ j: 11 }), NOW)).toBeNull();
    expect(ackPlan(tag({ chain: L.KeyChain.fromShare(4, chain.view(4), null) }), pos(), NOW)).toBeNull();
  });
  it('KEEP_ANCHOR (LT3, every tag): steady IDLE hello, MUST_FLOOD 0, SCHED_MISMATCH 0, known anchor < 6 h with vias', async () => {
    const base = {
      anchor: { a: { n: 298, t0: NOW - 2 * 3600_000, vias: ['11223344'] }, cands: [], lastN: 300, seen: {}, known: true },
    };
    expect(shouldKeepAnchor(tag(base), 9, pos(), NOW)).toBe(true);
    expect(shouldKeepAnchor(tag(base), 11, pos({ j: 11 }), NOW)).toBe(true);
    expect(ackPlan(tag(base), pos(), NOW).keepAnchor).toBe(true);
    const [e] = ackEntries(tag(base), ackPlan(tag(base), pos(), NOW), NOW / 1000);
    expect(Q.ackOpen13(ce, 300, 0, b64decode(e.content)).keepAnchor).toBe(true);
    // no firmware gate: a tag without a known firmware version gets it too
    expect(shouldKeepAnchor(tag({ ...base, extra: {} }), 9, pos(), NOW)).toBe(true);
    // a late report gets timed entries, never KEEP_ANCHOR
    expect(ackPlan(tag(base), pos({ receivedAt: NOW - 120_000 }), NOW).keepAnchor).toBe(false);
    // flood, MUST_FLOOD, SCHED_MISMATCH, BOOT, CMD_ACK, not IDLE -> false
    expect(shouldKeepAnchor(tag(base), 0, pos({ j: 0 }), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag(base), 9, pos({ mustFlood: true }), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag(base), 9, pos({ schedMismatch: true }), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag(base), 9, pos({ boot: true }), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag(base), 9, pos({ cmdAck: true }), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag(base), 9, pos({ mode: 'TRACK' }), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag(base), 9, pos({ mode: 'LOST' }), NOW)).toBe(false);
    // A unknown, missing, without vias, 6 h old or older, or age + next_in reaching 20 h -> false
    expect(shouldKeepAnchor(tag({ anchor: { ...base.anchor, known: false } }), 9, pos(), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag({ anchor: { ...base.anchor, a: null } }), 9, pos(), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag({ anchor: { ...base.anchor, a: { n: 298, t0: NOW - 3600_000, vias: [] } } }), 9, pos(), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag({ anchor: { ...base.anchor, a: { n: 298, t0: NOW - 6 * 3600_000, vias: ['11223344'] } } }), 9, pos(), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag(base), 9, pos({ nextInS: 18 * 3600 }), NOW)).toBe(false);
    expect(shouldKeepAnchor(tag(base), 9, pos({ nextInS: 17 * 3600 }), NOW)).toBe(true);
    // Audit 2.1 C & D: refreshAnchorVias switches viaN and vias atomically to latest hello (matching sk_n) without moving n or t0
    const ref = refreshAnchorVias(base.anchor, 300, 'deadbeef');
    expect(ref.a.n).toBe(298);
    expect(ref.a.viaN).toBe(300);
    expect(ref.a.vias).toEqual(['deadbeef']);
    expect(refreshAnchorVias(ref, 300, 'cafebabe').a.vias).toEqual(['deadbeef', 'cafebabe']);
    // gridOf / sendGrids MUST preserve viaN so timed commands & ACKs sign with sk_{viaN} while sealing with g.n!
    const refreshedTag = tag({ ...base, anchor: ref });
    const grids = sendGrids(refreshedTag, NOW);
    expect(grids[0].n).toBe(298);
    expect(grids[0].viaN).toBe(300);
    expect(grids[0].vias).toEqual(['deadbeef']);
    const timedCmds = await checkSlotEntries(refreshedTag, buildCommand('BEEP', 1), NOW / 1000, [['g', '0011223344556677']], 'BEEP', NOW / 1000 + 7200);
    expect(timedCmds.length).toBeGreaterThan(0);
    expect(timedCmds[0].n).toBe(300); // signed by sk_{viaN} matching via 'deadbeef'
    expect(timedCmds[0].tags.some((t) => t[0] === 'via' && t[1] === 'deadbeef')).toBe(true);
    const timedAckPlan = { n: 300, j: 9, x: 'deadbeef', form: 'near', live: false, hold: 4, more: false };
    const timedAcks = ackEntries(refreshedTag, timedAckPlan, NOW / 1000);
    expect(timedAcks.length).toBeGreaterThan(0);
    expect(timedAcks[0].n).toBe(300); // signed by sk_{viaN} matching via 'deadbeef'
    // Post-report ordering: anchor_delta = 1 confirms the candidate (vias kept) -> KEEP_ANCHOR; a delta to an unseen
    // report makes A unknown -> no KEEP_ANCHOR
    const pre = { a: { n: 290, t0: NOW - 13 * 3600_000, vias: ['aa'] }, cands: [{ n: 299, t0: NOW - 3600_000, vias: ['bb'] }], lastN: 299, seen: {}, known: true };
    const post = Q.anchorOnReport(pre, 300, 9, NOW, 1, false, false);
    expect(post.a).toEqual({ n: 299, t0: NOW - 3600_000, vias: ['bb'] });
    expect(post.cands).toEqual([]);
    expect(shouldKeepAnchor(tag({ anchor: post }), 9, pos(), NOW)).toBe(true);
    const lost = Q.anchorOnReport(post, 303, 9, NOW + 3 * 3600_000, 2, false, false);
    expect(lost.a).toBeNull();
    expect(lost.known).toBe(false);
    expect(shouldKeepAnchor(tag({ anchor: lost }), 9, pos({ n: 303 }), NOW + 3 * 3600_000)).toBe(false);
    // the 64 reports the anchor remembers resolve a long anchor_delta; a live ACK without KEEP_ANCHOR makes n the one candidate
    let s = Q.anchorOnReport(Q.emptyAnchor(), 400, 9, 1000, 0, false, false);
    for (let n = 401; n <= 460; n++) s = Q.anchorOnReport(s, n, 9, n * 1000, 0, false, false);
    s = Q.anchorOnReport(s, 461, 9, 461_000, 61, true, false);
    expect(s.a).toEqual({ n: 400, t0: 1000 });
    expect(s.cands).toEqual([{ n: 461, t0: 461_000 }]);
    expect(s.known).toBe(true);
  });
  it('timed ACKs respect the 25 h bridge via plausibility cap (P2.11)', () => {
    const oldAnchor = { a: { n: 298, t0: NOW - 25 * 3600_000, vias: ['11223344'] }, cands: [], lastN: 300, seen: {}, known: true };
    const t = tag({ anchor: oldAnchor, positions: [pos({ receivedAt: NOW - 120_000 })] });
    const plan = ackPlan(t, pos({ receivedAt: NOW - 120_000 }), NOW);
    expect(ackEntries(t, plan, NOW / 1000)).toEqual([]);
  });
});

describe('timed ACKs and a command queued after them (PROTOCOL.md 3.3)', () => {
  const plan = { n: 300, j: 9, x: '0000aa01', form: 'near', live: false, hold: 4, more: false };
  const set = { plan, sent: [{ id: 'e1', n: 300, exp: 2000, ys: ['aa'] }], lastAt: 1500 };
  it('are published again with MORE while a slot is ahead', () => {
    expect(moreRepublish(set, { pending: { seq: 1 }, lastN: 300 }, 1000)).toEqual({ ...plan, more: true });
  });
  it('not without a command, after a newer report, once MORE is set, or when the slots passed', () => {
    expect(moreRepublish(set, { pending: null, lastN: 300 }, 1000)).toBeNull();
    expect(moreRepublish(set, { pending: { seq: 1 }, lastN: 301 }, 1000)).toBeNull();
    expect(moreRepublish({ ...set, plan: { ...plan, more: true } }, { pending: { seq: 1 }, lastN: 300 }, 1000)).toBeNull();
    expect(moreRepublish(set, { pending: { seq: 1 }, lastN: 300 }, 1499)).toBeNull();
    expect(moreRepublish({ ...set, plan: { ...plan, live: true } }, { pending: { seq: 1 }, lastN: 300 }, 1000)).toBeNull();
  });
});

describe('another controller\'s ACK ("ack sent" note, formal model foreign_ack_without_own_ack)', () => {
  const own = (id) => id === 'aaaa';
  it('a live note for another entry is foreign; ours, a timed one or a claim are not', () => {
    expect(foreignAckNote({ tags: [['ack', '1'], ['y', 'x'], ['e', 'bbbb']] }, own)).toBe(true);
    expect(foreignAckNote({ tags: [['ack', '2'], ['y', 'x'], ['e', 'bbbb'], ['via', 'v']] }, own)).toBe(true);
    expect(foreignAckNote({ tags: [['ack', '1'], ['y', 'x'], ['e', 'aaaa']] }, own)).toBe(false);
    expect(foreignAckNote({ tags: [['ack', '1'], ['y', 'x'], ['e', 'bbbb'], ['at', '123']] }, own)).toBe(false);
    expect(foreignAckNote({ tags: [['y', 'x'], ['hops', '1']] }, own)).toBe(false);
    // without e it cannot be shown to be ours: it counts as re-anchoring
    expect(foreignAckNote({ tags: [['ack', '1'], ['y', 'x']] }, own)).toBe(true);
  });
  it('makes the newest report the candidate with the time of its first copy, as a second sighting with liveAck', () => {
    const NOW = 1_800_000_000_000;
    let s = Q.anchorOnReport(Q.emptyAnchor(), 100, 0, NOW - 3600_000);           // flood: A = 100
    s = Q.anchorOnReport(s, 101, 9, NOW, 1, false, false);                       // hello 101, no ACK of ours
    expect(s.a.n).toBe(100);
    expect(Q.anchorClaimsSchedule(s, NOW, 3600, 3600, NOW)).toBe(true);
    const f = Q.anchorOnForeignAck(s, 101);
    expect(f.cands).toEqual([{ n: 101, t0: NOW }]);
    expect(f.a.n).toBe(100);
    expect(Q.anchorClaimsSchedule(f, NOW, 3600, 3600, NOW)).toBe(false);
    // the same as AppAnchor.on_report(n, j, t, live_ack=True) on a second sighting
    expect(f).toEqual(Q.anchorOnReport(s, 101, 9, NOW + 5000, 0, true));
    // idempotent; not for an older report; not when the anchor is already on n
    expect(Q.anchorOnForeignAck(f, 101)).toBe(f);
    expect(Q.anchorOnForeignAck(s, 100)).toBe(s);
    const flooded = Q.anchorOnReport(s, 101, 0, NOW + 12_000);
    expect(Q.anchorOnForeignAck(flooded, 101)).toBe(flooded);
    // report 102 resolves it through anchor_delta
    expect(Q.anchorOnReport(f, 102, 9, NOW + 3600_000, 1).a).toEqual({ n: 101, t0: NOW });
  });
});
