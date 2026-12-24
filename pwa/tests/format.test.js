import { afterAll, describe, expect, it } from 'vitest';
import { setLang } from '../src/lib/i18n.js';
import { agoAt, at, clock, date, heardRow, utcLooksWrong } from '../src/lib/format.js';

// local times, so the test holds in any time zone
const NOW = new Date(2026, 10, 16, 18, 0).getTime(); // Mon 16 Nov 2026, 18:00
const today = new Date(2026, 10, 16, 14, 32).getTime();
const yesterday = new Date(2026, 10, 15, 23, 10).getTime();
const older = new Date(2026, 10, 13, 9, 5).getTime(); // Fri 13 Nov
const lastYear = new Date(2025, 11, 30, 7, 0).getTime();

afterAll(() => setLang('en'));

describe('past times: clock time, with the day when not today', () => {
  it('English', () => {
    setLang('en');
    expect(at(today, NOW)).toBe('14:32');
    expect(at(yesterday, NOW)).toBe('yesterday 23:10');
    expect(at(older, NOW)).toBe('Fri 13/11 09:05');
    expect(at(lastYear, NOW)).toMatch(/30\/12\/2025 07:00$/);
    expect(agoAt(today, NOW)).toBe('3 h ago (14:32)');
    expect(agoAt(yesterday, NOW)).toBe('18 h ago (yesterday 23:10)');
    expect(agoAt(older, NOW)).toBe('3 days ago (Fri 13/11 09:05)');
  });
  it('Slovak', async () => {
    await setLang('sk');
    expect(at(today, NOW)).toBe('14:32');
    expect(at(yesterday, NOW)).toBe('včera 23:10');
    expect(at(older, NOW)).toBe('pi 13. 11. 09:05');
    expect(date(lastYear, NOW)).toMatch(/30\. 12\. 2025$/);
    expect(agoAt(today, NOW)).toBe('pred 3 h (14:32)');
    expect(agoAt(new Date(2026, 10, 16, 17, 48).getTime(), NOW)).toBe('pred 12 min (17:48)');
  });
  it('just after midnight, a time before midnight is yesterday', () => {
    setLang('en');
    const n = new Date(2026, 10, 16, 0, 5).getTime();
    expect(at(new Date(2026, 10, 15, 23, 55).getTime(), n)).toBe('yesterday 23:55');
    expect(at(new Date(2026, 10, 14, 23, 55).getTime(), n)).toBe('Sat 14/11 23:55');
  });
});

describe('list rows: relative under an hour, then the clock time', () => {
  const MIN = 60_000;
  it('English', () => {
    setLang('en');
    expect(heardRow(NOW - 12 * MIN, NOW)).toBe('Heard 12 min ago');
    expect(heardRow(NOW - 59 * MIN, NOW)).toBe('Heard 59 min ago');
    expect(heardRow(NOW - 60 * MIN, NOW)).toBe('Heard at 17:00');
    expect(heardRow(today, NOW)).toBe('Heard at 14:32');
    expect(heardRow(yesterday, NOW)).toBe('Heard yesterday 23:10');
    expect(heardRow(older, NOW)).toBe('Heard Fri 13/11 09:05');
  });
  it('Slovak', async () => {
    await setLang('sk');
    expect(heardRow(NOW - 12 * MIN, NOW)).toBe('Zachytené pred 12 min');
    expect(heardRow(today, NOW)).toBe('Zachytené o 14:32');
    expect(heardRow(yesterday, NOW)).toBe('Zachytené včera 23:10');
    expect(heardRow(older, NOW)).toBe('Zachytené pi 13. 11. 09:05');
  });
  it('across midnight', () => {
    setLang('en');
    const n = new Date(2026, 10, 16, 0, 5).getTime();
    expect(heardRow(new Date(2026, 10, 15, 23, 55).getTime(), n)).toBe('Heard 10 min ago');
    expect(heardRow(new Date(2026, 10, 15, 22, 55).getTime(), n)).toBe('Heard yesterday 22:55');
  });
});

describe('the next day', () => {
  // the night the clocks change has 23 or 25 hours; the dates are local, so this bites in every zone with such a night
  it('is "tomorrow" by the calendar, not 24 hours on', async () => {
    await setLang('en');
    for (const [y, m, d] of [[2026, 2, 28], [2026, 9, 24], [2026, 9, 25], [2026, 10, 16]]) {
      for (const h of [0, 12, 23]) {
        const now = new Date(y, m, d, h, 30).getTime();
        expect(clock(new Date(y, m, d + 1, 8, 0).getTime(), now)).toBe('08:00 tomorrow');
        expect(clock(new Date(y, m, d + 2, 0, 10).getTime(), now)).not.toContain('tomorrow');
      }
    }
  });
});

describe('a browser that reports UTC', () => {
  it('is worth a note only where UTC is unlikely to be the real time zone', () => {
    expect(utcLooksWrong([0, 0], ['sk-SK', 'en'])).toBe(true);
    expect(utcLooksWrong([0, 0], ['en-US'])).toBe(true);     // what a browser that hides its zone reports
    expect(utcLooksWrong([-60, -120], ['sk-SK'])).toBe(false);
    expect(utcLooksWrong([0, -60], ['en-GB'])).toBe(false);  // London: summer time gives the zone away
    expect(utcLooksWrong([0, 0], ['is-IS'])).toBe(false);    // Iceland has UTC all year
  });
});
