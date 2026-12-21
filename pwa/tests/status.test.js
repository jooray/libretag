import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { hexToBytes } from '../src/lib/bytes.js';
import * as L from '../src/lib/lt2.js';
import * as Q from '../src/lib/quietmesh.js';
import { setLang } from '../src/lib/i18n.js';
import { checkPlan, checkSOf, effectText, scheduleUnknown, inferIntervalMin, intervalMinOf, reportEveryOf, nextAt, nextCheck, positionText, silentAt, slip, sortTags, statusOf, statusText, statusSub, timelineDays, queuedText } from '../src/lib/status.js';

const V = JSON.parse(readFileSync(new URL('../../host/tests/vectors/lt2.json', import.meta.url)));
const chain = new L.KeyChain(hexToBytes(V.k0));
const HOUR = 3_600_000;
const NOW = 1_800_000_000_000;
const pos = (o) => ({ n: 1, receivedAt: NOW - 12 * 60_000, hasFix: true, lat: 48.7, lon: 21.25, fixTime: NOW / 1000 - 720, haccM: 8, battery: 80,
  mode: 'IDLE', cmdAck: false, cmdSeq: 0, lowBatt: false, quiet: false, quietReason: null, checks: false, nextInS: 3600, nbTotal: 2, ...o });
const tag = (positions, o = {}) => ({ id: 'a', name: 'Car', type: 'vehicle', mark: { color: 'red', symbol: 'stripe' }, chain, positions, lastN: 1, ...o });

setLang('en');

describe('status priority and sentences', () => {
  it('OK: heard 12 min ago, next from next_in', () => {
    const t = tag([pos()]);
    const s = statusOf(t, NOW);
    expect(s.kind).toBe('OK');
    expect(nextAt(t, NOW)).toBe(NOW - 12 * 60_000 + HOUR);
    expect(statusText(t, s, NOW)).toMatch(/^Heard 12 min ago \(\d\d:\d\d\) · next ~/);
  });
  it('SILENT after 30 min past the deadline, with the missed count', () => {
    const t = tag([pos({ receivedAt: NOW - 4 * HOUR })]);
    const s = statusOf(t, NOW);
    expect(s.kind).toBe('SILENT');
    expect(statusText(t, s, NOW)).toBe('Silent for 4 h · expected hourly');
    expect(statusSub(t, s, NOW)).toMatch(/4 reports missed\.$/);
  });
  it('LOST beats SILENT beats LOW_BATTERY; low battery from the flag or <= 20 %', () => {
    expect(statusOf(tag([pos({ mode: 'LOST', nextInS: 600 })]), NOW).kind).toBe('LOST');
    expect(statusOf(tag([pos({ battery: 18 })]), NOW).kind).toBe('LOW_BATTERY');
    expect(statusOf(tag([pos({ lowBatt: true, battery: 90 })]), NOW).kind).toBe('LOW_BATTERY');
    expect(statusOf(tag([pos({ mode: 'TRACK', nextInS: 300 })]), NOW).kind).toBe('TRACKING');
  });
  it('quiet stays quiet until its heartbeat, then it is silent', () => {
    const q = pos({ quiet: true, quietReason: 'zone', nextInS: 86400, receivedAt: NOW - 3 * HOUR });
    expect(statusOf(tag([q]), NOW).kind).toBe('QUIET');
    expect(statusOf(tag([{ ...q, receivedAt: NOW - 25 * HOUR }]), NOW).kind).toBe('SILENT');
  });
  it('sorts Lost and Silent to the top', () => {
    const a = tag([pos()], { id: 'ok' });
    const b = tag([pos({ receivedAt: NOW - 5 * HOUR })], { id: 'silent' });
    const c = tag([pos({ mode: 'LOST', nextInS: 600 })], { id: 'lost' });
    expect(sortTags([a, b, c], NOW).map((x) => x.id)).toEqual(['lost', 'silent', 'ok']);
  });
});

describe('position sentences are honest about the web version', () => {
  it('GPS with accuracy, last GPS when old, no area estimate on the web', () => {
    expect(positionText(pos(), true, NOW)).toBe('GPS ±8 m · 48.70000, 21.25000');
    expect(positionText(pos({ receivedAt: NOW - 3 * HOUR, fixTime: NOW / 1000 - 3 * 3600 }), true, NOW)).toMatch(/^Last GPS 3 h ago \((yesterday )?\d\d:\d\d\) · /);
    expect(positionText(pos({ hasFix: false, fixTime: 0, nbTotal: 3 }), true, NOW)).toBe('No GPS · area estimate is not available on the web');
    expect(positionText(pos({ hasFix: false, fixTime: 0, nbTotal: 0 }), true, NOW)).toBe('No GPS · no repeater heard');
    expect(positionText(null)).toBe('No position yet');
  });
});

describe('slots of the anchor (0.10.0): two times', () => {
  const q = (o) => pos({ n: 201, quiet: true, quietReason: 'zone', anchorDelta: 1, nextInS: 28800, receivedAt: NOW - 60_000, ...o });
  const anchor = { a: { n: 201, t0: NOW - 60_000 }, cands: [], lastN: 201, seen: {}, known: true };
  const slotOffs = (n, baseS, count) => Q.slotOffsets(Q.slotKey(chain.cmd(L.epoch(n)), n), baseS, count);
  it('computes the next slot from the anchor\'s grid and shows it before the heartbeat', () => {
    const t = tag([q()], { lastN: 201, intervalMin: 60, anchor });
    const plan = checkPlan(t);
    const offs = slotOffs(201, 3600, 12);
    expect(plan.offsetsS.slice(0, 3)).toEqual(offs.slice(0, 3));
    expect(nextCheck(plan, NOW).at).toBe(NOW - 60_000 + offs[0] * 1000);
    const s = statusOf(t, NOW);
    expect(s.nextCheckAt).toBe(NOW - 60_000 + offs[0] * 1000);
    expect(s.nextAt).toBe(NOW - 60_000 + 28800_000);
    expect(queuedText(t, 'BEEP', s, NOW)).toMatch(/^Beep goes out at the next check, /);
    expect(plan.checkS).toBe(30);
  });
  it('listening at checks: check_s from the backup, 30 s when it has none', () => {
    expect(checkSOf(tag([q()], { extra: {} }))).toBe(30);
    expect(checkSOf(tag([q()], { extra: { check_s: 30 } }))).toBe(30);
    expect(checkSOf(tag([q()], { extra: { check_s: 0 } }))).toBe(0);
  });
  it('without a known interval there is no check time, only the heartbeat', () => {
    const t = tag([q()], { lastN: 201, anchor });
    expect(checkPlan(t)).toBeNull();
    expect(statusOf(t, NOW).nextCheckAt).toBeNull();
  });
  it('infers the interval from a normal IDLE report', () => {
    expect(inferIntervalMin([pos({ nextInS: 3600 })])).toBe(60);
    expect(inferIntervalMin([pos({ nextInS: 1800 })])).toBe(30);
    expect(inferIntervalMin([pos({ nextInS: 777 })])).toBeNull();
    expect(inferIntervalMin([pos({ nextInS: 3600 }), q()])).toBe(60);
  });
  it('0.7.3 report every 3rd wake-up: checks between normal reports, next report at next_in', () => {
    const p = pos({ n: 201, anchorDelta: 1, nextInS: 10800, receivedAt: NOW - 60_000 });
    const t = tag([p], { lastN: 201, intervalMin: 60, extra: { report_every: 3 }, anchor });
    expect(reportEveryOf(t)).toBe(3);
    const offs = slotOffs(201, 3600, 12);
    const plan = checkPlan(t);
    expect(plan.offsetsS.slice(0, 12)).toEqual(offs);
    const s = statusOf(t, NOW);
    expect(s.kind).toBe('OK');
    expect(s.nextCheckAt).toBe(NOW - 60_000 + offs[0] * 1000);
    expect(s.nextAt).toBe(NOW - 60_000 + 10800_000);
    expect(queuedText(t, 'BEEP', s, NOW)).toMatch(/^Beep goes out at the next check, /);
    // no anchor: no slot time ("schedule not known"), and effectText does not claim "with the next report"
    const noAnchor = tag([p], { lastN: 201, intervalMin: 60 });
    expect(checkPlan(noAnchor, NOW)).toBeNull();
    expect(scheduleUnknown(noAnchor, NOW)).toBe(true);
    expect(effectText(noAnchor, statusOf(noAnchor, NOW), NOW)).toMatch(/^Listens on its check schedule/);
    // Quiet Mesh 12 h hold without a known wake-up interval prompts to set the interval below
    const hold12h = tag([pos({ n: 201, anchorDelta: 1, nextInS: 12 * 3600, receivedAt: NOW - 60_000 })], { lastN: 201, anchor });
    expect(intervalMinOf(hold12h)).toBeNull();
    expect(effectText(hold12h, statusOf(hold12h, NOW), NOW)).toMatch(/^Set the interval below to show hourly listen times/);
    // the interval inferred from next_in is the report period: divided by report_every
    expect(intervalMinOf(tag([p], { extra: { report_every: 3 } }))).toBe(60);
    expect(reportEveryOf(tag([p], { extra: { report_every: 'x' } }))).toBe(1);
    // honest schedule display: unconfirmed candidate hides checkPlan & marks scheduleUnknown
    const ambig = tag([p], { lastN: 202, intervalMin: 60, anchor: { ...anchor, cands: [{ n: 202, t0: NOW - 30_000 }] } });
    expect(checkPlan(ambig, NOW)).toBeNull();
    expect(scheduleUnknown(ambig, NOW)).toBe(true);
    // the claim runs out half an interval after the announced next report (formal model S21): "schedule not known"
    const late = NOW + 10800_000 + 1800_000 - 60_000;
    expect(checkPlan(t, late)).not.toBeNull();
    expect(scheduleUnknown(t, late)).toBe(false);
    expect(checkPlan(t, late + 1)).toBeNull();
    expect(scheduleUnknown(t, late + 1)).toBe(true);
    // NEAR tag with live ACK waits for hold + period + 30 min before SILENT
    const nearAcked = tag([pos({ n: 205, j: 9, receivedAt: NOW - 4 * HOUR })], {
      lastN: 205, intervalMin: 60, lastAck: { n: 205, at: NOW - 4 * HOUR, hold: 4, form: 'near', live: true },
    });
    expect(statusOf(nearAcked, NOW).kind).toBe('OK');
    // modeUntil expiry returns nextAt on the IDLE schedule
    const ended = tag([pos({ n: 206, mode: 'LOST', nextInS: 600, receivedAt: NOW - 2 * HOUR })], {
      lastN: 206, intervalMin: 60, modeUntil: NOW - 60_000,
    });
    expect(nextAt(ended, NOW)).toBe(NOW - 60_000 + HOUR);
  });
  it('a parked tag says so', () => {
    const t = tag([q({ quietReason: 'parked' })], { lastN: 201, intervalMin: 60 });
    expect(statusText(t, statusOf(t, NOW), NOW)).toMatch(/^Parked, not moving/);
  });
});

describe('command slips and timeline', () => {
  it('waiting, failed and confirmed', () => {
    const t = tag([pos()], { pending: { kind: 'BEEP', seq: 3, queuedAt: NOW } });
    expect(slip(t, statusOf(t, NOW), NOW).state).toBe('wait');
    t.pending.notConfirmed = true;
    expect(slip(t, statusOf(t, NOW), NOW).text).toMatch(/not confirmed/);
    const c = tag([pos()], { lastCommand: { kind: 'BEEP', confirmedAt: NOW - 60_000 } });
    expect(slip(c, statusOf(c, NOW), NOW).state).toBe('done');
    // tag 0.12.0 took it but does not know the command: failed, not supported
    const r = tag([pos()], { lastCommand: { kind: 'BEEP', confirmedAt: NOW - 600_000 }, lastExpired: { kind: 'BEEP', at: NOW - 60_000, why: 'refused' } });
    expect(slip(r, statusOf(r, NOW), NOW)).toMatchObject({ state: 'fail' });
    expect(slip(r, statusOf(r, NOW), NOW).text).toMatch(/does not support/);
  });
  it('collapses long stretches into one row: quiet after a quiet report, a gap otherwise', () => {
    const ps = [pos({ n: 1, receivedAt: NOW - 10 * HOUR }), pos({ n: 2, receivedAt: NOW - 9 * HOUR, quiet: true, quietReason: 'owner' }), pos({ n: 3, receivedAt: NOW - 2 * HOUR }), pos({ n: 4, receivedAt: NOW - 1 * HOUR })];
    const items = timelineDays(tag(ps), NOW).flatMap((d) => d.items).map((i) => i.type);
    expect(items).toContain('quiet');
    expect(items.filter((x) => x === 'report')).toHaveLength(4);
  });
});

describe('battery at 10 % or below', () => {
  it('is its own critical state, above low battery, below silent', () => {
    const t = tag([pos({ battery: 9, lowBatt: true })]);
    const s = statusOf(t, NOW);
    expect(s.kind).toBe('BATTERY_CRITICAL');
    expect(statusText(t, s, NOW)).toBe('Battery 9 % · almost empty');
    expect(statusSub(t, s, NOW)).toMatch(/Charge it now/);
    expect(statusOf(tag([pos({ battery: 10 })]), NOW).kind).toBe('BATTERY_CRITICAL');
    expect(statusOf(tag([pos({ battery: 11 })]), NOW).kind).toBe('LOW_BATTERY');
    const low = tag([pos({ battery: 15 })], { id: 'b' });
    expect(sortTags([low, t], NOW)[0]).toBe(t);
  });
  it('a silent tag whose last report said 8 % has probably run out', () => {
    const t = tag([pos({ battery: 8, receivedAt: NOW - 4 * HOUR })]);
    const s = statusOf(t, NOW);
    expect(s.kind).toBe('SILENT');
    expect(statusSub(t, s, NOW)).toMatch(/battery at 8 %\. It has probably run out\./);
  });
});

describe('LT3: the tag states its IDLE config, the app does not guess it', () => {
  it('interval, report_every and check_s come from the newest report that carries them', () => {
    const t = tag([pos({ n: 1, schedIntervalMin: 30, schedReportEvery: 4, checkS: 45 })], { intervalMin: 60, extra: { report_every: 1, check_s: 20 } });
    expect(intervalMinOf(t)).toBe(30);
    expect(reportEveryOf(t)).toBe(4);
    expect(checkSOf(t)).toBe(45);
    // a report without sched_cfg (0) or check_s (unknown) leaves the app's own values
    const old = tag([pos({ n: 1 })], { intervalMin: 60, extra: { report_every: 2, check_s: 20 } });
    expect([intervalMinOf(old), reportEveryOf(old), checkSOf(old)]).toEqual([60, 2, 20]);
    // newer report wins
    const two = tag([pos({ n: 1, schedIntervalMin: 30, schedReportEvery: 4, checkS: 45 }), pos({ n: 2, schedIntervalMin: 15, schedReportEvery: 1, checkS: 0 })]);
    expect([intervalMinOf(two), reportEveryOf(two), checkSOf(two)]).toEqual([15, 1, 0]);
  });
  it('a NEAR hello this browser did not ACK: silent only after the hold the tag says it has left', () => {
    const p = pos({ n: 9, j: 9, receivedAt: NOW - 5 * HOUR, holdLeftQ: 40, schedIntervalMin: 60, schedReportEvery: 1 }); // 10 h left
    expect(statusOf(tag([p], { lastN: 9 }), NOW).kind).not.toBe('SILENT');
    expect(statusOf(tag([{ ...p, holdLeftQ: 0 }], { lastN: 9 }), NOW).kind).toBe('SILENT');
  });
  it('F15: the tag\'s own link bits decide the silence deadline', () => {
    // a flood copy (j 0) of a tag that says NEAR in its link bits: the hold counts as for a hello
    const p = pos({ n: 9, j: 0, link: 'NEAR', receivedAt: NOW - 5 * HOUR, holdLeftQ: 40, schedIntervalMin: 60, schedReportEvery: 1 });
    expect(statusOf(tag([p], { lastN: 9 }), NOW).kind).not.toBe('SILENT');
    expect(statusOf(tag([{ ...p, link: 'FAR' }], { lastN: 9 }), NOW).kind).toBe('SILENT');
    // ROUTED in the link bits: one check interval more, as for a copy 11
    const r = pos({ n: 9, j: 0, link: 'ROUTED', receivedAt: NOW - 5 * HOUR, schedIntervalMin: 60, schedReportEvery: 1 });
    expect(silentAt(tag([r], { lastN: 9 }), NOW)).toBe(silentAt(tag([{ ...r, j: 11, link: 'FAR' }], { lastN: 9 }), NOW));
    expect(silentAt(tag([r], { lastN: 9 }), NOW)).toBeGreaterThan(silentAt(tag([{ ...r, link: 'FAR' }], { lastN: 9 }), NOW));
  });
});
