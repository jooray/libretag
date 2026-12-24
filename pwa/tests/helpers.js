import { matchFilters } from 'nostr-tools/filter';

/** pool.ensureRelay of a relay that answers every REQ at once from `events` (a list, or a function giving one). */
export const answering = (events = []) => async (url) => ({
  url, connected: true,
  subscribe(filters, p) {
    const all = typeof events === 'function' ? events(url) : events;
    setTimeout(() => { for (const e of all) if (matchFilters(filters, e)) p.onevent?.(e); p.oneose?.(); }, 0);
    return { close() {} };
  },
});

/** Waits until `ok()` holds. */
export async function until(ok, ms = 30_000) {
  const end = Date.now() + ms;
  while (!(await ok())) {
    if (Date.now() > end) throw new Error('timed out waiting');
    await new Promise((r) => setTimeout(r, 10));
  }
}

/** tools/devrelay.mjs without demo data, as a process of its own. */
export async function startRelay(port = 0) {
  const { spawn } = await import('node:child_process');
  const child = spawn(process.execPath, [new URL('../tools/devrelay.mjs', import.meta.url).pathname, String(port), 'empty'], { stdio: ['ignore', 'pipe', 'inherit'] });
  const url = await new Promise((resolve, reject) => {
    let out = '';
    child.stdout.on('data', (d) => { out += d; const m = out.match(/ws:\/\/127\.0\.0\.1:\d+/); if (m) resolve(m[0]); });
    child.on('exit', () => reject(new Error('the relay did not start')));
  });
  return { url, stop: () => new Promise((r) => { child.on('exit', r); child.kill(); }) };
}
