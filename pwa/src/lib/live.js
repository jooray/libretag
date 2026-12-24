// Live subscriptions, one per relay, so that one the relay did not take, or a relay that was down when the page
// opened, can be opened again later without touching the others.
const KNOWN_MAX = 5000;

/**
 * Sends `filters` (a list) as one REQ to each relay and passes every new event to `onevent` once.
 * renew() opens it again on the relays where it is not running; close() ends all of them.
 */
export class LiveSub {
  constructor(pool, relays, filters, onevent) {
    this.pool = pool;
    this.relays = relays;
    this.filters = filters;
    this.onevent = onevent;
    this.known = new Set();
    this.subs = new Map(); // url -> the running subscription
    this.renew();
  }

  renew() {
    for (const url of this.relays) if (!this.subs.has(url)) this._open(url);
  }

  _open(url) {
    const entry = {};
    this.subs.set(url, entry);
    // several filters for one relay: nostr-tools takes one filter per request and groups the requests by relay
    entry.sub = this.pool.subscribeMap(this.filters.map((filter) => ({ url, filter })), {
      alreadyHaveEvent: (id) => this.known.has(id),
      onevent: (ev) => {
        if (this.known.has(ev.id)) return;
        this.known.add(ev.id);
        if (this.known.size > KNOWN_MAX) this.known.delete(this.known.values().next().value);
        this.onevent(ev);
      },
      // no connection, or the relay refused or closed it: free for the next renew()
      onclose: () => { if (this.subs.get(url) === entry) this.subs.delete(url); },
    });
  }

  close() {
    const all = [...this.subs.values()];
    this.subs.clear();
    for (const e of all) e.sub?.close();
  }
}
