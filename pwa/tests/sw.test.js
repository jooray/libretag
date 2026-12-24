// The service worker (src/sw.template.js), run with stand-ins for the browser's objects.
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import { afterEach, describe, expect, it, vi } from 'vitest';

const SRC = readFileSync(new URL('../src/sw.template.js', import.meta.url), 'utf8').replace('__VERSION__', '1').replace('__FILES__', '[]');
function worker(fetch, cached = 'cached page') {
  const on = {};
  const self = { addEventListener: (k, f) => { on[k] = f; }, registration: { scope: 'https://x.test/app/' }, location: { origin: 'https://x.test' } };
  vm.runInNewContext(SRC, { self, caches: { match: async () => cached }, fetch, setTimeout, URL, Response: { error: () => 'error page' }, Promise });
  return (url = 'https://x.test/app/') => { let r; on.fetch({ request: { method: 'GET', url, mode: 'navigate' }, respondWith: (p) => { r = p; } }); return r; };
}
afterEach(() => vi.useRealTimers());

describe('opening the app', () => {
  it('takes the newest page when the network answers', async () => {
    expect(await worker(async () => 'new page')()).toBe('new page');
  });
  it('opens the cached page after 3 s on a network that never answers', async () => {
    vi.useFakeTimers();
    let got = null;
    worker(() => new Promise(() => {}))().then((x) => { got = x; });
    await vi.advanceTimersByTimeAsync(2900);
    expect(got).toBeNull();
    await vi.advanceTimersByTimeAsync(200);
    expect(got).toBe('cached page');
  });
  it('offline: the cached page, or an error when there is none', async () => {
    const down = async () => { throw new Error('offline'); };
    expect(await worker(down)()).toBe('cached page');
    expect(await worker(down, null)()).toBe('error page');
  });
});
