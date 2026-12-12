import { describe, expect, it } from 'vitest';
import { buildCommand, TRACK_MAX_MIN, TRACK_MIN, trackCapAfterMin, trackHitsCap, trackReports } from '../src/lib/mailbox.js';
import { Command } from '../src/lib/lt2.js';
import { nextChance, slip } from '../src/lib/status.js';

describe('Track: how often and how long', () => {
  it('carries the duration in SET_MODE (u16 duration_min after u16 interval_s)', () => {
    const want = Command.setMode(3, 1, 600, 240);
    expect([...buildCommand('TRACK', 3, 600, 240)]).toEqual([...want]);
    // one tap: every 5 min for 1 h
    expect([...buildCommand('TRACK', 3)]).toEqual([...Command.setMode(3, 1, 300, TRACK_MIN)]);
    expect([...buildCommand('TRACK', 3, 600, 240)]).not.toEqual([...buildCommand('TRACK', 3, 600)]);
  });
  it('counts reports and warns before the daily limit', () => {
    expect(trackReports(300, 60)).toBe(12);
    expect(trackReports(60, 60)).toBe(30);
    expect(trackHitsCap(300, 720)).toBe(false);
    expect(trackHitsCap(300, 1440)).toBe(true);
    expect(trackCapAfterMin(300, 1440)).toBe(800);
    expect(trackCapAfterMin(1800, 1440)).toBe(null);
  });
  it('the slip says the chosen duration', () => {
    const tag = { name: 'Car', pending: { kind: 'TRACK', seq: 3, queuedAt: 0, intervalS: 600, durationMin: 240 }, positions: [] };
    expect(slip(tag, { kind: 'WAITING' }, 1000).text).toContain('Track 4 h, every 10 min');
  });
  it('a custom run of 45 days still fits duration_min', () => {
    expect(TRACK_MAX_MIN).toBe(64800);
    expect([...buildCommand('TRACK', 3, 1800, TRACK_MAX_MIN)]).toEqual([...Command.setMode(3, 1, 1800, 64800)]);
  });
  it('a report due in the past moves the command to the next period (0.6.4)', () => {
    const now = 1_800_000_000_000, min = 60_000;
    const tag = { name: 'Car', modeIntervalS: 1800, modeUntil: now + 600 * min,
      positions: [{ n: 5, receivedAt: now - 50 * min, mode: 'TRACK', nextInS: 1500, hasFix: false }] };
    expect(nextChance(tag, now - 25 * min, now)).toBe(now + 5 * min);
    expect(nextChance(tag, now + 3 * min, now)).toBe(now + 3 * min);
  });
});
