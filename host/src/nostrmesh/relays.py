"""Minimal Nostr relay pool (NIP-01): publish with OK handling and retry, subscriptions.

NIP-42 (optional): with an `auth_signer(challenge, relay_url) -> signed kind 22242 dict` the relay
answers every ["AUTH", challenge] at once, re-sends its subscriptions once the relay accepts it, and
retries a publish the relay refused with `auth-required:` once. Without a signer AUTH is ignored."""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time

from . import fieldlog
from typing import Awaitable, Callable

log = logging.getLogger("nostrmesh.relays")

FINAL_REJECT = ("invalid:", "pow:", "blocked:", "restricted:", "auth-required:")
OnEvent = Callable[[dict, str], Awaitable[None] | None]
AUTH_KIND = 22242
NO_EOSE_MAX = 3          # queries in a row without EOSE: the relay counts as one that refuses queries
REFUSES_WAIT_S = 1.0     # such a relay is waited for only this long
RESUB_S, RESUB_MAX_S = 30.0, 900.0  # a standing subscription the relay closed: asked again after this long


def auth_event_signer(seckey: bytes, clock=None):
    """NIP-42 signer for `Relay`: kind 22242 with the relay URL and the challenge."""
    import os
    import time

    from .nostr import sign_event

    def sign(challenge: str, url: str) -> dict:
        now = int((clock or time.time)())
        return sign_event(seckey, now, AUTH_KIND, [["relay", url], ["challenge", challenge]], "",
                          os.urandom(32)).to_dict()

    return sign


class Relay:
    def __init__(self, url: str, on_event: OnEvent | None = None, connect=None, auth_signer=None):
        self.url = url
        self.auth_signer = auth_signer
        self.authed = asyncio.Event()
        self.on_event = on_event
        self.subs: dict[str, list[dict]] = {}
        self._ws = None
        self._connected = asyncio.Event()
        self._oks: dict[str, asyncio.Future] = {}
        self._connect = connect
        self._task: asyncio.Task | None = None
        self._queries: dict[str, tuple[list, asyncio.Future]] = {}
        self._no_eose = 0  # query_eose() calls in a row without EOSE (CLOSED counts as NO_EOSE_MAX)
        self._resub: dict[str, asyncio.Task] = {}
        self._resub_s: dict[str, float] = {}

    @property
    def refuses(self) -> bool:
        """The relay answered a query with CLOSED, or did not answer several in a row. One EOSE clears it."""
        return self._no_eose >= NO_EOSE_MAX

    def start(self):
        self._task = asyncio.create_task(self._run())

    async def stop(self):
        for t in (self._task, *self._resub.values()):
            if t:
                t.cancel()
        if self._ws:
            await self._ws.close()

    async def _run(self):
        if self._connect is None:
            from websockets.asyncio.client import connect

            self._connect = connect
        backoff = 2
        while True:
            try:
                async with self._connect(self.url, open_timeout=15, ping_interval=30, max_size=2**20) as ws:
                    self._ws = ws
                    self._connected.set()
                    backoff = 2
                    log.info("connected %s", self.url)
                    fieldlog.ev("relay_up", url=self.url)
                    self._resub_s.clear()
                    for sid, filters in self.subs.items():
                        await ws.send(json.dumps(["REQ", sid, *filters]))
                    async for raw in ws:
                        await self._handle(raw)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("%s: %s", self.url, e)
                fieldlog.ev("relay_down", url=self.url, why=str(e)[:160])
            self._connected.clear()
            self.authed.clear()
            self._ws = None
            for f in self._oks.values():
                if not f.done():
                    f.set_result((False, "error: disconnected"))
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 120)

    async def _handle(self, raw):
        try:
            msg = json.loads(raw)
        except ValueError:
            return
        if not isinstance(msg, list) or not msg:
            return
        if msg[0] == "AUTH" and len(msg) >= 2 and isinstance(msg[1], str):
            await self._auth(msg[1])
        elif msg[0] == "OK" and len(msg) >= 3:
            f = self._oks.pop(msg[1], None)
            if f and not f.done():
                f.set_result((bool(msg[2]), msg[3] if len(msg) > 3 else ""))
        elif msg[0] in ("EVENT", "EOSE", "CLOSED") and len(msg) >= 2 and msg[1] in self._queries:
            got, fut = self._queries[msg[1]]
            if msg[0] == "EVENT" and len(msg) >= 3 and isinstance(msg[2], dict):
                got.append(msg[2])
            elif not fut.done():
                fut.set_result(msg[0])  # "EOSE" or "CLOSED"
        elif msg[0] == "EVENT" and len(msg) >= 3 and isinstance(msg[2], dict) and self.on_event:
            try:
                r = self.on_event(msg[2], self.url)
                if asyncio.iscoroutine(r):
                    await r
            except Exception:
                log.exception("%s: event handler error (ignored to keep relay session alive)", self.url)
        elif msg[0] == "EOSE" and len(msg) >= 2:
            self._resub_s.pop(msg[1], None)
        elif msg[0] in ("NOTICE", "CLOSED"):
            log.info("%s %s", self.url, msg)
            if msg[0] == "CLOSED" and len(msg) >= 2 and msg[1] in self.subs and msg[1] not in self._resub:
                self._resub[msg[1]] = asyncio.create_task(self._resubscribe(msg[1], self._ws))

    async def _resubscribe(self, sid: str, ws) -> None:
        """A relay ended a standing subscription (restart, limit): ask again on the same connection, each time later
        until it answers with EOSE. A new connection asks for all of them anyway."""
        delay = self._resub_s.get(sid, RESUB_S)
        self._resub_s[sid] = min(delay * 2, RESUB_MAX_S)
        try:
            await asyncio.sleep(delay)
        finally:
            self._resub.pop(sid, None)
        if ws is not None and self._ws is ws and sid in self.subs:
            try:
                await ws.send(json.dumps(["REQ", sid, *self.subs[sid]]))
            except Exception as e:  # noqa: BLE001
                log.warning("%s REQ failed: %s", self.url, e)

    async def _auth(self, challenge: str):
        if self.auth_signer is None or self._ws is None or len(challenge) > 256:
            return
        ev = self.auth_signer(challenge, self.url)
        fut = asyncio.get_running_loop().create_future()
        self._oks[ev["id"]] = fut

        async def wait_ok():
            try:
                ok, msg = await asyncio.wait_for(fut, 10)
            except asyncio.TimeoutError:
                self._oks.pop(ev["id"], None)
                return
            if ok:
                self.authed.set()
                log.info("%s: authenticated (NIP-42)", self.url)
                for sid, filters in self.subs.items():  # a relay may have CLOSED them with auth-required
                    if self._ws is not None:
                        await self._ws.send(json.dumps(["REQ", sid, *filters]))
            else:
                log.warning("%s: AUTH refused: %s", self.url, msg)

        try:
            await self._ws.send(json.dumps(["AUTH", ev], separators=(",", ":")))
        except Exception as e:  # noqa: BLE001
            log.warning("%s AUTH failed: %s", self.url, e)
            return
        asyncio.create_task(wait_ok())

    async def publish(self, event: dict, timeout: float = 15.0) -> tuple[bool, str]:
        res = await self._publish(event, timeout)
        if not res[0] and res[1].startswith("auth-required:") and self.auth_signer is not None:
            try:
                await asyncio.wait_for(self.authed.wait(), 10)
            except asyncio.TimeoutError:
                return res
            res = await self._publish(event, timeout)
        return res

    async def _publish(self, event: dict, timeout: float = 15.0) -> tuple[bool, str]:
        try:
            await asyncio.wait_for(self._connected.wait(), timeout)
        except asyncio.TimeoutError:
            return False, "error: not connected"
        fut = asyncio.get_running_loop().create_future()
        self._oks[event["id"]] = fut
        try:
            await self._ws.send(json.dumps(["EVENT", event], separators=(",", ":"), ensure_ascii=False))
            return await asyncio.wait_for(fut, timeout)
        except Exception as e:  # noqa: BLE001
            self._oks.pop(event["id"], None)
            return False, f"error: {e}"

    async def query(self, filters: list[dict], timeout: float = 6.0) -> list[dict]:
        """One-shot REQ on the live connection: events until EOSE (or timeout), then CLOSE."""
        try:
            await asyncio.wait_for(self._connected.wait(), timeout)
        except asyncio.TimeoutError:
            return []
        sid = "nm-q" + secrets.token_hex(4)
        got: list = []
        fut = asyncio.get_running_loop().create_future()
        self._queries[sid] = (got, fut)
        try:
            await self._ws.send(json.dumps(["REQ", sid, *filters]))
            await asyncio.wait_for(fut, timeout)
        except Exception:  # noqa: BLE001
            pass
        finally:
            self._queries.pop(sid, None)
            try:
                if self._ws is not None:
                    await self._ws.send(json.dumps(["CLOSE", sid]))
            except Exception:  # noqa: BLE001
                pass
        return got

    async def query_eose(self, filters: list[dict], timeout: float = 6.0) -> tuple[list[dict], bool]:
        """As query(), and whether the relay answered with EOSE in time (False: not connected, timeout,
        CLOSED). A relay that refuses queries (`refuses`) is still asked, but waited for only shortly."""
        if self.refuses:
            timeout = min(timeout, REFUSES_WAIT_S)
        try:
            await asyncio.wait_for(self._connected.wait(), timeout)
        except asyncio.TimeoutError:
            return [], False
        sid = "nm-q" + secrets.token_hex(4)
        got: list = []
        fut = asyncio.get_running_loop().create_future()
        self._queries[sid] = (got, fut)
        ok = False
        try:
            await self._ws.send(json.dumps(["REQ", sid, *filters]))
            ok = await asyncio.wait_for(fut, timeout) != "CLOSED"
            self._no_eose = 0 if ok else NO_EOSE_MAX
        except asyncio.TimeoutError:
            self._no_eose += 1
        except Exception:  # noqa: BLE001
            ok = False
        finally:
            self._queries.pop(sid, None)
            try:
                if self._ws is not None:
                    await self._ws.send(json.dumps(["CLOSE", sid]))
            except Exception:  # noqa: BLE001
                pass
        return got, ok

    async def subscribe(self, sid: str, filters: list[dict]):
        self.subs[sid] = filters
        if self._ws is not None:
            try:
                await self._ws.send(json.dumps(["REQ", sid, *filters]))
            except Exception as e:  # noqa: BLE001
                log.warning("%s REQ failed: %s", self.url, e)


class RelayPool:
    def __init__(self, publish: list[str], subscribe: list[str] | None = None, on_event: OnEvent | None = None,
                 retry_delays=(5, 30, 120, 600), connect=None, auth_signer=None):
        self._connect = connect
        self.auth_signer = auth_signer
        urls = list(dict.fromkeys(list(publish) + list(subscribe or [])))
        self.relays = {u: Relay(u, on_event, connect, auth_signer) for u in urls}
        self.publish_urls = list(publish)
        self.subscribe_urls = list(subscribe or [])
        self.retry_delays = retry_delays

    def start(self):
        for r in self.relays.values():
            r.start()

    async def stop(self):
        for r in self.relays.values():
            await r.stop()

    async def publish(self, event: dict, retry: bool = True) -> dict[str, tuple[bool, str]]:
        """Publish to every publish relay; retries transient failures in place (not with retry=False,
        for ephemeral events that are useless late). `duplicate:` is success."""

        async def one(url):
            relay = self.relays[url]
            res = (False, "")
            tries, t0 = 0, time.time()
            try:
                for delay in (0, *self.retry_delays) if retry else (0,):
                    if delay:
                        await asyncio.sleep(delay)
                    tries += 1
                    t1 = time.time()
                    res = await relay.publish(event)
                    ok, msg = res
                    if ok or msg.startswith("duplicate:"):
                        res = (True, msg)
                        return res
                    if msg.startswith(FINAL_REJECT):
                        return res
                return res
            finally:
                fieldlog.ev("publish", id=event.get("id"), kind=event.get("kind"), url=url, ok=res[0], msg=res[1][:160] or None,
                            ms=round((time.time() - t1) * 1000) if tries else None,
                            total_s=round(time.time() - t0, 3), tries=tries)

        results = await asyncio.gather(*(one(u) for u in self.publish_urls))
        return dict(zip(self.publish_urls, results))

    async def query(self, filters: list[dict], timeout: float = 6.0) -> list[dict]:
        """Events matching `filters` from every subscribe relay (deduplicated by id)."""
        res = await asyncio.gather(*(self.relays[u].query(filters, timeout) for u in self.subscribe_urls))
        seen, out = set(), []
        for evs in res:
            for e in evs:
                if isinstance(e, dict) and e.get("id") not in seen:
                    seen.add(e.get("id"))
                    out.append(e)
        return out

    async def query_eose(self, filters: list[dict], timeout: float = 6.0) -> tuple[list[dict], bool]:
        """Events from the connected subscribe relays, and True only when at least one of them answered with EOSE
        and every other one refuses queries (Relay.refuses): one such relay must not block the callers for good."""
        live = [u for u in self.subscribe_urls if self.relays[u]._connected.is_set()]
        res = await asyncio.gather(*(self.relays[u].query_eose(filters, timeout) for u in live))
        seen, out = set(), []
        for evs, _ in res:
            for e in evs:
                if isinstance(e, dict) and e.get("id") not in seen:
                    seen.add(e.get("id"))
                    out.append(e)
        return out, any(ok for _, ok in res) and all(ok or self.relays[u].refuses for u, (_, ok) in zip(live, res))

    async def wait_connected(self, timeout: float) -> bool:
        """True once a subscribe relay is connected (False: none within `timeout`)."""
        waits = [asyncio.ensure_future(self.relays[u]._connected.wait()) for u in self.subscribe_urls]
        if not waits:
            return False
        try:
            done, _ = await asyncio.wait(waits, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for w in waits:
                w.cancel()
        return bool(done)

    async def publish_once(self, event: dict, urls: list[str], timeout: float = 15.0) -> dict[str, tuple[bool, str]]:
        """Publish to relays outside the pool over a short-lived connection each, no retry."""

        async def one(url):
            r = Relay(url, connect=self._connect, auth_signer=self.auth_signer)
            r.start()
            t0 = time.time()
            ok, msg = False, "error: cancelled"
            try:
                ok, msg = await r.publish(event, timeout)
                return (ok or msg.startswith("duplicate:")), msg
            finally:
                fieldlog.ev("publish", id=event.get("id"), kind=event.get("kind"), url=url, ok=ok, msg=msg[:160] or None,
                            ms=round((time.time() - t0) * 1000), tries=1, once=True)
                await r.stop()

        res = await asyncio.gather(*(one(u) for u in urls), return_exceptions=True)
        return {u: (r if isinstance(r, tuple) else (False, f"error: {r}")) for u, r in zip(urls, res)}

    async def subscribe(self, sid: str, filters: list[dict]):
        for u in self.subscribe_urls:
            await self.relays[u].subscribe(sid, filters)
