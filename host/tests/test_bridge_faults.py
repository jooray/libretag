"""Bridges against relays and keys that misbehave: a relay that refuses queries or closes a subscription, notes and
deletions of strangers, a clock that was wrong at the start, a ledger error in the timed loop."""
import asyncio
import base64
import json
import sqlite3

import pytest

from libretag import lt2
from nostrmesh import market, relays, secp
from nostrmesh.nostr import sign_event
from nostrmesh.relays import RelayPool
from test_lt2bridge import (KEYS, T0, CheckPool, RefuseOnce, claim, command, heard, k, mailbox_event, make, make_check, report, run,
                            timed_event)

G = "00112233445566aa"


class FakeWs:
    """A relay: answers a REQ with EOSE, with CLOSED (`closed`), or not at all (`mute`); connecting takes `slow` s."""

    def __init__(self, url, log, slow=0.05, closed=False, mute=False):
        self.url, self.log, self.slow, self.closed, self.mute, self.q = url, log, slow, closed, mute, asyncio.Queue()

    async def __aenter__(self):
        await asyncio.sleep(self.slow)
        return self

    async def __aexit__(self, *a):
        return False

    async def close(self):
        pass

    async def send(self, raw):
        m = json.loads(raw)
        self.log.append((self.url, m))
        if m[0] == "REQ" and not self.mute:
            await self.q.put(json.dumps(["CLOSED", m[1], "error: too many"] if self.closed else ["EOSE", m[1]]))
        elif m[0] == "EVENT":
            await self.q.put(json.dumps(["OK", m[1]["id"], True, ""]))

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self.q.get()


def pool_of(cfg, log):
    return RelayPool(list(cfg), list(cfg), connect=lambda url, **kw: FakeWs(url, log, **cfg[url]))


def sent_note(sk, y, eid, form="1", created_at=T0):
    return sign_event(sk, created_at, lt2.NOSTR_CLAIM_KIND, [["y", y.hex()], ["cmd", form], ["e", eid]], "")


def announcement(sk):
    return sign_event(sk, T0 - 5, market.ANNOUNCE_KIND,
                      [["d", "sk"], ["k", "4244"], ["v", "3"], ["expiration", str(T0 + 86400)]], "")


# ---------------------------------------------------------------- deletions (PROTOCOL.md 4, "Cancelling")


def test_start_load_waits_for_a_relay():
    """pool.start() only starts to connect: the load of the deletions waits for it and completes."""
    async def go():
        log = []
        br = make()
        br.pool = pool_of({"wss://a": {}, "wss://b": {}}, log)
        br.pool.start()
        await br.start()
        await asyncio.sleep(0.5)
        loaded = br.lt2.del_loaded
        await br.stop()
        await br.pool.stop()
        return loaded, [m for _, m in log if m[0] == "REQ" and m[1].startswith("nm-q")]
    loaded, loads = run(go())
    assert loaded and loads and all(m[2]["#k"] == ["4244"] for m in loads)


def test_incomplete_load_is_repeated():
    class Pool2(CheckPool):
        ok = False

        async def query_eose(self, filters, timeout=0):
            evs, _ = await super().query_eose(filters, timeout)
            return evs, self.ok

    async def go():
        pool = Pool2()
        br = make_check(pool)
        await br.start()
        await br.drain()
        first = br.lt2.del_loaded
        pool.ok = True
        await br.refresh_subscriptions()  # the minute tick
        await br.drain()
        await br.stop()
        return first, br.lt2.del_loaded
    assert run(go()) == (False, True)


@pytest.mark.parametrize("bad", [{"closed": True}, {"mute": True}])
def test_a_relay_that_refuses_queries_does_not_block_commands(bad, monkeypatch):
    monkeypatch.setattr(relays, "REFUSES_WAIT_S", 0.05)
    p, pc = report(470), command(470)
    ev = mailbox_event(pc, [p[:4]])

    async def go():
        br = make()
        br.pool = pool_of({"wss://a": {}, "wss://b": bad}, [])
        real = br.pool.query_eose
        br.pool.query_eose = lambda f, timeout: real(f, timeout=0.05)
        br.pool.start()
        await br.start()
        await asyncio.sleep(0.4)
        for _ in range(3):  # a mute relay is left out after three queries
            await br.refresh_subscriptions()
            await asyncio.sleep(0.1)
        await br.on_relay_event(ev.to_dict(), "wss://a")
        br.clock_ref["t"] += 1
        await br.on_datagram(heard(p, 0))
        await br.drain()
        await br.stop()
        await br.pool.stop()
        return [d.payload for d in br.radio.sent]
    assert run(go()) == [pc]


def test_only_refusing_relays_check_nothing():
    async def go():
        pool = pool_of({"wss://a": {"closed": True}}, [])
        pool.start()
        assert await pool.wait_connected(2)
        res = await pool.query_eose([{"kinds": [5]}], timeout=0.2)
        res2 = await pool.query_eose([{"kinds": [5]}], timeout=0.2)
        await pool.stop()
        return res[1], res2[1]
    assert run(go()) == (False, False)


def test_entry_check_asks_only_for_the_authors_deletions():
    p, pc = report(473), command(473)
    ev = mailbox_event(pc, [p[:4]])
    pool = CheckPool()

    async def go():
        br = make_check(pool)
        br.lt2.del_overflow = True
        await br.start()
        await br.on_relay_event(ev.to_dict(), "wss://a")
        await br.drain()
        await br.stop()
    run(go())
    q = [f[0] for f in pool.queries if "#e" in f[0]]
    assert q and all(f["authors"] == [ev.pubkey] and f["#e"] == [ev.id] for f in q)


# ---------------------------------------------------------------- "command sent" notes (PROTOCOL.md 4.1)


def _round(monkeypatch, note_sk=None, when="round", place=0, named=False, peers=(), answer=False, late=False,
           grp=True, forged=False):
    """A command round at one bridge. `when` the note comes: before (the hearing), round or none."""
    monkeypatch.setattr(market, "HINT_WAIT_S", 0.4)
    p, pc, p2 = report(472), command(472), report(473)
    x, me, rival = p[:4], k(901), k(905)
    extra = ([["g", G]] if grp else []) + \
        ([["p", secp.pubkey(note_sk).hex()], ["p", secp.pubkey(me).hex()]] if named else [])
    ev = mailbox_event(pc, [x], extra=extra, created_at=T0 if late else T0 - 100)
    nxt = mailbox_event(command(473), [p2[:4]], extra=[["g", G]] if grp else [])

    async def go():
        br = make(key=me, peers=[secp.pubkey(s).hex() for s in (rival, *peers)], claim_wait_s=0.2, cmd_takeover_s=0.1)
        await br.start()
        if note_sk is not None:
            await br.on_relay_event(announcement(note_sk).to_dict(), "wss://a")
        await br.on_relay_event(nxt.to_dict(), "wss://a")
        if not late:
            await br.on_relay_event(ev.to_dict(), "wss://a")
        if when == "before":
            await br.on_relay_event(sent_note(note_sk, x, ev.id).to_dict(), "wss://a")
        if place:
            await br.on_relay_event(claim(rival, x, 0).to_dict(), "wss://a")
        br.clock_ref["t"] += 1
        await br.on_datagram(heard(p, 1))
        if late:
            await br.on_relay_event(ev.to_dict(), "wss://a")
        await asyncio.sleep(0.08)
        t = asyncio.get_running_loop().time()
        if when == "round":
            await br.on_relay_event(sent_note(note_sk, x, ev.id, created_at=int(br.clock_ref["t"])).to_dict(),
                                    "wss://a")
        if forged:
            false_p = p2[:4] + bytes(57)
            await br.on_relay_event(sign_event(k(77), int(br.clock_ref["t"]) + 1, lt2.NOSTR_REPORT_KIND,
                                               [["y", p2[:4].hex()]], base64.b64encode(false_p).decode()).to_dict(),
                                    "wss://a")
        if answer:
            await asyncio.sleep(0.05)
            br.clock_ref["t"] += 1
            await br.on_datagram(heard(p2, 1))
        while br.lt2.cmd_busy:
            await asyncio.sleep(0.01)
        took = asyncio.get_running_loop().time() - t
        await br.stop()
        return [d.payload for d in br.radio.sent if d.payload == pc], took, br
    sent, took, br = run(go())
    return len(sent), took, br


STRANGER = k(900)


def test_an_announced_stranger_cannot_silence_a_command_before_the_report(monkeypatch):
    sent, took, _ = _round(monkeypatch, STRANGER, "before")
    assert sent == 1 and took < 0.35  # worth nothing: not even a delay


@pytest.mark.parametrize("place", [0, 1])
def test_a_note_of_an_announced_key_only_delays(monkeypatch, place):
    sent, took, _ = _round(monkeypatch, STRANGER, "round", place)
    assert sent == 1 and took >= 0.38 + 0.1 * place  # the runner-up later: it must see the winner's send


@pytest.mark.parametrize("place", [0, 1])
def test_the_tags_answer_confirms_the_note_of_an_announced_key(monkeypatch, place):
    sent, _, br = _round(monkeypatch, STRANGER, "round", place, answer=True)
    x = report(472)[:4]
    assert sent == 0
    assert br.ledger.answered(f"{x.hex()}:{mailbox_event(command(472), [x]).pubkey}")


@pytest.mark.parametrize("place", [0, 1])
@pytest.mark.parametrize("how", ["peer", "named"])
def test_a_trusted_note_during_the_own_round_ends_it(monkeypatch, place, how):
    s = k(902)
    sent, took, _ = _round(monkeypatch, s, "round", place, named=how == "named", peers=[s] if how == "peer" else [])
    assert sent == 0 and took < 0.35


@pytest.mark.parametrize("place", [0, 1])
def test_a_forged_report_from_a_relay_does_not_confirm_a_hint(monkeypatch, place):
    """The y tags of the group's next entry are public: a stranger publishes a 4243 with such an x and random bytes."""
    sent, _, br = _round(monkeypatch, STRANGER, "round", place, forged=True)
    assert sent == 1
    assert br.stats.c["lt_cmd_answered_skip"] == 0


def test_a_late_entry_has_no_delayed_send(monkeypatch):
    """The tag may have an ACK without MORE and stop listening 5 s after it: now or never."""
    sent, took, _ = _round(monkeypatch, STRANGER, "round", 0, late=True)
    assert sent == 1 and took < 0.35
    assert _round(monkeypatch, STRANGER, "round", 1, late=True)[0] == 0


# ---------------------------------------------------------------- a replaced command


def _deletion(ev, n, t):
    return sign_event(lt2.mailbox_sk(KEYS.cmd(lt2.epoch(n)), n), t, 5, [["e", ev.id], ["k", "4244"]], "")


@pytest.mark.parametrize("order", [("new", "del"), ("del", "new"), ("new",)])
@pytest.mark.parametrize("during", ["round", "hint", "answer wait", "refused"])
def test_a_late_replacement_goes_out_instead_of_the_old_command(order, during):
    """The owner replaces a command in its claim round, or after the radio refused it: the apps publish the deletion
    and the new entry together, so either comes first, and the deletion may get lost."""
    p, old, new = report(870), command(870, 1), command(870, 2)

    async def go():
        br = make(radio=RefuseOnce(), claim=False) if during == "refused" else make(key=k(901), claim_wait_s=0.3)
        await br.start()
        # an entry of a group from before the start gets the answer wait
        e1 = mailbox_event(old, [p[:4]], created_at=T0 - 200, extra=[["g", G]] if during == "answer wait" else [])
        await br.on_relay_event(e1.to_dict(), "wss://a")
        br.clock_ref["t"] += 1
        await br.on_datagram(heard(p, 0))
        if during != "refused":
            await asyncio.sleep(0.1)
            if during == "hint":  # the round is won, the send waits because of a stranger's note
                await br.on_relay_event(announcement(STRANGER).to_dict(), "wss://a")
                await br.on_relay_event(sent_note(STRANGER, p[:4], e1.id, created_at=T0 + 1).to_dict(), "wss://a")
            if during != "round":
                await asyncio.sleep(1.0)
            assert br.lt2.cmd_busy
        else:
            await br.drain()
            br.clock_ref["t"] += 8
        assert br.radio.sent == []
        now = int(br.clock_ref["t"])
        evs = {"new": mailbox_event(new, [p[:4]], created_at=now), "del": _deletion(e1, 870, now)}
        for which in order:
            await br.on_relay_event(evs[which].to_dict(), "wss://a")
            if during == "refused":
                await br.drain()
        await br.drain()
        await br.stop()
        return [d.payload for d in br.radio.sent]
    assert run(go()) == [new]


def test_a_replaced_command_does_not_follow_its_replacement(monkeypatch):
    """The old command waits because of a hint; its replacement goes out at once as a late entry, the deletion is lost."""
    monkeypatch.setattr(market, "HINT_WAIT_S", 1.0)
    p, old, new = report(870), command(870, 1), command(870, 2)

    async def go():
        br = make(key=k(901), claim_wait_s=0.2)
        await br.start()
        await br.on_relay_event(announcement(STRANGER).to_dict(), "wss://a")
        e1 = mailbox_event(old, [p[:4]], created_at=T0 - 200)
        await br.on_relay_event(e1.to_dict(), "wss://a")
        br.clock_ref["t"] += 1
        await br.on_datagram(heard(p, 0))
        now = int(br.clock_ref["t"])
        await br.on_relay_event(sent_note(STRANGER, p[:4], e1.id, created_at=now).to_dict(), "wss://a")
        await asyncio.sleep(0.3)
        assert br.lt2.cmd_busy and br.radio.sent == []
        await br.on_relay_event(mailbox_event(new, [p[:4]], created_at=now).to_dict(), "wss://a")
        await asyncio.sleep(0.5)
        first = [d.payload for d in br.radio.sent]
        await br.drain()
        await br.stop()
        return first, [d.payload for d in br.radio.sent]
    assert run(go()) == ([new], [new])


# ---------------------------------------------------------------- the rest


def test_a_ledger_error_does_not_end_the_timed_loop():
    async def go():
        br = make()
        await br.start()
        real, n = br.ledger.mailbox_timed_due, {"c": 0}

        def once(*a):
            n["c"] += 1
            if n["c"] == 1:
                raise sqlite3.OperationalError("database is locked")
            return real(*a)
        br.ledger.mailbox_timed_due = once
        for _ in range(60):
            await asyncio.sleep(0.05)
            if n["c"] > 1:
                break
        done = br._timed_task.done()
        await br.stop()
        return done, n["c"]
    done, calls = run(go())
    assert not done and calls > 1


def test_a_closed_standing_subscription_is_asked_again(monkeypatch):
    monkeypatch.setattr(relays, "RESUB_S", 0.05)

    async def go():
        log = []
        br = make()
        br.pool = pool_of({"wss://a": {"closed": True}}, log)
        br.pool.start()
        await br.start()
        await asyncio.sleep(1.0)
        await br.stop()
        await br.pool.stop()
        return [m[1] for _, m in log if m[0] == "REQ"].count("nm-lt-cmd")
    assert 2 <= run(go()) <= 6  # 0, 0.05, 0.15, 0.35, 0.75 s: later each time


def test_a_clock_behind_at_the_start_refuses_only_for_now():
    p, pc = report(471), command(471)
    ev = mailbox_event(pc, [p[:4]], created_at=T0 - 100)

    async def go():
        br = make(now=T0 - 5 * 86400)  # no RTC: the clock before NTP
        await br.start()
        await br.on_relay_event(ev.to_dict(), "wss://a")
        br.clock_ref["t"] = float(T0)  # NTP
        await br.on_relay_event(ev.to_dict(), "wss://a")  # resent on a reconnect
        br.clock_ref["t"] += 1
        await br.on_datagram(heard(p, 0))
        await br.drain()
        await br.stop()
        return [d.payload for d in br.radio.sent]
    assert run(go()) == [pc]


def test_a_timed_entry_whose_deletions_stay_unchecked_leaves_a_miss_note():
    p, pc = report(474), command(474)
    ev = timed_event(pc, bytes.fromhex("0a0b0c0d"), T0 + 30, p[:4])

    class NoEose(CheckPool):
        async def query_eose(self, filters, timeout=0):
            return [], False

    async def go():
        br = make_check(NoEose(), key=k(906), timed_retry_s=0.01)
        await br.start()
        await br.on_datagram(heard(p, 0))
        await br.on_relay_event(ev.to_dict(), "wss://a")
        await br.drain()
        br.clock_ref["t"] = float(T0 + 30)
        br.lt2.timed_tick(br.clock())
        await br.drain()
        await br.stop()
        return [d.payload for d in br.radio.sent], [e["tags"] for e in br.pool.published]
    sent, tags = run(go())
    assert sent == [] and any(["miss", "blocked"] in t and ["e", ev.id] in t for t in tags)
