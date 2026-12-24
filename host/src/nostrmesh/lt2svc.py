"""LibreTag LT3 in the universal bridge (PROTOCOL.md 4, 4.1 to 4.3; SPEC 3.2 "Bridges"). Needs no tracker key.

Uplink: a 61 B report P (or a 45 B Wi-Fi or 141 B BLE packet) heard on #libretag (data type 0xFF4C) becomes a kind 4243 event, tags ["y", hex(P[0:4])]
and ["expiration", now + 14 d], content base64(P), signed with a fresh random key. The event is signed and
written to the outbox at hearing time with a not-before time (R21: a crash in the publish delay loses
nothing), then published after 0.3 to 0.8 s for a report heard directly or over 1 or 2 hops with a path and
no untimed command waiting for it, else after 2 to 5 s, unless the same y with the same content is already
on `dedup_min_relays` relays. A frame that the node marks `queued`, or whose receive time is more than
`approx_after_s` old, is published with created_at = now and ["approx", earliest] and never locks or sends
anything (R22). A report heard directly (DIRECT route, or a flood with 0 hops) also gets a kind 4245 receipt.

Arrivals (R36): route types flood, tflood, direct, tdirect; the hop count of a DIRECT arrival is unknown,
so whether it is answered zero-hop or along a path is decided by the entry (`near`, or a `via` with a
stored path). The plan for every ACK and command entry is `libretag.quietmesh.plan`.

Signed mailbox (PROTOCOL.md 4.2): every report commits to the mailbox key of report n; the first live
hearing locks every key that named x at least `anchor_lead_s` before and fits the commitment. Only events
from locked keys go out: untimed entries (known before the report), late entries (at most `late_max_s`
after it), ACK entries, and timed entries whose `via` locked the key.

Commands: route near (zero-hop only), direct (zero-hop or a path of 1 or 2 repeaters), flood (the cheapest
way from where the tag was heard: zero-hop, a path, or a flood in the report's scope), both (flood, and a
fallback after a zero-hop send too). After a zero-hop send with `both` or any path send the bridge waits
`fallback_after_s` (12 s) for an answer, a live report whose x is a y of another untimed entry of the
group; without one it floods the same Pc once with channel data type 0xFF6C (`["fb", "0"]` turns it off; an
entry without `g` gets no fallback, since nothing could tell its answer).
Bridges agree first over Nostr: an ephemeral kind 24244 claim, fewest hops wins, then the lowest
SHA-256(pubkey || x); claims are published without waiting.

ACK entries (["a", "1"], 13 or 26 B): near form zero-hop only, from a bridge that heard that copy directly,
after 100 to 600 ms and only if the same Pa was not heard on air meanwhile; routed form along the reversed
path of a flood heard over 1 to 3 repeaters (after a 2 s claim round, skipped on an "ack sent" note) or
along the path stored for `via`, which is then stored under the new x. Never a flood. A use of a path
record restarts its 48 h and those of its key lock (R33). One live ACK per locked key and report, at most
`acks_per_hour`, a slot of which is reserved before the claim round (a bridge at the cap does not claim);
a command for the same report and window goes `ack_before_cmd_s` after the ACK.
ACK claim round (shared with Bridge.kt and the ZephCore bridge): the claim carries ["a", "1"] and no proof;
claims are kept per (y, ACK or command), so the two never meet in one election. A rival ACK claim counts
from a peer, an announced bridge or a bridge the entry names in "p"; rank (index in p, hops,
SHA-256(pubkey || y)), lowest wins. The best-ranked loser (the runner-up) waits `ack_takeover_s` more and
sends itself when no "ack sent" note for y came since the round began and the copy was heard at most
`ack_live_window_s` ago (the winner failed or went silent); every other loser stays silent. After
each ACK an ephemeral "ack sent" note (kind 24244, ["ack", "1"|"2"], ["e", entry], for a routed one ["hops", n]
and, when n <= 2, ["via", x of the path record it used]; a 3-hop routed ACK is evidence only).

Timed entries (["at", t], ["via", x] per copy of the anchor): sent at `at` by the plan for `via`. A timed
entry counts as sent only after the radio took the frame; it is retried every 2 s until at + 20 s (R20). When
it is not sent, a "miss" note (kind 24244, ["e"], ["g"], ["at"], ["miss", radio|blocked|late|no_path]); no_path
only for an entry that names this bridge in "p".
At most one timed command per `via` per 10 min (not for ACKs) and `timed_per_hour` in all. A blind LOST
entry (["blind", "1"], naming this bridge in "p") floods at `at` in the country scope without `via` heard.

Groups (["g", 16 hex]): a live report whose x is a y of an untimed entry of the group (any route, any hop
count) is the tracker's answer, unless it is a sibling copy of the report a send was for (the same entry as
`via`, within 120 s): the group's remaining timed entries are dropped and a done claim goes out (R34).
An untimed entry of a group whose command already went out for another report (sent here, or by the
bridge that won the claim round) waits `answer_wait_s` (8 s) after its report was heard before it goes: if
the tag executed the command, that report carries CMD_ACK and the owner's app deletes the group's remaining
entries (NIP-09) within a few seconds, so nothing is sent. Without a deletion it goes as before. No timing
guess about the report decides it (formal/lean, section 8).
The runner-up of a command claim round holds back its takeover while such a known send puts the winner in its
answer wait: it decides cmd_takeover_s after the wait ended. A "command sent" note counts whenever it came, also
before the round or before the entry arrived here (kept per entry id), so an entry another bridge already sent
is not sent again.

Cancelling: NIP-09 deletions (kind 5) signed by the entry's own key drop an unsent entry.
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
import logging
import os
import statistics
from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from libretag import quietmesh
from libretag.lt2 import (BLE_P_LEN, WIFI_P_LEN, CMD_P_LEN, NOSTR_CLAIM_KIND, NOSTR_COMMAND_KIND, NOSTR_REPORT_KIND, REPORT_P_LEN,
                          TAG_LEN, channel_key, commit_matches, report_time)
from libretag.meshcore import PAYLOAD_GRP_DATA

from . import bech32, fieldlog, frames, grp, market, secp
from .ledger import MailboxEntry, ReportPath
from .nostr import Event, is_lower_hex, sign_event
from .policy import RateLimit

log = logging.getLogger("nostrmesh.lt2")

REPORT_TTL_S = 14 * 86400
UPLINK_LENS = (REPORT_P_LEN, WIFI_P_LEN, BLE_P_LEN)  # kind 4243: report, Wi-Fi and BLE packets (LT3)
MAX_Y_TAGS = 16          # per mailbox event (one per copy j and a few counters ahead)
MAX_VIA_TAGS = 8         # ["via", x] per timed entry (one per copy of the anchor)
CLAIM_MAX_AGE_S = 30.0
UNKNOWN_HOPS = 255
TIMED_TICK_S = 0.5       # how often the timed scheduler looks for due entries
DELETION_KIND = 5        # NIP-09
MAX_DELETE_IDS = 64      # e tags looked at per deletion
GROUP_HEX = 8            # ["g", 16 lowercase hex]
ACK_AFTER_VIA_S = 120.0  # a sibling copy (same entry as `via`) this soon after `via` is never its answer
BRIDGE_VERSION = "0.9.1"  # announced in kind 38244 (0.8: LT3)
REJECTED_MAX = 4096     # mailbox events already turned down, remembered so a relay's resend is not counted again
DATA_TYPE_RETRY = quietmesh.CHANNEL_DATA_TYPE_RETRY  # 0xFF6C: the fallback send of a command
ACK_LEN = quietmesh.ACK_LEN
ROUTED_ACK_LENS = range(15, ACK_LEN + 1 + quietmesh.ACK_PATH_MAX_HOPS * 3 + 1)  # 13 + 1 + (1 to 3) x hash size 1..3
NOTE_ACK_NEAR, NOTE_ACK_ROUTED = "1", "2"
NOTE_CMD_SENT, NOTE_CMD_FALLBACK = "1", "2"  # "command sent" note: ["cmd", ...] (PROTOCOL.md 4.1)
LT_KEY = channel_key(frames.CHANNEL_LIBRETAG)


def first_hop_key(dg) -> tuple | None:
    """Rate-limit key of a heard #libretag packet: ("direct",) when heard without a repeater we know of (a
    DIRECT arrival or a flood with 0 hops), (hash size, first repeater hash) when the path is reported,
    None when it is not (companion serial: only the global limit applies)."""
    if getattr(dg, "heard_direct", False) or getattr(dg, "hops", None) == 0:
        return ("direct",)
    path = getattr(dg, "path", None)
    if not path:
        return None
    return (getattr(dg, "path_hash_size", 1), bytes(path[0]))


def report_key(p: bytes) -> str:
    """Ledger id of a report: same y and same content <=> same key."""
    return "lt2:" + hashlib.sha256(p).hexdigest()


def claim_score(pubkey_hex: str, x: bytes) -> bytes:
    return hashlib.sha256(bytes.fromhex(pubkey_hex) + x).digest()


def hops_class(hops: int | None) -> str:
    """B6 statistics: 0, 1, 2, 3+, unknown."""
    if hops is None:
        return "unknown"
    return str(hops) if hops <= 2 else "3plus"


def _fresh_key() -> bytes:
    return secp.seckey_from_bytes(os.urandom(32))


def read_bridge_key(value: str) -> bytes | None:
    """[bridge] key: a file holding a hex key or nsec, or the value itself; None when unset."""
    if not value:
        return None
    p = Path(value).expanduser()
    if p.exists():
        value = p.read_text().strip()
    return secp.seckey_from_bytes(bytes.fromhex(bech32.to_hex(value)))


def _pubkey_hex(v: str) -> str | None:
    try:
        return bech32.to_hex(v)
    except (ValueError, KeyError):
        return None


def _b64(content: str) -> bytes | None:
    try:
        return base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error):
        return None


def _y(v) -> bool:
    return isinstance(v, str) and is_lower_hex(v, TAG_LEN)


def _ascii_uint(v) -> bool:
    return isinstance(v, str) and len(v) > 0 and v.isascii() and v.isdigit()


def _g(v) -> bool:
    return isinstance(v, str) and is_lower_hex(v, GROUP_HEX)


def arrival(dg) -> dict | None:
    """How a datagram arrived, as quietmesh.plan takes it. Route "unknown" (no route type, no hop count) and a
    flood whose hop count is known but whose path is not (companion serial) have "path" None: such a
    report may be answered zero-hop (0 hops) or by a flood, never along a path, and gets no ACK."""
    r = dg.route
    if r is None:
        return {"route": "unknown", "path": None, "hops": None}
    if r in ("direct", "tdirect"):
        return {"route": r, "path": []}
    if dg.hops is None:
        return None
    if dg.hops > 0 and not dg.path:
        return {"route": r, "path": None, "hops": dg.hops}
    return {"route": r, "path": [bytes(h).hex() for h in (dg.path or [])]}


@dataclass
class Plan:
    how: str                          # zero-hop | path | flood
    route: list[bytes] | None         # send order (bridge to tag); None for a flood, [] for zero-hop
    path_hash_size: int = 1
    scope: str | None = None          # region of a flood (None: unscoped / the node's default)
    fallback: bool = False            # a 0xFF6C flood after fallback_after_s without an answer
    fallback_scope: str | None = None
    form: str | None = None           # ACKs: near | routed
    tag_path: list[bytes] = field(default_factory=list)  # routed ACK: the path appended, tag-to-bridge order
    hops: int | None = None           # for the claim's ranking
    path_x: str | None = None         # a path send: x of the path record whose path it uses (the "ack sent" via)
    report_scope: str | None = None   # the scope the tag's report (or, for a DIRECT copy, its via flood) came in


class LibreTagService:
    def __init__(self, bridge):
        self.b = bridge
        self.cfg = bridge.cfg.libretag
        self.sightings: OrderedDict[str, set[str]] = OrderedDict()  # report key -> relays that have it
        # y -> (t, hops, score, id, pubkey, proof, ack): ACK claims (["a", "1"]) and command claims never meet
        self.claims: dict[str, list[tuple]] = defaultdict(list)
        self.own_ids: OrderedDict[str, None] = OrderedDict()
        self._publishing: set[str] = set()
        self.rx_limit = RateLimit(self.cfg.rx_per_min, 60)
        self.rx_first_hop = RateLimit(self.cfg.rx_per_first_hop_per_min, 60)
        self.relay_reports: OrderedDict[str, int] = OrderedDict()  # y of verified 4243 on relays -> created_at
        # fingerprints of 4244 events already turned down: every relay reconnect sends the same events
        # again (`since` = mailbox TTL), and counting them again made lt_mailbox_bad and
        # lt_mailbox_timed_late grow with each reconnect instead of with each event
        self.rejected: OrderedDict[str, None] = OrderedDict()
        # PROTOCOL.md 4.1: the stable bridge key (None: claims under fresh keys that count nowhere)
        self.key = read_bridge_key(getattr(getattr(bridge.cfg, "bridge", None), "key", ""))
        self.pubkey = secp.pubkey(self.key).hex() if self.key else None
        self.peers = {h for h in (_pubkey_hex(v) for v in self.cfg.peers) if h}
        self.networks = [n for n in self.cfg.networks if market.is_network(n)]
        self.announced: dict[str, float] = {}       # bridge pubkey -> expiration of its announcement
        self.heard_p: OrderedDict[str, bytes] = OrderedDict()  # x -> report P heard on our radio (claim proofs)
        self.receipt_limit = RateLimit(self.cfg.receipts_per_hour, 3600)
        self.last_announce = 0.0
        self.ack_notes: dict[str, list[tuple[float, str]]] = defaultdict(list)  # y -> (t, pubkey) "ack sent"
        self.ack_reserved = 0                        # ACK budget slots held by sends in progress
        self.ack_inflight: dict[str, asyncio.Future] = {}  # report key (y, or via@at) -> ACK being sent
        self.ack_done: OrderedDict[str, float] = OrderedDict()  # report key -> when its ACK was done
        self.fallbacks: dict[str, dict] = {}         # entry id -> armed fallback
        # entry id -> [(t, pubkey, y, form)] of "command sent" notes (kind 24244 ["cmd"], PROTOCOL.md 4.1), also
        # for entries not held yet (2048 ids, 8 notes each)
        self.cmd_notes: dict[str, list[tuple[float, str, str, str]]] = defaultdict(list)
        self.cmd_busy: set[str] = set()              # entries in a claim round or on their way to the radio
        self.send_refs: dict[str, dict[str, float]] = defaultdict(dict)  # g -> {x a send was for: heard_at}
        # g -> {x: heard_at} of reports a command of g went out for: any send of this bridge (untimed, timed, fallback)
        # or another bridge's "command sent" note (F10)
        self.cmd_refs: dict[str, dict[str, float]] = defaultdict(dict)
        # F10: what went out before a restart is not known; an entry made before this moment waits like a sent group
        self.started_at = bridge.clock()
        # g -> {x: heard_at} of live first hearings of the group's untimed y: a timed entry that falls due later
        # checks them against its own via (R34), also when nothing was there to answer at the hearing
        self.group_heard: dict[str, dict[str, float]] = defaultdict(dict)
        self.path_sends: OrderedDict[str, dict] = OrderedDict()  # x a routed ACK went along a path for (B6)
        self.timed_busy: set[str] = set()            # timed entries being delivered (not answered yet: R20)
        self.clock_samples: list[float] = []         # now - created_at of live ephemeral events (s)
        self.last_clock = 0.0
        # PROTOCOL.md 4, "Cancelling": after a start, and once the deletion memory overflowed, no command entry goes
        # out before the relays were asked for its deletions (EOSE). del_loaded: the 48 h of deletions were read.
        self.del_loaded = False
        self.del_loading = False  # one load at a time
        self.del_evicted_seen = 0
        self.del_overflow = False
        self.del_checked: OrderedDict[str, float] = OrderedDict()  # entry id -> checked at

    # ------------------------------------------------------------ subscriptions

    def subscriptions(self, now: float) -> dict[str, list[dict]]:
        subs = {}
        if self.cfg.uplink and self.b.cfg.uplink.enabled:
            subs["nm-lt-report"] = [{"kinds": [NOSTR_REPORT_KIND], "since": int(now) - 600}]
        if self.cfg.mailbox:
            since = int(now - max(self.cfg.mailbox_ttl_s, 51 * 3600))
            # every 4244, also with accept_open off (PROTOCOL.md 4.1): anchors carry no tag a filter could
            # select, and without them no key locks, so ACK entries (4.3) would never go out; open command
            # entries are dropped on arrival
            subs["nm-lt-cmd"] = [{"kinds": [NOSTR_COMMAND_KIND], "since": since}]
            subs["nm-lt-ann"] = [{"kinds": [market.ANNOUNCE_KIND], "#k": [str(NOSTR_COMMAND_KIND)],
                                  "since": int(now - market.ANNOUNCE_TTL_S - 86400)}]
            subs["nm-lt-del"] = [{"kinds": [DELETION_KIND], "#k": [str(NOSTR_COMMAND_KIND)],
                                  "since": int(now - self.cfg.mailbox_ttl_s)}]
            if not self.del_loaded and not self.del_loading:  # again with every tick until the load is complete
                try:
                    asyncio.get_running_loop()
                except RuntimeError:  # no event loop (a synchronous caller): the per-entry check covers it
                    pass
                else:
                    self.del_loading = True
                    self.b._spawn(self._load_deletions())
            if self.cfg.claim or self.cfg.acks:
                subs["nm-lt-claim"] = [{"kinds": [NOSTR_CLAIM_KIND], "since": int(now) - 60}]
        return subs

    def prune(self, now: float) -> None:
        if self.cfg.timed_commands or self.cfg.acks:
            self.b.ledger.report_paths_prune(now - self.cfg.report_path_ttl_s)
        for y in list(self.claims):
            self.claims[y] = [c for c in self.claims[y] if now - c[0] < 120]
            if not self.claims[y]:
                del self.claims[y]
        for y in list(self.ack_notes):
            self.ack_notes[y] = [c for c in self.ack_notes[y] if now - c[0] < 120]
            if not self.ack_notes[y]:
                del self.ack_notes[y]
        for g in list(self.send_refs):
            self.send_refs[g] = {x: t for x, t in self.send_refs[g].items() if now - t < 86400}
            if not self.send_refs[g]:
                del self.send_refs[g]
        for g in list(self.cmd_refs):
            self.cmd_refs[g] = {x: t for x, t in self.cmd_refs[g].items() if now - t < 86400}
            if not self.cmd_refs[g]:
                del self.cmd_refs[g]
        for g in list(self.group_heard):
            self.group_heard[g] = {x: t for x, t in self.group_heard[g].items()
                                   if now - t < self.cfg.timed_max_after_report_s}
            if not self.group_heard[g]:
                del self.group_heard[g]
        while self.path_sends and now - next(iter(self.path_sends.values()))["t"] > 2 * 86400:
            self.path_sends.popitem(last=False)
        for pk in [pk for pk, exp in self.announced.items() if exp <= now]:
            del self.announced[pk]
        if self.key and self.cfg.announce and now - self.last_announce >= self.cfg.announce_interval_s:
            self.announce(now)
        if now - self.last_clock >= 3600:
            self.last_clock = now
            if self.clock_samples:
                off = statistics.median(self.clock_samples)
                fieldlog.ev("clock", offset_ms=round(off * 1000), n=len(self.clock_samples))
                self.clock_samples = []

    def _own(self, eid: str) -> None:
        self.own_ids[eid] = None
        while len(self.own_ids) > 4096:
            self.own_ids.popitem(last=False)

    # ------------------------------------------------------------ radio

    def on_datagram(self, dg, now: float) -> None:
        if not fieldlog.enabled():
            return self._on_datagram(dg, now)
        before = dict(self.b.stats.c)
        try:
            return self._on_datagram(dg, now)
        finally:
            p = bytes(dg.payload)
            kind = {REPORT_P_LEN: "report", WIFI_P_LEN: "wifi", BLE_P_LEN: "ble", CMD_P_LEN: "cmd",
                    ACK_LEN: "ack"}.get(len(p), "other")
            if len(p) in ROUTED_ACK_LENS:
                kind = "ack"
            moved = fieldlog.counters_moved(before, self.b.stats.c)
            fieldlog.ev("rx", now, channel=dg.channel, dtype=dg.data_type, len=len(p), kind=kind, x=p[:TAG_LEN],
                        first="lt_rx_duplicate" not in moved, heard_direct=dg.heard_direct,
                        hops=dg.hops, route=dg.route,
                        path=[bytes(h) for h in dg.path] if dg.path else None,
                        phs=dg.path_hash_size if dg.path else None, snr=dg.snr, rssi=dg.rssi,
                        scope=dg.scope, transport=dg.transport_code,
                        rx_time=dg.rx_time, stale=bool(dg.stale) or None, queued=bool(dg.queued) or None,
                        **(dg.meta or {}), result=moved)

    def _stale(self, dg, now: float) -> bool:
        """A frame whose hearing time is not live (R22): queued by the node, drained after a reconnect, or
        with a receive time more than approx_after_s old. Published with approx; never locks or sends."""
        if dg.stale or dg.queued:
            return True
        return dg.rx_time is not None and now - dg.rx_time > self.cfg.approx_after_s

    def _scope_of(self, dg, p: bytes) -> str | None:
        """The scope a report came in: "" unscoped, a region name, None for a DIRECT arrival or unknown.
        The name is the node's (rx_scope) or found by testing the configured regions against code[0]:
        the channel envelope has no nonce, so the GRP_DATA payload can be rebuilt from P."""
        r = dg.route
        if r == "flood":
            return ""
        if r != "tflood":
            return None if r in ("direct", "tdirect") or r is None else ""
        regs = self.b.regions()
        if dg.scope:
            return dg.scope
        if dg.transport_code is not None:
            payload = grp.wrap(LT_KEY, dg.data_type, p)
            for name in regs:
                if quietmesh.transport_code(name, PAYLOAD_GRP_DATA, payload) == dg.transport_code:
                    return name
        return regs[0] if regs else ""  # a scope we do not know: the narrowest we serve (least mesh load)

    def _on_datagram(self, dg, now: float) -> None:
        stats, ledger = self.b.stats, self.b.ledger
        p = bytes(dg.payload)
        if dg.data_type == DATA_TYPE_RETRY:
            if len(p) == CMD_P_LEN:  # another bridge's fallback flood of a command
                ledger.payload_mark_sent(b"fb" + p, now)
                stats.inc("lt_fallback_heard_on_air")
            return
        if len(p) == ACK_LEN or len(p) in ROUTED_ACK_LENS:
            ledger.payload_mark_sent(b"ack" + p[:ACK_LEN], now)  # another bridge or the owner's node sent it
            stats.inc("lt_ack_heard_on_air")
            return
        if len(p) == CMD_P_LEN:
            # P1.4: only a flooded command proves mesh-wide delivery; a zero-hop DIRECT packet
            # (e.g. from the owner's node) is never forwarded by repeaters and must not cancel
            # a bridge's routed or flooded send.
            if not dg.is_direct:
                ledger.payload_mark_sent(p, now)
                for eid in ledger.mailbox_by_payload(p):
                    ledger.mailbox_mark_sent(eid, now)
                    stats.inc("lt_cmd_heard_on_air")
            return
        if len(p) not in UPLINK_LENS:  # report, Wi-Fi or BLE packet (PROTOCOL.md 2.3, 2.4)
            stats.inc("lt_rx_bad_length")
            return
        stale = self._stale(dg, now)
        earliest = None
        if stale:
            # heard at an unknown time, no earlier than the last drain (or its stated, old receive time)
            if dg.rx_time is not None and dg.rx_time <= now:
                earliest = dg.rx_time
            else:
                lo = dg.rx_time_min
                if lo is None:
                    kv = ledger.kv_get("radio_last_drained")
                    lo = float(kv) if kv else None
                earliest = lo if lo is not None and lo <= now else now
            heard_at = earliest
        else:
            heard_at = dg.rx_time if dg.rx_time is not None else now
        key = report_key(p)
        row = ledger.get(key)
        first = not (row and row["heard_on_radio"])
        if first:
            # one first hop (where the packet entered the mesh) cannot use up the whole #libretag limit
            fh = first_hop_key(dg)
            if fh is not None and not self.rx_first_hop.allow(now, fh):
                stats.inc("lt_rx_first_hop_limited")
                return
            if not self.rx_limit.hit(now):
                stats.inc("lt_rx_rate_limited")  # a flood of new packets on #libretag: own limit
                return
            if fh is not None:
                self.rx_first_hop.hit(now, fh)
        ledger.add(key, "radio", now, "lt2.report")
        ledger.mark_heard(key, now)
        x = p[:TAG_LEN].hex()
        if self.cfg.mailbox and len(p) == REPORT_P_LEN:  # path record of a report: timed entries, late entries, ACKs
            ledger.report_path_put(x, None if dg.is_direct else dg.hops,
                                   [bytes(h) for h in dg.path] if dg.path and not dg.is_direct else None,
                                   dg.path_hash_size, heard_at, dg.route, self._scope_of(dg, p))
        live_report = first and not stale and len(p) == REPORT_P_LEN
        if live_report:
            stats.inc(f"lt_rx_route_{dg.route or 'unknown'}")  # B6: how reports reach this bridge
            stats.inc(f"lt_rx_hops_{'direct' if dg.is_direct else hops_class(dg.hops)}")
            self.heard_p[x] = p  # for the hearing proof of our claims and to check rivals' proofs
            while len(self.heard_p) > 2048:
                self.heard_p.popitem(last=False)
        receipt = live_report and dg.heard_direct and self.cfg.receipts and self.key is not None \
            and self.receipt_limit.hit(now)
        if stale:
            stats.inc("lt_rx_stale")  # never locks, never triggers a send (PROTOCOL.md 4)
        elif self.cfg.mailbox and first:
            # only the first hearing of P triggers (a late flood copy or a repeat does not: an entry
            # published after the report reached the relays could ride on it)
            if len(p) == REPORT_P_LEN:
                self._lock(p, heard_at, now)
                self._answer_seen(x, heard_at, now)
            self._mailbox_check(p, dg, heard_at, now)
            if len(p) == REPORT_P_LEN:
                self._ack_check(x, now)
        if not first:
            stats.inc("lt_rx_duplicate")
            return
        stats.inc("rx_lt2_report")
        if self.cfg.uplink and self.b.cfg.uplink.enabled and not (row and row["published_at"]) \
                and key not in self._publishing:
            self._queue_report(p, key, dg, heard_at, stale, receipt, now)

    # ------------------------------------------------------------ uplink (kind 4243, receipts)

    def _dedup_need(self) -> int:
        n = len(getattr(self.b.pool, "subscribe_urls", ()) or ()) or 1
        return max(1, min(self.cfg.dedup_min_relays, n))

    def _publish_delay(self, fast: bool = False) -> float:
        if fast:
            lo, hi = self.cfg.fast_publish_min_s, self.cfg.fast_publish_max_s
        else:
            lo, hi = self.cfg.publish_delay_min_s, self.cfg.publish_delay_max_s
        return self.b.rng.uniform(min(lo, hi), hi)

    def _queue_report(self, p: bytes, key: str, dg, heard_at: float, stale: bool, receipt: bool, now: float) -> None:
        """Sign the kind 4243 now and put it in the outbox with a not-before time (R21), publish it after the
        delay. created_at is the hearing time; for a stale frame it is now, with ["approx", earliest]."""
        x = p[:TAG_LEN].hex()
        if stale:
            created = int(now)
            tags = [["y", x], ["expiration", str(created + REPORT_TTL_S)], ["approx", str(min(int(heard_at), created))]]
        else:
            created = int(heard_at) if 0 <= now - heard_at < 600 else int(now)
            tags = [["y", x], ["expiration", str(created + REPORT_TTL_S)]]
        path_ok = (dg.route in ("flood", "tflood") and dg.hops is not None
                   and 1 <= dg.hops <= quietmesh.ACK_PATH_MAX_HOPS and bool(dg.path))  # 3 hops: a routed ACK (0.11.2)
        waiting = bool(self.b.ledger.mailbox_match(x, heard_at + 1, now)) if self.cfg.mailbox else False
        fast = not stale and (dg.heard_direct or path_ok) and not waiting
        delay = self._publish_delay(fast)
        ev = sign_event(_fresh_key(), created, NOSTR_REPORT_KIND, tags, base64.b64encode(p).decode(), os.urandom(32))
        self._own(ev.id)
        d = ev.to_dict()
        self.b.ledger.outbox_put(d, key, "lt_published", now + REPORT_TTL_S, now, next_try=now + delay + 60)
        self._publishing.add(key)
        self.b._spawn(self._publish_report(d, p, key, heard_at, delay, stale, receipt, dg.is_direct))

    async def _publish_report(self, ev: dict, p: bytes, key: str, heard_at: float, delay: float, approx: bool,
                              receipt: bool, direct: bool) -> None:
        ledger = self.b.ledger
        x = p[:TAG_LEN]
        try:
            await asyncio.sleep(delay)
            if len(self.sightings.get(key, ())) >= self._dedup_need():
                self.b.stats.inc("lt_up_dedup")
                ledger.outbox_done(ev["id"])
                fieldlog.ev("report_pub", x=x, skipped="dedup", relays=sorted(self.sightings.get(key, ())))
                if receipt:
                    self.b._spawn(self._publish_receipt(x.hex(), direct, heard_at))
                return
            jobs = [self.b.pool.publish(ev)]
            if receipt:
                jobs.append(self._publish_receipt(x.hex(), direct, heard_at))
            res = (await asyncio.gather(*jobs))[0]
            now = self.b.clock()
            ok = any(good for good, _ in res.values())
            if ok:
                ledger.outbox_done(ev["id"])
                ledger.mark_published(key, now)
                self.b.stats.inc("lt_published")
            else:
                ledger.outbox_failed(ev["id"], now)
                self.b.stats.inc("publish_deferred")
                log.warning("publish %s failed, kept in the outbox: %s", ev["id"][:12], res)
            fieldlog.ev("report_pub", x=x, id=ev["id"], created_at=ev["created_at"], heard_at=heard_at,
                        delay_s=delay, approx=approx or None, receipt=receipt,
                        relays={u: ok_ for u, (ok_, _) in res.items()})
        finally:
            self._publishing.discard(key)

    # ------------------------------------------------------------ identity (PROTOCOL.md 4.1)

    def _sign(self, created_at: int, kind: int, tags: list, content: str = "") -> Event:
        """Signed with the bridge key when there is one, else with a fresh key."""
        return sign_event(self.key or _fresh_key(), created_at, kind, tags, content, os.urandom(32))

    async def _publish_receipt(self, x: str, direct: bool, heard_at: float) -> None:
        ev = self._sign(int(heard_at), market.RECEIPT_KIND, market.receipt_tags(x, direct, int(heard_at)))
        self._own(ev.id)
        res = await self.b.pool.publish(ev.to_dict(), retry=False)
        self.b.stats.inc("lt_receipt_published" if any(ok for ok, _ in res.values()) else "lt_receipt_failed")

    def _note(self, tags: list, now: float) -> None:
        """An ephemeral kind 24244 note ("ack sent", "miss"), signed with the bridge key; nothing waits for it."""
        if not self.key:
            return
        ev = self._sign(int(now), NOSTR_CLAIM_KIND, tags)
        self._own(ev.id)
        self.b._spawn(self.b.pool.publish(ev.to_dict(), retry=False))

    def _miss(self, entry: MailboxEntry, reason: str, now: float) -> None:
        """A timed entry fell due and was not sent: the app shows the slot as "not sent" (PROTOCOL.md 4.3)."""
        self.b.stats.inc(f"lt_miss_{reason}")
        fieldlog.ev("tx_skip", id=entry.event_id, y=entry.y, at=entry.at, reason=reason, miss=True,
                    **({"xa": entry.payload[:4]} if entry.ack else {"xc": entry.payload[:4]}))
        tags = [["e", entry.event_id]] + ([["g", entry.grp]] if entry.grp else []) + \
               [["at", str(entry.at)], ["miss", reason]]
        self._note(tags, now)

    def _miss_no_path(self, entry: MailboxEntry, now: float) -> None:
        """`no_path` is a miss only for an entry that names this bridge in "p": of an open entry many bridges
        hold a copy, and the one that cannot reach the tag says nothing about the slot (PROTOCOL.md 4.3)."""
        if self.pubkey and self.pubkey in entry.p:
            self._miss(entry, "no_path", now)
        else:
            self.b.stats.inc("lt_no_path_open")
            fieldlog.ev("tx_skip", id=entry.event_id, y=entry.y, at=entry.at, reason="no_path",
                        **({"xa": entry.payload[:4]} if entry.ack else {"xc": entry.payload[:4]}))

    def announcement(self, now: float) -> list[Event]:
        """Kind 38244, one per network served ("" when none is named), with the radio's own state."""
        radio = self.b.radio
        preset = None
        node = getattr(radio, "preset", None)
        freq = getattr(radio, "freq_hz", None)
        if node and freq:
            preset = (freq, node[1], node[0], node[2])
        h = self.b.health
        content = json.dumps({"name": getattr(self.b.cfg.bridge, "name", "") or "nostrmesh",
                              "version": BRIDGE_VERSION, "adapter": self.b.cfg.radio.adapter,
                              "zero_hop": bool(getattr(radio, "supports_direct", False)),
                              "direct": bool(getattr(radio, "supports_path", False))}, separators=(",", ":"))
        out = []
        for net in self.networks or [""]:
            tags = market.announce_tags(net, int(now), regions=self.b.regions(), preset=preset,
                                        relays=list(getattr(self.b.pool, "subscribe_urls", ()) or ()),
                                        accept_open=self.cfg.accept_open, receipts=self.cfg.receipts,
                                        anchor_lead_s=self.cfg.anchor_lead_s, late_max_s=self.cfg.late_max_s,
                                        radio=(h.state, int(h.since)))
            out.append(self._sign(int(now), market.ANNOUNCE_KIND, tags, content))
        return out

    def announce(self, now: float) -> None:
        self.last_announce = now
        for ev in self.announcement(now):
            self._own(ev.id)
            self.b._spawn(self._publish_announcement(ev))

    def on_radio_state(self, state: str, now: float) -> None:
        """The radio went down or came back: announce it now, not at the next hour (R13)."""
        if self.key and self.cfg.announce:
            self.announce(now)

    async def _publish_announcement(self, ev: Event) -> None:
        res = await self.b.pool.publish(ev.to_dict())
        ok = sum(1 for good, _ in res.values() if good)
        self.b.stats.inc("lt_announced" if ok else "lt_announce_failed")
        log.info("announcement %s (network %r) accepted by %d relay(s)", ev.id[:12], ev.tags[0][1], ok)

    def _on_announcement(self, ev: Event, now: float) -> None:
        a = market.parse_announcement(ev, now)
        if a is None or not ev.verify():
            return
        if a["expires"] > self.announced.get(ev.pubkey, 0):
            self.announced[ev.pubkey] = a["expires"]

    def known(self, pubkey: str) -> bool:
        return pubkey in self.peers or pubkey in self.announced or pubkey == self.pubkey

    # ------------------------------------------------------------ relays

    def on_relay_event(self, ev: Event, url: str, now: float) -> None:
        if ev.kind == market.ANNOUNCE_KIND:
            self._on_announcement(ev, now)
        elif ev.kind == NOSTR_REPORT_KIND:
            self._on_report_event(ev, url)
        elif ev.kind == NOSTR_COMMAND_KIND:
            self._on_command_event(ev, now, url)
        elif ev.kind == NOSTR_CLAIM_KIND:
            if isinstance(ev.created_at, int) and abs(now - ev.created_at) < 300 and ev.id not in self.own_ids:
                self.clock_samples.append(now - ev.created_at)
                del self.clock_samples[:-500]
            self._on_claim(ev, now)
        elif ev.kind == DELETION_KIND and self.cfg.mailbox:
            self._on_deletion(ev, now)

    def _on_report_event(self, ev: Event, url: str) -> None:
        p = _b64(ev.content) if isinstance(ev.content, str) else None
        if p is None or len(p) not in UPLINK_LENS:
            return
        y = [t[1] for t in ev.tags if isinstance(t, list) and len(t) >= 2 and t[0] == "y"]
        if y != [p[:TAG_LEN].hex()] or not ev.verify():
            self.b.stats.inc("lt_relay_bad_report")
            return
        key = report_key(p)
        self.sightings.setdefault(key, set()).add(url)
        self.sightings.move_to_end(key)
        while len(self.sightings) > 5000:
            self.sightings.popitem(last=False)
        if isinstance(ev.created_at, int):
            y = p[:TAG_LEN].hex()
            # an ["approx", …] report counts with its earliest possible time
            seen = report_time(ev.created_at, ev.tags)[0]
            self.relay_reports[y] = max(seen, self.relay_reports.get(y, 0))
            self.relay_reports.move_to_end(y)
            while len(self.relay_reports) > 5000:
                self.relay_reports.popitem(last=False)
            # F5: a relay copy of the tag's answer cancels an armed fallback as a live hearing does
            if self.fallbacks:
                now = self.b.clock()
                for g in self.b.ledger.groups_of_y(y):
                    self._cancel_answered_fallbacks(g, y, now, "relay")

    @staticmethod
    def _fingerprint(ev: Event) -> str:
        """All fields, not the claimed id alone: a forged copy under a real event's id must not shadow it."""
        raw = [ev.id, ev.pubkey, ev.created_at, ev.kind, ev.tags, ev.content, ev.sig]
        return hashlib.sha256(repr(raw).encode()).hexdigest()

    def _on_command_event(self, ev: Event, now: float, url: str = "") -> None:
        ledger = self.b.ledger
        if ledger.mailbox_pending(ev.id) or ledger.mailbox_sent(ev.id):
            return  # the same event again (another relay, or a resubscription): already in the mailbox
        fp = self._fingerprint(ev)
        if fp in self.rejected:
            return  # turned down before and counted then
        before = dict(self.b.stats.c) if fieldlog.enabled() else None
        took = self._take_command_event(ev, now, url)
        if took and ev.content and ledger.mailbox_pending(ev.id):
            self._precheck_deletions(ev.id)
        moved = fieldlog.counters_moved(before, self.b.stats.c) if before is not None else []
        if before is not None and moved != ["lt_anchor_again"]:  # an anchor again: every relay reconnect resends them
            tags = [t for t in ev.tags if isinstance(t, list) and len(t) >= 2]
            one = lambda n: next((t[1] for t in tags if t[0] == n), None)  # noqa: E731
            ys = [t[1] for t in tags if t[0] == "y"]
            if ev.content == "":
                kind = "anchor"
            elif one("a") == "1":
                kind = "ack"
            elif one("at") is not None:
                kind = "timed"
            elif any(_y(y) and ledger.report_path(y, now - self.cfg.late_max_s) for y in ys):
                kind = "late"
            else:
                kind = "cmd"
            fieldlog.ev("mailbox", now, id=ev.id, kind=kind, url=url, pubkey=ev.pubkey, created_at=ev.created_at,
                        known_at=now, y=ys, at=one("at"), via=[t[1] for t in tags if t[0] == "via"] or None,
                        route=one("route"), fb=one("fb"), g=one("g"), p=[t[1] for t in tags if t[0] == "p"] or None,
                        blind=one("blind"), result=moved)
        if not took:
            self.rejected[fp] = None
            while len(self.rejected) > REJECTED_MAX:
                self.rejected.popitem(last=False)

    def _take_command_event(self, ev: Event, now: float, url: str = "") -> bool:
        """Validate and store one 4244 event. False: turned down for good (counted once by the caller);
        True: added, or a case that may change later (cancelled, evicted, a group already done)."""
        stats, cfg, ledger = self.b.stats, self.cfg, self.b.ledger
        tags = [t for t in ev.tags if isinstance(t, list) and len(t) >= 2 and isinstance(t[1], str)]
        anchor = ev.content == ""  # PROTOCOL.md 4.2: names the next reports' tags, carries no command
        is_ack = any(t[0] == "a" and t[1] == "1" for t in tags)
        pc = b"" if anchor else _b64(ev.content) if isinstance(ev.content, str) else None
        size_ok = anchor or (len(pc) in (ACK_LEN, 2 * ACK_LEN) if is_ack else len(pc) == CMD_P_LEN) if pc is not None \
            else False
        if pc is None or not is_lower_hex(ev.pubkey, 32) or (anchor and is_ack) or not size_ok:
            stats.inc("lt_mailbox_bad")
            return False
        ys = sorted({t[1] for t in tags if t[0] == "y"})
        if not ys or len(ys) > MAX_Y_TAGS or not all(_y(y) for y in ys):
            stats.inc("lt_mailbox_bad")
            return False
        tg = market.targeting(tags)
        if tg is None:
            stats.inc("lt_mailbox_bad")  # malformed, or without ["v", "3"]
            return False
        if tg.p and self.pubkey not in tg.p:
            stats.inc("lt_mailbox_not_ours")  # names other bridges only
            return False
        if is_ack and tg.route not in ("near", "direct"):
            stats.inc("lt_mailbox_bad")  # an ACK never floods (PROTOCOL.md 4.3)
            return False
        if is_ack and not cfg.acks:
            stats.inc("lt_mailbox_acks_off")
            return False
        if not tg.p and not cfg.accept_open and not is_ack and not anchor:
            # ACK entries pass: they can never cause a flood; anchors only name keys, so ACKs can lock
            stats.inc("lt_mailbox_open_off")
            return False
        if tg.r is not None and self.networks and tg.r not in self.networks:
            stats.inc("lt_mailbox_other_network")
            return False
        route = tg.route
        g = next((t[1] for t in tags if t[0] == "g"), None)
        if g is not None and not _g(g):
            stats.inc("lt_mailbox_bad")
            return False
        fb = next((t[1] for t in tags if t[0] == "fb"), "1") != "0"
        blind = any(t[0] == "blind" and t[1] == "1" for t in tags)
        if not isinstance(ev.created_at, int) or ev.created_at > now + cfg.future_max_s:
            stats.inc("lt_spam_future")
            return True  # this bridge's own clock may be slow (no RTC, before NTP): the same event may pass later
        cap = min(now, ev.created_at) + (51 * 3600 if anchor else cfg.mailbox_ttl_s)
        exp = next((t[1] for t in tags if t[0] == "expiration"), None)
        expires = min(int(exp), cap) if _ascii_uint(exp) and len(exp) <= 12 else cap
        if expires <= now:
            stats.inc("lt_mailbox_expired")
            return False
        vias = list(dict.fromkeys(t[1] for t in tags if t[0] == "via"))
        if len(vias) > MAX_VIA_TAGS or not all(_y(v) for v in vias) or (anchor and vias):
            stats.inc("lt_mailbox_bad")
            return False
        at_s = next((t[1] for t in tags if t[0] == "at"), None)
        at = None
        if at_s is not None:
            if not _ascii_uint(at_s) or len(at_s) > 12 or not vias or anchor:
                stats.inc("lt_mailbox_bad")  # a timed entry names its anchor; an anchor names reports, never a slot
                return False
            if not cfg.timed_commands:
                stats.inc("lt_mailbox_timed_off")
                return False
            at = int(at_s)
            if at < now - cfg.timed_max_late_s:
                stats.inc("lt_mailbox_timed_late")
                return False
        if blind and (at is None or is_ack or not self.pubkey or self.pubkey not in tg.p):
            stats.inc("lt_mailbox_bad")  # a blind LOST entry is timed and names this bridge
            return False
        # the via this bridge heard, of the copies of the anchor the app names
        heard_via = next((v for v in vias if ledger.report_path(v, now - cfg.report_path_ttl_s)), None)
        via = heard_via or (vias[0] if vias else None)
        # signed mailbox: once a report was heard, only a key that locked or still may lock (another variant
        # of P, PROTOCOL.md 4.2) can ever send for it. Blind LOST cannot bypass a heard `via`'s lock, and
        # a private bridge (accept_open=False) refuses unverified blind LOST from strangers.
        if at is not None:
            if blind:
                if heard_via is not None:
                    if not self._may_lock(heard_via, ev.pubkey, now):
                        stats.inc("lt_mailbox_unsigned")
                        return False
                elif not cfg.accept_open and ev.pubkey not in self.peers and ev.pubkey != self.pubkey:
                    stats.inc("lt_mailbox_open_off")
                    return False
            elif not self._may_lock(via, ev.pubkey, now):
                stats.inc("lt_mailbox_unsigned")
                return False
        else:
            live = [y for y in ys if self._may_lock(y, ev.pubkey, now)]
            if not live:
                stats.inc("lt_mailbox_unsigned")
                return False
            # at most keys_per_y keys per report tag, the first seen stay (the owner's anchor names y first)
            live = [y for y in live if ev.pubkey in (ks := ledger.keys_of_y(y)) or len(ks) < cfg.keys_per_y]
            if not live:
                stats.inc("lt_mailbox_y_full")
                return False
            ys = live
        if at is not None and not self._at_plausible(at, via, now):
            stats.inc("lt_spam_timed_window")
            return False
        if not ev.verify():
            stats.inc("lt_mailbox_bad_signature")
            return False
        if ledger.mailbox_cancelled(ev.id, ev.pubkey):
            stats.inc("lt_mailbox_cancelled_before")  # the deletion came first
            return True
        if at is not None and g is not None and ledger.group_done(g):
            stats.inc("lt_group_done_before")  # the tracker already answered this command
            return True
        if anchor:
            added = sum(ledger.anchor_add(y, ev.pubkey, ev.id, now, expires, url or None, cfg.mailbox_cap) for y in ys)
            stats.inc("lt_anchor_added" if added else "lt_anchor_again")
            return True
        for v in vias:  # B6: a routed ACK entry naming x as via means the tag used the path learned there
            ps = self.path_sends.get(v)
            if is_ack and ps is not None and not ps.get("confirmed"):
                ps["confirmed"] = True
                self.b.stats.inc("lt_path_ack_confirmed")
                fieldlog.ev("path_use", x=v, via=ps.get("via"), hops=ps.get("hops"), what="ack_routed", confirmed=True)
        if ledger.mailbox_add(ev.id, ys, pc, route, ev.created_at, expires, now, cfg.mailbox_cap, at, via, ev.pubkey,
                              url or None, g, cfg.timed_per_via_max if at is not None else None,
                              cfg.mailbox_relay_share, " ".join(tg.p), ack=is_ack, fb=fb, blind=blind,
                              vias=vias):
            stats.inc(("lt_ack_added_timed" if at is not None else "lt_ack_added") if is_ack else
                      ("lt_mailbox_added_timed" if at is not None else "lt_mailbox_added"))
            if at is None and not is_ack:
                entry = ledger.entry(ev.id)
                if entry is not None:
                    self._apply_cmd_notes(entry, now)
            if at is None:
                for y in ys:
                    if is_ack:
                        self._ack_check(y, now)
                    else:
                        self._late(y, ev.pubkey, now)
        elif ledger.mailbox_pending(ev.id) or ledger.mailbox_sent(ev.id):
            pass  # the same event from another relay
        else:
            stats.inc("lt_spam_evicted")  # did not make it past the per-via, per-relay or total cap
        return True

    def _at_plausible(self, at: int, via: str, now: float) -> bool:
        """A1: a slot comes after report `via` and before its heartbeat (24 h + 1 h) from last use (R33).
        Unknown when the bridge has not heard `via` (it will send nothing for it anyway)."""
        rp = self.b.ledger.report_path(via, now - self.cfg.report_path_ttl_s)
        if rp is None:
            return True
        last_use = max(rp.heard_at, rp.used_at or 0)
        return rp.heard_at - self.cfg.timed_max_late_s <= at <= last_use + self.cfg.timed_max_after_report_s

    async def _load_deletions(self) -> None:
        """After a start: every deletion of a mailbox entry of the last 48 h, from every relay, until EOSE. The
        relays connect in the background, so it first waits for one."""
        try:
            await self._read_deletions()
        finally:
            self.del_loading = False

    async def _read_deletions(self) -> None:
        query = getattr(self.b.pool, "query_eose", None)
        if query is None:
            return
        connected = getattr(self.b.pool, "wait_connected", None)
        if connected is not None and not await connected(10.0):
            return
        evs, ok = await query([{"kinds": [DELETION_KIND], "#k": [str(NOSTR_COMMAND_KIND)],
                                "since": int(self.b.clock() - self.cfg.mailbox_ttl_s)}], timeout=10.0)
        for d in evs:
            self._on_deletion_dict(d, self.b.clock())
        self.del_loaded = ok
        self.b.stats.inc("lt_deletions_loaded" if ok else "lt_deletions_load_incomplete")
        log.info("LT2 deletions of the last 48 h %s: %d", "read" if ok else "read in part", len(evs))

    def _on_deletion_dict(self, d: dict, now: float) -> None:
        try:
            ev = Event.from_dict(d)
        except Exception:  # noqa: BLE001
            return
        if ev.kind == DELETION_KIND:
            self._on_deletion(ev, now)

    async def _deletions_checked(self, entry: MailboxEntry) -> bool:
        """PROTOCOL.md 4: true when no stored deletion can be missing for this entry. After a start (before the 48 h
        of deletions were read) and after the deletion memory overflowed, it asks the relays for deletions of this
        very event and needs EOSE from each of them that answers queries (RelayPool.query_eose). The filter names
        the author: only the entry's own key can delete it, and other keys' deletions must not fill the answer."""
        if self.del_loaded and not self.del_overflow:
            return True
        if entry.event_id in self.del_checked:
            return True
        query = getattr(self.b.pool, "query_eose", None)
        if query is None:
            return False
        now = self.b.clock()
        evs, ok = await query([{"kinds": [DELETION_KIND], "authors": [entry.pubkey], "#e": [entry.event_id],
                                "since": int(now - self.cfg.mailbox_ttl_s)}], timeout=3.0)
        for d in evs:
            self._on_deletion_dict(d, self.b.clock())
        if ok:
            self.del_checked[entry.event_id] = now
            while len(self.del_checked) > 4096:
                self.del_checked.popitem(last=False)
        self.b.stats.inc("lt_cmd_deletions_checked" if ok else "lt_cmd_deletions_unchecked")
        return ok

    async def _deletion_gate(self, entry: MailboxEntry, ref: str) -> bool:
        """Before the claim round: the entry goes on only when its deletions are checked and it is still pending."""
        if not await self._deletions_checked(entry):
            fieldlog.ev("tx_skip", id=entry.event_id, y=ref, xc=entry.payload[:4], reason="deletions_unchecked")
            log.warning("LT2 command for %s not sent: its deletions could not be checked with the relays", ref)
            return False
        if not self.b.ledger.mailbox_pending(entry.event_id):
            self.b.stats.inc("lt_cmd_cancelled_meanwhile")  # the check found a deletion
            fieldlog.ev("tx_skip", id=entry.event_id, y=ref, xc=entry.payload[:4], reason="cancelled")
            return False
        return True

    def _precheck_deletions(self, event_id: str) -> None:
        """A command entry arrived while the gate is on: check its deletions now, so the send does not wait."""
        if (self.del_loaded and not self.del_overflow) or event_id in self.del_checked:
            return
        entry = self.b.ledger.entry(event_id)
        if entry is None or entry.ack or not entry.payload:
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return
        self.b._spawn(self._deletions_checked(entry))

    def _on_deletion(self, ev: Event, now: float) -> None:
        """NIP-09 kind 5 for mailbox events: cancels an entry signed by the same key (PROTOCOL.md 4)."""
        stats = self.b.stats
        tags = [t for t in ev.tags if isinstance(t, list) and len(t) >= 2 and isinstance(t[1], str)]
        ks = {t[1] for t in tags if t[0] == "k"}
        if ks and str(NOSTR_COMMAND_KIND) not in ks:
            return
        ids = list(dict.fromkeys(t[1] for t in tags if t[0] == "e" and is_lower_hex(t[1], 32)))[:MAX_DELETE_IDS]
        if not ids or not isinstance(ev.created_at, int) or ev.created_at > now + 300:
            return
        if not ev.verify():
            stats.inc("lt_mailbox_cancel_bad_signature")
            return
        for eid in ids:
            res = self.b.ledger.mailbox_cancel(eid, ev.pubkey, now, self.cfg.mailbox_cap)
            if res in ("cancelled", "sent"):
                # F5: the owner withdrew it, or confirmed the command: an armed fallback flood has nothing to do
                fb = self.fallbacks.pop(eid, None)
                if fb is not None:
                    fb["cancelled"] = "deleted"
                    stats.inc("lt_fallback_cancelled")
                    fieldlog.ev("fallback", id=eid, xc=fb["xc"], state="cancelled", reason="deleted")
            if res == "cancelled":
                stats.inc("lt_mailbox_cancelled")
                log.info("LT2 mailbox entry %s cancelled", eid[:12])
            elif res == "sent":
                stats.inc("lt_mailbox_cancel_too_late")
                log.info("LT2 mailbox entry %s cancelled, but it was already transmitted", eid[:12])
            elif res == "other_key":
                stats.inc("lt_mailbox_cancel_bad_key")
        if self.b.ledger.cancel_evicted > self.del_evicted_seen:
            # a flood of deletions pushed real ones out: from now on every entry is checked before it goes out
            self.del_evicted_seen = self.b.ledger.cancel_evicted
            if not self.del_overflow:
                stats.inc("lt_deletions_overflow")
                log.warning("LT2 deletion memory overflowed: entries are checked with the relays before a send")
            self.del_overflow = True

    def _on_claim(self, ev: Event, now: float) -> None:
        if ev.id in self.own_ids:
            return
        t = {x[0]: x[1] for x in ev.tags if isinstance(x, list) and len(x) >= 2}
        if "done" in t:
            self._on_done_claim(ev, t, now)
            return
        if "miss" in t:
            return  # for the apps
        if "cmd" in t:
            self._on_cmd_note(ev, t, now)
            return
        y = t.get("y")
        if not _y(y) or not isinstance(ev.created_at, int) or abs(now - ev.created_at) > CLAIM_MAX_AGE_S:
            return
        if "ack" in t:  # "ack sent" note: a bridge already answered this report copy
            # kept from any key; whether it counts is decided per entry (_note_counts: known or named in p)
            if t["ack"] in (NOTE_ACK_NEAR, NOTE_ACK_ROUTED) and ev.verify():
                self.ack_notes[y].append((now, ev.pubkey))
                fieldlog.ev("ack_note", y=y, pubkey=ev.pubkey, form=t["ack"])
            return
        hops = t.get("hops", "")
        if not _ascii_uint(hops) or len(hops) > 4:
            return
        if any(c[3] == ev.id for c in self.claims.get(y, ())) or not ev.verify():
            return
        proof = t.get("proof")
        proof = proof if isinstance(proof, str) and is_lower_hex(proof, 32) else None
        self.claims[y].append((now, min(int(hops), UNKNOWN_HOPS), claim_score(ev.pubkey, bytes.fromhex(y)), ev.id,
                               ev.pubkey, proof, t.get("a") == "1"))
        fieldlog.ev("claim", now, id=ev.id, pubkey=ev.pubkey, y=y, own=False, hops=int(hops), created_at=ev.created_at,
                    known=self.known(ev.pubkey))
        self.b.stats.inc("lt_claim_seen")

    def _on_cmd_note(self, ev: Event, t: dict, now: float) -> None:
        """Another bridge says its radio took a command frame for entry e (report y). From a trusted key
        (_note_trusted) the runner-up stays silent, the report counts as answered for that key, and an own fallback
        of the same entry is not needed twice. From a key that is only announced it is a hint (_cmd_hint)."""
        e, y = t.get("e"), t.get("y")
        if t.get("cmd") not in (NOTE_CMD_SENT, NOTE_CMD_FALLBACK) or not isinstance(e, str) or not is_lower_hex(e, 32) \
                or not _y(y) or not isinstance(ev.created_at, int) or abs(now - ev.created_at) > CLAIM_MAX_AGE_S:
            return
        if not ev.verify():
            return
        # kept also for an entry this bridge does not hold yet (bounded): when the entry arrives later (a late
        # entry, another relay), the note still says it went on air (_apply_cmd_notes)
        if len(self.cmd_notes[e]) < 8:
            self.cmd_notes[e].append((now, ev.pubkey, y, t["cmd"]))
        while len(self.cmd_notes) > 2048:
            self.cmd_notes.pop(next(iter(self.cmd_notes)))
        fieldlog.ev("cmd_note", y=y, id=e, pubkey=ev.pubkey, form=t["cmd"])
        entry = self.b.ledger.entry(e)
        if entry is not None:
            self._apply_cmd_note(entry, ev.pubkey, y, t["cmd"], now)

    def _apply_cmd_note(self, entry: MailboxEntry, pubkey: str, y: str, form: str, now: float) -> None:
        if not self._note_counts(entry, pubkey):
            return
        self.b.stats.inc("lt_cmd_note_seen")
        e = entry.event_id
        if entry.grp:
            # the group's Pc went on air for report y (either form): a later report of the group may be the answer (F10)
            rp = self.b.ledger.report_path(y, now - self.cfg.report_path_ttl_s)
            self.cmd_refs[entry.grp].setdefault(y, rp.heard_at if rp is not None else now)
        if not self._note_trusted(entry, pubkey):
            return
        if form == NOTE_CMD_SENT:
            for ey in self.b.ledger.entry_ys(e):
                self.b.ledger.answer(f"{ey}:{entry.pubkey}", now)  # copy 10 of the report: not sent again
        else:
            fb = self.fallbacks.pop(e, None)  # another bridge flooded it already
            if fb is not None:
                fb["cancelled"] = "noted"
                self.b.stats.inc("lt_fallback_cancelled")

    def _apply_cmd_notes(self, entry: MailboxEntry, now: float) -> None:
        """An entry that arrives after another bridge's "command sent" note for it: the note counts now."""
        for _, pk, y, form in list(self.cmd_notes.get(entry.event_id, ())):
            self._apply_cmd_note(entry, pk, y, form, now)

    def _cmd_noted(self, entry: MailboxEntry) -> bool:
        """A "command sent" note (either form) of a trusted key names this entry, whenever it came: before this
        bridge's own round, or before the entry reached this bridge. The entry is for one report, so it went on air."""
        return any(self._note_trusted(entry, pk) for _, pk, _, _ in self.cmd_notes.get(entry.event_id, ()))

    def _cmd_hint(self, entry: MailboxEntry, heard_at: float) -> float | None:
        """When the first "command sent" note of a key that is only announced came since the report was heard. Anyone
        can announce a key, and the note carries no proof, so it delays this bridge's send (market.cmd_round_step)
        and does not end it. A note from before the hearing is worth nothing: no bridge can have sent for the
        report then."""
        return min((t for t, pk, _, _ in self.cmd_notes.get(entry.event_id, ())
                    if t >= heard_at and self._note_counts(entry, pk)), default=None)

    def _answer_heard(self, entry: MailboxEntry, ref: str, heard_at: float) -> bool:
        """This bridge's radio heard another report of the entry's group, not a copy of report ref, since ref was
        heard: the tag's answer to a send of the group (R34), whichever bridge made it. A kind 4243 from a relay does
        not count here: its x is public in the group's entries, so the author of a false hint could make one too."""
        if entry.grp is None:
            return False
        heard = self.group_heard.get(entry.grp, {})
        return any(ref not in ys and any(heard.get(x, 0) > heard_at for x in ys)
                   for ys in self.b.ledger.group_untimed(entry.grp).values())

    def _cmd_sent_note(self, entry: MailboxEntry, y: str, form: str, now: float) -> None:
        """PROTOCOL.md 4.1: after the radio took a command frame, a "command sent" note names the entry."""
        tags = [["y", y], ["cmd", form], ["e", entry.event_id]]
        if entry.grp:
            tags.append(["g", entry.grp])
        self._note(tags, now)

    def _on_done_claim(self, ev: Event, t: dict, now: float) -> None:
        """Another bridge says the tracker answered group g with report x. Accepted only from a known
        bridge, never using an anchor `via` as `x`, with this bridge's own evidence of report x (PROTOCOL.md 4).
        This bridge need not have sent g itself (F11): the claimant did; x must not be older than the group's
        timed entries. An armed fallback of g ends when x answers its send (R34)."""
        stats, ledger = self.b.stats, self.b.ledger
        g, x = t.get("g"), t.get("done")
        if not self.cfg.group_ack or not _g(g) or not _y(x) or not isinstance(ev.created_at, int) \
                or abs(now - ev.created_at) > CLAIM_MAX_AGE_S or ledger.group_done(g):
            return
        if not self.known(ev.pubkey):
            stats.inc("lt_group_done_claim_ignored")
            return
        timed = [e for e in ledger.group_timed(g) if ledger.mailbox_pending(e.event_id)]
        armed = [fid for fid, fb in self.fallbacks.items() if fb["g"] == g]
        if (not timed and not armed) or not ev.verify():
            return
        timed_vias = {v for e in timed for v in e.via_list}
        if x in timed_vias:
            stats.inc("lt_group_done_claim_ignored")
            return
        rp = ledger.report_path(x, now - self.cfg.report_path_ttl_s)
        seen = [rp.heard_at] if rp is not None else []
        if x in self.relay_reports:
            seen.append(self.relay_reports[x])
        if not (ledger.group_has_untimed_y(g, x) and any(s_ <= now + 5 for s_ in seen)):
            stats.inc("lt_group_done_claim_ignored")
            return
        latest_seen = max(s_ for s_ in seen if s_ <= now + 5)
        # F11: no send of g from here is needed, the claimant sent it. x only must not be older than the command.
        min_created = min((e.created_at for e in timed), default=0)
        if latest_seen < min_created - 15:
            stats.inc("lt_group_done_claim_ignored")
            return
        self._cancel_answered_fallbacks(g, x, now, "claim")  # an own fallback only when x answers its send (R34)
        n = ledger.group_close(g, now)
        stats.inc("lt_group_closed_by_claim")
        log.info("LT2 group %s answered (claim from another bridge): %d timed entries dropped", g, n)

    # ------------------------------------------------------------ answers (R34) and the fallback

    def _answer_seen(self, x: str, heard_at: float, now: float) -> None:
        """A live first hearing of report x: is it the tracker's answer to a send of some group? It is when x is
        a y of an untimed entry of the group that is not the entry of the report the send was for (any route,
        any hop count); a sibling copy of that report counts only 120 s after it (R34)."""
        ledger = self.b.ledger
        for g in ledger.groups_of_y(x):
            self.group_heard[g][x] = heard_at
            containing = [ys for ys in ledger.group_untimed(g).values() if x in ys]
            self._cancel_answered_fallbacks(g, x, now, "radio")
            if not self.cfg.group_ack or ledger.group_done(g):
                continue
            # P1.1 / R34: close a command group only after an actual send of g (send_refs), not
            # on unsent timed vias alone — in Quiet Mesh a routine hello between slots does not
            # move the schedule anchor and must not cancel remaining valid slot attempts.
            refs = dict(self.send_refs.get(g, {}))
            answer = bool(refs) and any(
                all(r != x and rh is not None and heard_at - rh >= ACK_AFTER_VIA_S for r, rh in refs.items() if r in ys)
                for ys in containing)
            if answer:
                self._close_group(g, x, now, "next report")

    def _cancel_answered_fallbacks(self, g: str, x: str, now: float, src: str) -> None:
        """Report x answers group g's sends for other reports (x is a y of an untimed entry that is not the one a
        fallback was armed for): those fallbacks are cancelled (R34; F5 adds the relay copy)."""
        containing = [ys for ys in self.b.ledger.group_untimed(g).values() if x in ys]
        for fid, fb in list(self.fallbacks.items()):
            if fb["g"] == g and any(fb["ref"] not in ys for ys in containing):
                self.fallbacks.pop(fid, None)
                fb["cancelled"] = x
                ms = round((now - fb["t"]) * 1000)
                self.b.stats.inc("lt_fallback_cancelled")
                fieldlog.ev("fallback", id=fid, xc=fb["xc"], state="cancelled", x=x, ms=ms, src=src)
                fieldlog.ev("answer_seen", id=fid, xc=fb["xc"], x=x, ms=ms)
                if fb["how"] == "path":
                    self.b.stats.inc("lt_path_cmd_confirmed")
                    fieldlog.ev("path_use", x=fb["ref"], via=fb.get("via"), hops=fb.get("hops"), what="cmd",
                                confirmed=True)

    def _answered_before(self, entry: MailboxEntry, rp: ReportPath, now: float) -> str | None:
        """A report of the group heard after an actual send of g that answers it (P1.1 / R34).
        Without a prior send of g, a routine report after via does not close the group."""
        g = entry.grp
        if g is None or not self.cfg.group_ack:
            return None
        refs = self.send_refs.get(g)
        if not refs:
            return None
        untimed = list(self.b.ledger.group_untimed(g).values())
        for x, t in self.group_heard.get(g, {}).items():
            if x == rp.x or t <= rp.heard_at:
                continue
            if all(r != x and t - rh >= ACK_AFTER_VIA_S for r, rh in refs.items()
                   if any(x in ys and r in ys for ys in untimed)):
                return x
        return None

    def _close_group(self, g: str, x: str, now: float, why: str) -> None:
        n = self.b.ledger.group_close(g, now)
        self.b.stats.inc("lt_group_answered")
        log.info("LT2 group %s answered (%s, report %s): %d timed entries dropped", g, why, x, n)
        if self.cfg.claim:
            ev = self._sign(int(now), NOSTR_CLAIM_KIND, [["g", g], ["done", x]])
            self._own(ev.id)
            self.b._spawn(self.b.pool.publish(ev.to_dict(), retry=False))

    def _arm_fallback(self, entry: MailboxEntry, plan: Plan, ref: str, now: float) -> None:
        if not plan.fallback or not entry.fb:
            return
        if entry.grp is None:
            self.b.stats.inc("lt_fallback_no_group")  # no way to recognise the answer: no fallback
            return
        fb = {"g": entry.grp, "ref": ref, "t": now, "xc": entry.payload[:4], "how": plan.how,
              "via": entry.via, "hops": len(plan.route or ()) or None}
        self.fallbacks[entry.event_id] = fb
        fieldlog.ev("fallback", id=entry.event_id, xc=entry.payload[:4], state="armed", ref=ref)
        self.b._spawn(self._fallback(entry, plan, fb))

    async def _fallback(self, entry: MailboxEntry, plan: Plan, fb: dict) -> None:
        await asyncio.sleep(self.cfg.fallback_after_s)
        if self.fallbacks.get(entry.event_id) is not fb:
            return  # answered (or cancelled) meanwhile
        self.fallbacks.pop(entry.event_id, None)
        stats, ledger = self.b.stats, self.b.ledger
        now = self.b.clock()
        ms = round((now - fb["t"]) * 1000)
        if fb["how"] == "path":
            stats.inc("lt_path_cmd_unconfirmed")
            fieldlog.ev("path_use", x=fb["ref"], via=fb.get("via"), hops=fb.get("hops"), what="cmd", confirmed=False)
        if ledger.payload_sent(b"fb" + entry.payload):
            stats.inc("lt_fallback_dup")
            fieldlog.ev("tx_skip", id=entry.event_id, xc=entry.payload[:4], what="fallback", reason="dup_on_air")
            return
        flood = Plan("flood", None, scope=plan.fallback_scope)
        why = self._send_blocked(entry, flood, now)
        if why:
            stats.inc(why)
            fieldlog.ev("tx_skip", id=entry.event_id, xc=entry.payload[:4], what="fallback", reason=self._reason(why))
            return
        ok = await self.b.radio_send(frames.CHANNEL_LIBRETAG, DATA_TYPE_RETRY, entry.payload, None, region=flood.scope,
                                     log_fields={"what": "fallback", "id": entry.event_id, "y": entry.y,
                                                 "at": entry.at, "g": entry.grp})
        fieldlog.ev("fallback", id=entry.event_id, xc=entry.payload[:4], state="fired" if ok else "failed", ms=ms)
        if ok:
            ledger.payload_mark_sent(b"fb" + entry.payload, self.b.clock())
            if self._open_flood(entry, flood):
                ledger.open_tx_add(self.b.clock())
            stats.inc("lt_fallback_sent")
            self.cmd_refs[fb["g"]].setdefault(fb["ref"], fb["t"])  # F10 (normally there since the first send)
            self._cmd_sent_note(entry, fb["ref"], NOTE_CMD_FALLBACK, self.b.clock())
            log.info("LT2 command for %s: no answer in %.0f s, fallback flood (0xFF6C)", entry.y,
                     self.cfg.fallback_after_s)

    # ------------------------------------------------------------ planning (quietmesh.plan)

    def _region(self, which: str | None, report_scope: str | None) -> str | None:
        regs = self.b.regions()
        if which == "narrowest":
            return regs[0] if regs else None
        if which == "country":
            return regs[-1] if regs else None
        if report_scope is None:  # a DIRECT arrival carries no scope: the narrowest we serve
            return regs[0] if regs else None
        return report_scope or None

    def _via_record(self, entry: MailboxEntry, now: float) -> ReportPath | None:
        for v in entry.via_list:
            rp = self.b.ledger.report_path(v, now - self.cfg.report_path_ttl_s)
            if rp is not None:
                return rp
        return None

    def _plan(self, kind: str, entry: MailboxEntry, heard: dict | None, scope: str | None, hash_size: int,
              via_rp: ReportPath | None, blind: bool = False) -> Plan | None:
        """The send for an entry and how its report arrived (`heard`), by quietmesh.plan; None: not from here."""
        radio = self.b.radio
        can_zero = bool(getattr(radio, "supports_direct", False))
        can_path = bool(getattr(radio, "supports_path", False))
        route = entry.route
        if heard is not None and heard.get("path") is None:
            # the route or the path is not known (no route type; companion serial): never a path, never an ACK
            hops = heard.get("hops")
            if kind == "ack":
                return None
            if hops is None:
                if route in ("flood", "both"):
                    return Plan("flood", None, scope=self._region(None, scope or ""), hops=UNKNOWN_HOPS)
                return None
            heard = {"route": heard["route"], "path": ["00"] * hops}  # only its length counts: no path send
            can_path = False
        via_path = [h.hex() for h in via_rp.path] if via_rp is not None and via_rp.path else None
        hs = via_rp.hash_size if (heard and heard["route"] in ("direct", "tdirect") and via_rp is not None) else hash_size
        if kind == "ack":
            forms = "both" if len(entry.payload) == 2 * ACK_LEN else "near" if route == "near" else "routed"
            q = quietmesh.plan("ack", heard, route, via_path=via_path, forms=forms, max_hops=self.cfg.direct_max_hops,
                               can_zero_hop=can_zero, can_path=can_path)
        else:
            q = quietmesh.plan("cmd", heard, route, via_path=via_path, fb=bool(entry.fb),
                               max_hops=self.cfg.direct_max_hops, can_zero_hop=can_zero, can_path=can_path,
                               blind=blind)
        if q["send"] == "none":
            return None
        path = [bytes.fromhex(h) for h in q["path"]]
        if q["send"] == "path" and any(len(h) != hs for h in path):
            return None
        how = q["send"]
        if scope is None and heard is not None and heard["route"] in ("direct", "tdirect") and via_rp is not None:
            # 0.11.2 (P3.3): a DIRECT copy carries no scope; the flood its path was learned from did, and that
            # scope reached the tag, so the fallback flood uses it instead of the narrowest region served here
            scope = via_rp.scope
        flood_scope = self._region(q.get("scope"), scope)
        pl = Plan(how, None if how == "flood" else path, hs, scope=flood_scope if how == "flood" else None,
                  fallback=bool(q.get("fallback")), fallback_scope=flood_scope, form=q.get("form"),
                  tag_path=[bytes.fromhex(h) for h in q.get("tag_path", [])], report_scope=scope)
        pl.hops = 0 if how == "zero-hop" else len(path) if how == "path" else \
            (len(heard["path"]) if heard and heard.get("path") is not None and heard["route"] in ("flood", "tflood")
             else UNKNOWN_HOPS)
        return pl

    def _plan_heard(self, kind: str, entry: MailboxEntry, dg, p: bytes, now: float) -> Plan | None:
        via_rp = self._via_record(entry, now) if dg.is_direct else None
        pl = self._plan(kind, entry, arrival(dg), self._scope_of(dg, p), dg.path_hash_size, via_rp)
        if pl is not None and pl.how == "path":
            pl.path_x = via_rp.x if via_rp is not None and dg.is_direct else p[:TAG_LEN].hex()
        return pl

    def _plan_record(self, kind: str, entry: MailboxEntry, rp: ReportPath, now: float) -> Plan | None:
        via_rp = None
        if rp.is_direct:
            via_rp = rp if rp.path else self._via_record(entry, now)
        pl = self._plan(kind, entry, rp.heard, rp.scope, rp.hash_size, via_rp)
        if pl is not None and pl.how == "path":
            pl.path_x = via_rp.x if via_rp is not None else rp.x
        return pl

    # ------------------------------------------------------------ signed mailbox (PROTOCOL.md 4.2)

    def _lock(self, p: bytes, heard_at: float, now: float) -> set[str]:
        """Lock every key that named x at least anchor_lead_s before the report and fits its commitment c.
        The report's time is when the radio heard it, or when a kind 4243 with this y reached us from a
        relay, whichever was first. Every variant of P (another c) is checked the same way, so a copy with
        a changed c can add a key but never removes the owner's."""
        stats, ledger = self.b.stats, self.b.ledger
        x = p[:TAG_LEN].hex()
        t = min(heard_at, self.relay_reports.get(x, heard_at))
        found = {pk for pk in ledger.lock_candidates(x, t - self.cfg.anchor_lead_s, now)
                 if commit_matches(bytes.fromhex(pk), p)}
        for pk in found:
            if ledger.lock_add(x, pk, now):
                log.info("LT2 report %s: key %s locked", x, pk[:12])
        keys = ledger.locked(x)
        lead = [t - k for pk in found if (k := ledger.key_known_at(x, pk)) is not None]
        fieldlog.ev("lock", x=x, keys=len(keys), new=len(found), lead_s=round(min(lead)) if lead else None)
        if keys:
            stats.inc("lt_lock")
            dropped = ledger.drop_unlocked(x, keys | ledger.lock_candidates(x, t - self.cfg.anchor_lead_s, now))
            if dropped:
                stats.inc("lt_mailbox_unsigned_dropped", dropped)
        else:
            stats.inc("lt_lock_none")
        return keys

    def _may_lock(self, x: str, pubkey: str, now: float) -> bool:
        """Can an event from `pubkey` still go out for report x? Yes before x is heard; afterwards only for a
        locked key, or one that was here anchor_lead_s before the report (a variant of P with another c
        may lock it later)."""
        ledger = self.b.ledger
        rp = ledger.report_path(x, now - self.cfg.report_path_ttl_s)
        if rp is None or pubkey in ledger.locked(x):
            return True
        t = min(rp.heard_at, self.relay_reports.get(x, rp.heard_at))
        return pubkey in ledger.lock_candidates(x, t - self.cfg.anchor_lead_s, now)

    # ------------------------------------------------------------ untimed commands

    def _mailbox_check(self, p: bytes, dg, heard_at: float, now: float) -> None:
        stats, ledger = self.b.stats, self.b.ledger
        y = p[:TAG_LEN].hex()
        entries = ledger.mailbox_match(y, heard_at, now)
        if not entries:
            return
        if now - heard_at > self.cfg.report_max_age_s:
            stats.inc("lt_cmd_report_stale")
            return
        keys = ledger.locked(y)
        signed = [e for e in entries if e.pubkey in keys]
        if not signed:
            stats.inc("lt_cmd_unsigned")  # no key locked, or entries from strangers only: nothing goes out
            return
        for pk in dict.fromkeys(e.pubkey for e in signed):
            # per locked key the newest entry (highest created_at, ties: seen first; PROTOCOL.md 4.2, F6): a lost
            # deletion or a second controller leaves an older command next to its replacement, which must not
            # go first. Among the newest, the one whose route allows sending from here.
            mine = market.newest_of_key([e for e in signed if e.pubkey == pk])
            chosen = next(((e, pl) for e in mine for pl in [self._plan_heard("cmd", e, dg, p, now)] if pl is not None),
                          None)
            if chosen is None:
                stats.inc("lt_cmd_route_too_far")  # left for a nearer bridge: y stays unanswered here
                fieldlog.ev("tx_skip", id=mine[0].event_id, y=y, xc=mine[0].payload[:4],
                            reason="not_direct" if mine[0].route in ("near", "direct") else "no_path")
                continue
            entry, plan = chosen
            # F9: the report counts as answered once the frame went out or a "command sent" note came, not before
            if ledger.answered(f"{y}:{pk}") or entry.event_id in self.cmd_busy:
                stats.inc("lt_cmd_already_answered")
                continue
            self._spawn_deliver(entry, plan, p if len(p) == REPORT_P_LEN else None, y, heard_at,
                                self._answer_wait(entry, y, heard_at, now))

    def _answer_wait(self, entry: MailboxEntry, x: str, heard_at: float, now: float) -> float:
        """How long after report x was heard the entry waits for the owner's deletion: answer_wait_s when a
        command of its group already went out for another report (not a copy of x), else 0. The report may be
        the tag's answer; the app deletes the group's entries once it sees CMD_ACK in it. Every transmission of
        the group counts (untimed, timed, fallback, another bridge's "command sent" note); an entry made before
        this bridge started waits until a send of its group is known, since sends before a restart are not (F10)."""
        g = entry.grp
        if not g or self.cfg.answer_wait_s <= 0:
            return 0.0
        refs = self.cmd_refs.get(g)
        if not refs:
            return self.cfg.answer_wait_s if entry.created_at < self.started_at else 0.0
        untimed = list(self.b.ledger.group_untimed(g).values())
        for r in refs:
            if r == x or any(x in ys and r in ys for ys in untimed):
                continue  # the report the command went for, or a copy of it
            return self.cfg.answer_wait_s
        return 0.0

    def _late(self, y: str, pubkey: str, now: float) -> None:
        """A late entry (PROTOCOL.md 4.2): an untimed entry from a key report y locked, arriving after the
        report. It goes out at once while the report is at most late_max_s old (the tag listens 60 s)."""
        stats, ledger = self.b.stats, self.b.ledger
        if pubkey not in ledger.locked(y):
            return
        p = self.heard_p.get(y)  # first live hearing on our radio, this run (the claim proof needs it)
        rp = ledger.report_path(y, now - self.cfg.report_path_ttl_s)
        if p is None or rp is None or now - rp.heard_at > self.cfg.late_max_s:
            stats.inc("lt_cmd_late_too_late")
            return
        entries = market.newest_of_key([e for e in ledger.mailbox_match(y, now + 1, now) if e.pubkey == pubkey])
        chosen = next(((e, pl) for e in entries for pl in [self._plan_record("cmd", e, rp, now)] if pl is not None),
                      None)
        if chosen is None:
            stats.inc("lt_cmd_route_too_far")
            return
        entry, plan = chosen
        if ledger.answered(f"{y}:{pubkey}") or entry.event_id in self.cmd_busy:
            return  # this key already got its command out for this report
        stats.inc("lt_cmd_late")
        self._spawn_deliver(entry, plan, p, y, rp.heard_at, self._answer_wait(entry, y, rp.heard_at, now), late=True)

    def _spawn_deliver(self, entry: MailboxEntry, plan: Plan, p: bytes | None, y: str, heard_at: float,
                       answer_wait_s: float, late: bool = False) -> None:
        self.cmd_busy.add(entry.event_id)

        async def run():
            try:
                await self._deliver(entry, plan, p, y, heard_at, answer_wait_s, late)
            finally:
                self.cmd_busy.discard(entry.event_id)

        self.b._spawn(run())

    def _rank(self, entry: MailboxEntry, pubkey: str, hops: int, score: bytes) -> tuple:
        ps = entry.p
        return (ps.index(pubkey) if pubkey in ps else (len(ps) if ps else 0), hops, score)

    def _counts(self, entry: MailboxEntry, pubkey: str, proof: str | None, p: bytes | None) -> bool:
        """A rival claim counts from a configured peer. An ACK claim (one trust rule in all three bridges) also
        from an announced bridge or one the entry names in "p", without a proof: an ACK can never cause a flood.
        A command claim for an untimed entry also from an announced bridge (or one the entry names) that proves
        it heard the report. Timed command entries have no secret to prove hearing with, so only peers count
        there. An ignored claim costs at worst a second transmission (PROTOCOL.md 4.1, "Claims")."""
        if entry.ack:
            return pubkey in self.peers or pubkey in self.announced or pubkey in entry.p
        return market.cmd_claim_counts(pubkey in self.peers, pubkey in self.announced, pubkey in entry.p,
                                       entry.at is not None, proof, p, pubkey)

    def _note_counts(self, entry: MailboxEntry, pubkey: str) -> bool:
        """An "ack sent" note counts under the same rule as an ACK claim."""
        return self.known(pubkey) or pubkey in entry.p

    def _note_trusted(self, entry: MailboxEntry, pubkey: str) -> bool:
        """A "command sent" note that settles the entry: from a configured peer, or a key the owner named in p."""
        return pubkey in self.peers or pubkey == self.pubkey or pubkey in entry.p

    def _noted(self, entry: MailboxEntry, y: str, since: float) -> bool:
        return any(t >= since and self._note_counts(entry, pk) for t, pk in self.ack_notes.get(y, ()))

    async def _claim(self, entry: MailboxEntry, hops: int | None, wait_s: float, p: bytes | None = None,
                     y: str | None = None) -> int:
        """Publish a kind 24244 claim for the entry's `y` (without waiting for the relays), wait `wait_s`, and
        return this bridge's place among the counted claims of the same kind: 0 won, 1 the runner-up, ..."""
        y = y or entry.y
        hops = hops if hops is not None else UNKNOWN_HOPS
        now = self.b.clock()
        tags = [["y", y], ["hops", str(hops)]]
        if entry.ack:
            tags.append(["a", "1"])  # an ACK claim: never part of a command's election, and no proof
        elif p is not None and self.key and entry.at is None:
            tags.append(["proof", market.claim_proof(p, self.pubkey)])
        claim = self._sign(int(now), NOSTR_CLAIM_KIND, tags)
        mine = self._rank(entry, claim.pubkey, hops, claim_score(claim.pubkey, bytes.fromhex(y)))
        self._own(claim.id)
        self.b._spawn(self.b.pool.publish(claim.to_dict(), retry=False))
        await asyncio.sleep(wait_s)
        now = self.b.clock()
        same = [c for c in self.claims.get(y, ()) if now - c[0] <= CLAIM_MAX_AGE_S and c[3] != claim.id
                and c[4] != claim.pubkey and c[6] == entry.ack]
        rivals = [self._rank(entry, c[4], c[1], c[2]) for c in same if self._counts(entry, c[4], c[5], p)]
        ignored = len(same) - len(rivals)
        if ignored > 0:
            self.b.stats.inc("lt_claim_ignored", ignored)
        place = sum(1 for r in rivals if r < mine)
        fieldlog.ev("claim", id=claim.id, y=y, own=True, hops=hops, won=place == 0, place=place, rivals=len(rivals),
                    ignored=ignored or None, wait_ms=round(wait_s * 1000), at=entry.at, ack=entry.ack or None)
        return place

    def _inflight(self, key: str) -> None:
        """Mark an ACK for this report (y, or via@at for a slot) as on its way: a command for it waits."""
        try:
            self.ack_inflight[key] = asyncio.get_running_loop().create_future()
        except RuntimeError:
            pass

    async def _after_ack(self, key: str) -> None:
        """A command for the same report and window goes ack_before_cmd_s after its ACK (the app set MORE): it
        waits for an ACK still on its way, and keeps the gap also after one that has just gone out (a slot's
        ACK and command fall due at the same `at`)."""
        fut = self.ack_inflight.get(key)
        if fut is not None and not fut.done():
            await fut
        done = self.ack_done.get(key)
        wait = done + self.cfg.ack_before_cmd_s - self.b.clock() if done is not None else 0
        if wait > 0:
            await asyncio.sleep(wait)
            self.b.stats.inc("lt_cmd_after_ack")

    def _ack_finished(self, key: str) -> None:
        self.ack_done[key] = self.b.clock()
        self.ack_done.move_to_end(key)
        while len(self.ack_done) > 2048:
            self.ack_done.popitem(last=False)
        fut = self.ack_inflight.pop(key, None)
        if fut is not None and not fut.done():
            fut.set_result(None)

    async def _deliver(self, entry: MailboxEntry, plan: Plan, p: bytes | None, ref: str, heard_at: float,
                       answer_wait_s: float = 0.0, late: bool = False) -> None:
        stats = self.b.stats
        if not self.b.ledger.mailbox_pending(entry.event_id):
            stats.inc("lt_cmd_cancelled_meanwhile")
            return
        why = self._send_blocked(entry, plan, self.b.clock())
        if why:  # before the claim: a bridge that may not send must not win the round and silence the others
            stats.inc(why)
            fieldlog.ev("tx_skip", id=entry.event_id, y=ref, xc=entry.payload[:4], reason=self._reason(why))
            return
        if not await self._deletion_gate(entry, ref):
            return
        if self._cmd_noted(entry):
            # another bridge already put this entry on air (its note came before our round, or before the entry
            # reached us): the report is answered for this key
            stats.inc("lt_cmd_noted_skip")
            fieldlog.ev("tx_skip", id=entry.event_id, y=ref, xc=entry.payload[:4], reason="noted")
            return
        place = await self._claim(entry, plan.hops, self.cfg.claim_wait_s, p, ref) if self.cfg.claim else 0
        step = self._round_step("round", place, entry, ref, heard_at, late=late)
        if step in ("takeover", "wait"):
            step = await self._cmd_takeover(entry, ref, heard_at, answer_wait_s if place else 0.0, late, place)
            if step == "send" and place:
                stats.inc("lt_cmd_takeover")  # the winner sent no "command sent" note in time: the runner-up sends
                fieldlog.ev("cmd_takeover", id=entry.event_id, y=ref, xc=entry.payload[:4])
        if step != "send":
            # the winner's "command sent" note (_on_cmd_note) sets the group's ref and closes the report's copies;
            # without it the next copy of the report gets another round
            stat, reason = ("lt_cmd_lost_claim", "lost_claim") if place else \
                ("lt_cmd_noted_skip", "noted") if step == "noted" else ("lt_cmd_answered_skip", "answered")
            stats.inc(stat)
            fieldlog.ev("tx_skip", id=entry.event_id, y=ref, xc=entry.payload[:4], reason=reason, place=place)
            return
        if answer_wait_s > 0:
            # after the claim round (the proof needs P still secret): the report may be the tag's answer, and
            # the owner's app deletes the group's entries once it sees CMD_ACK in it
            stats.inc("lt_cmd_answer_wait")
            await asyncio.sleep(max(0.0, heard_at + answer_wait_s - self.b.clock()))
            if not self.b.ledger.mailbox_pending(entry.event_id):
                stats.inc("lt_cmd_answered_skip")
                fieldlog.ev("tx_skip", id=entry.event_id, y=ref, xc=entry.payload[:4], reason="answered")
                return
        await self._after_ack(ref)
        if self._replaced(entry, ref):
            stats.inc("lt_cmd_replaced_skip")
            fieldlog.ev("tx_skip", id=entry.event_id, y=ref, xc=entry.payload[:4], reason="replaced")
            return  # nothing is marked here: the newer entry has its own delivery (_late)
        ok, _ = await self._send(entry, plan)
        if ok:
            now = self.b.clock()
            for ey in self.b.ledger.entry_ys(entry.event_id):
                self.b.ledger.answer(f"{ey}:{entry.pubkey}", now)  # F9: answered once the frame went out
            if entry.grp:
                self.send_refs[entry.grp][ref] = heard_at
                self.cmd_refs[entry.grp][ref] = heard_at
            self._cmd_sent_note(entry, ref, NOTE_CMD_SENT, now)
            self._arm_fallback(entry, plan, ref, now)

    def _replaced(self, entry: MailboxEntry, ref: str) -> bool:
        """During the round or a wait a newer entry of the same key for report ref came, or the report was already
        answered for this key: the newer one went out first, or a trusted note settled the report. The owner replaced
        this command, and only its deletion is missing (PROTOCOL.md 4). Its own send marks the report only later."""
        now = self.b.clock()
        return self.b.ledger.answered(f"{ref}:{entry.pubkey}") or any(e.pubkey == entry.pubkey and e.created_at > entry.created_at
                   for e in self.b.ledger.mailbox_match(ref, now + 1, now))

    def _hint_wait(self, place: int) -> float:
        return market.HINT_WAIT_S + (self.cfg.cmd_takeover_s if place else 0.0)

    def _round_step(self, stage: str, place: int, entry: MailboxEntry, ref: str, heard_at: float,
                    answer_wait_s: float = 0.0, late: bool = False, hint_over: bool = False) -> str:
        now, hint = self.b.clock(), self._cmd_hint(entry, heard_at)
        hint_age = None if hint is None else self._hint_wait(place) if hint_over else now - hint
        pending = self.b.ledger.mailbox_pending(entry.event_id) \
            and not (hint is not None and self._answer_heard(entry, ref, heard_at))
        return market.cmd_round_step(stage, place, self._cmd_noted(entry), pending, now - heard_at,
                                     self.cfg.late_max_s, answer_wait_s, self.cfg.cmd_takeover_s,
                                     hint_age, late, market.HINT_WAIT_S)

    async def _cmd_takeover(self, entry: MailboxEntry, ref: str, heard_at: float, answer_wait_s: float,
                            late: bool, place: int) -> str:
        """The runner-up of a lost command round: "send" when the winner's "command sent" note does not come within
        cmd_takeover_s after the round and the report is still at most late_max_s old (PROTOCOL.md 4.1). When a
        send of the entry's group is known (answer_wait_s > 0), the winner may be in its answer wait: no takeover
        before cmd_takeover_s after that wait ended (PROTOCOL.md 4.3). A note of a key that is only announced holds
        back the runner-up, and also the winner (place 0), for _hint_wait."""
        if place:
            await asyncio.sleep(self.cfg.cmd_takeover_s)
        aw, hint_over = answer_wait_s, False
        while True:
            hint = self._cmd_hint(entry, heard_at)
            step = self._round_step("takeover", place, entry, ref, heard_at, aw, late, hint_over)
            if step != "wait":
                break
            self.b.stats.inc("lt_cmd_takeover_waits")
            until = heard_at + aw + self.cfg.cmd_takeover_s if aw > 0 else 0.0
            if hint is not None:
                until, hint_over = max(until, hint + self._hint_wait(place)), True
            await asyncio.sleep(max(0.0, until - self.b.clock()))
            aw = 0.0
        if step == "gone" and self.b.ledger.mailbox_pending(entry.event_id):  # not deleted: a replacement still goes
            for ey in self.b.ledger.entry_ys(entry.event_id):  # the tag answered: no send for another copy either
                self.b.ledger.answer(f"{ey}:{entry.pubkey}", self.b.clock())
        return step

    def _timed_blocked(self, entry: MailboxEntry, now: float) -> str | None:
        """Why a timed command may not go out now (A3, A4, groups), or None. ACKs have their own budget."""
        ledger, cfg = self.b.ledger, self.cfg
        if entry.grp is not None and ledger.group_done(entry.grp):
            return "lt_cmd_group_done"
        if entry.ack:
            return None
        last = ledger.timed_tx_last(entry.via)
        if last is not None and now - last < cfg.timed_via_gap_s:
            return "lt_cmd_timed_via_gap"
        if ledger.timed_tx_count(now - 3600) >= cfg.timed_per_hour:
            return "lt_cmd_timed_hourly_cap"
        if entry.blind and (ledger.blind_tx_count(now - 86400, entry.via) >= cfg.blind_per_via_24h
                            or ledger.blind_tx_count(now - 86400, f"pk:{entry.pubkey}") >= cfg.blind_per_via_24h
                            or ledger.blind_tx_count(now - 86400) >= cfg.blind_per_24h):
            return "lt_cmd_blind_cap"
        return None

    def _open_flood(self, entry: MailboxEntry, plan: Plan) -> bool:
        """A flood for an entry that names no bridge: the free tier with its own cap."""
        return plan.how == "flood" and not (self.pubkey and self.pubkey in entry.p)

    def _send_blocked(self, entry: MailboxEntry, plan: Plan, now: float) -> str | None:
        """Airtime order (PROTOCOL.md 4.1): timed entries use at most a share of the #libretag budget, so
        answers to a report keep the rest; floods of open entries have their own hourly cap."""
        cfg = self.cfg
        if entry.at is not None and cfg.timed_airtime_share < 1:
            budget = self.b.lt_airtime
            secs = self.b.airtime_s(len(entry.payload), len(plan.route or ()), plan.path_hash_size, plan.scope)
            if budget.used(now) + secs > budget.cap_s * cfg.timed_airtime_share + 1e-9:
                return "lt_cmd_timed_airtime_share"
        if self._open_flood(entry, plan) and self.b.ledger.open_tx_count(now - 3600) >= cfg.open_floods_per_hour:
            return "lt_cmd_open_flood_cap"
        return None

    @staticmethod
    def _reason(stat: str) -> str:
        """Field log tx_skip reason for a counter."""
        return {"lt_cmd_timed_via_gap": "via_gap", "lt_cmd_timed_hourly_cap": "hourly_cap",
                "lt_cmd_timed_airtime_share": "airtime", "lt_cmd_open_flood_cap": "hourly_cap",
                "lt_cmd_group_done": "group_done", "lt_cmd_blind_cap": "hourly_cap",
                "lt_ack_hourly_cap": "hourly_cap"}.get(stat, stat)

    async def _send(self, entry: MailboxEntry, plan: Plan) -> tuple[bool, str | None]:
        """Transmit a command entry by its plan. (True, None) when the radio took it; else (False, why):
        "radio" (the radio refused or is down: a timed entry retries), "blocked", "dup", "cancelled",
        "group_done"."""
        stats, ledger = self.b.stats, self.b.ledger
        if ledger.mailbox_sent(entry.event_id):
            stats.inc("lt_cmd_heard_meanwhile")
            fieldlog.ev("tx_skip", id=entry.event_id, y=entry.y, xc=entry.payload[:4], reason="dup_on_air")
            return False, "dup"
        if not ledger.mailbox_pending(entry.event_id):
            stats.inc("lt_cmd_cancelled_meanwhile")  # deleted (NIP-09) while waiting for the claim or `at`
            fieldlog.ev("tx_skip", id=entry.event_id, y=entry.y, xc=entry.payload[:4], reason="cancelled")
            return False, "cancelled"
        now = self.b.clock()
        if ledger.payload_sent(entry.payload):
            ledger.mailbox_mark_sent(entry.event_id, now)
            stats.inc("lt_cmd_dup_payload")  # A6: this Pc already went out (a copy under another key)
            fieldlog.ev("tx_skip", id=entry.event_id, y=entry.y, xc=entry.payload[:4], reason="dup_on_air")
            return False, "dup"
        why = self._timed_blocked(entry, now) if entry.at is not None else None
        why = why or self._send_blocked(entry, plan, now)
        if why:
            stats.inc(why)
            fieldlog.ev("tx_skip", id=entry.event_id, y=entry.y, xc=entry.payload[:4], how=plan.how, at=entry.at,
                        reason=self._reason(why))
            log.warning("LT2 command for %s not sent: %s", entry.y, why)
            return False, "group_done" if why == "lt_cmd_group_done" else "blocked"
        if entry.at is not None and not self.b.health.can_send():
            fieldlog.ev("tx_skip", id=entry.event_id, y=entry.y, xc=entry.payload[:4], at=entry.at, reason="radio")
            return False, "radio"
        late_ms = round((self.b.clock() - entry.at) * 1000) if entry.at is not None else None
        ok = await self.b.radio_send(frames.CHANNEL_LIBRETAG, frames.DATA_TYPE_LIBRETAG, entry.payload,
                                     plan.route, plan.path_hash_size, region=plan.scope,
                                     log_fields={"what": "cmd", "id": entry.event_id, "y": entry.y, "at": entry.at,
                                                 "late_ms": late_ms, "via": entry.via, "g": entry.grp,
                                                 "open": not entry.p or None})
        if not ok:
            return False, "radio"
        now = self.b.clock()
        ledger.payload_mark_sent(entry.payload, now)
        if self._open_flood(entry, plan):
            ledger.open_tx_add(now)
        if entry.at is not None:
            ledger.timed_tx_add(entry.via, now)
            if entry.blind:
                ledger.blind_tx_add(entry.via, now)
                if entry.pubkey:
                    ledger.blind_tx_add(f"pk:{entry.pubkey}", now)
        if plan.how in ("path", "zero-hop"):
            for v in entry.via_list:
                ledger.report_path_touch(v, now)  # R33: renew path/lock TTL on active use
        ledger.mailbox_mark_sent(entry.event_id, now)
        stats.inc(f"lt_cmd_sent_{'direct' if plan.how == 'path' else plan.how}")
        log.info("LT2 command for %s sent %s%s%s%s", entry.y, plan.how,
                 f" via {len(plan.route)} hops" if plan.route else "", " (timed)" if entry.at is not None else "",
                 "" if entry.p else " (open)")
        return True, None

    # ------------------------------------------------------------ ACK entries (PROTOCOL.md 4.3)

    def _ack_check(self, y: str, now: float) -> None:
        """Live ACK entries for report y: send each locked key's first one (once per key and report) while the
        report is at most late_max_s old. Works from the persisted lock and path store (R25)."""
        if not self.cfg.acks:
            return
        ledger, stats = self.b.ledger, self.b.stats
        entries = ledger.ack_match(y, now)
        if not entries:
            return
        rp = ledger.report_path(y, now - self.cfg.report_path_ttl_s)
        if rp is None:
            return  # not heard (yet): a copy that reaches us later triggers it
        if now - rp.heard_at > self.cfg.late_max_s:
            stats.inc("lt_ack_too_late")
            return
        keys = ledger.locked(y)
        for e in entries:
            if e.pubkey not in keys:
                stats.inc("lt_ack_unsigned")
                continue
            plan = self._plan_record("ack", e, rp, now)
            if plan is None:
                stats.inc("lt_ack_not_from_here")  # heard over 3+ hops, a DIRECT copy without near, no path
                fieldlog.ev("tx_skip", id=e.event_id, y=y, xa=e.payload[:4],
                            reason="no_path" if e.route == "direct" else "not_direct")
                ledger.answer(f"ack:{e.event_id}", now)
                ledger.mailbox_mark_sent(e.event_id, now)  # never sent from here: never due again
                continue
            if not ledger.answer(f"ack:{y}:{e.pubkey}", now):
                stats.inc("lt_ack_already")
                continue
            self._inflight(y)
            self.b._spawn(self._deliver_ack(e, plan, y, rp, None))

    def _ack_datagram(self, entry: MailboxEntry, plan: Plan) -> tuple[bytes, bytes]:
        """(the 13 B Pa this send carries, the datagram on air)."""
        two = len(entry.payload) == 2 * ACK_LEN
        if plan.form == "near":
            pa = entry.payload[:ACK_LEN]
            return pa, pa
        pa = entry.payload[ACK_LEN:] if two else entry.payload[:ACK_LEN]
        return pa, quietmesh.ack_routed(pa, plan.path_hash_size, plan.tag_path)

    async def _deliver_ack(self, entry: MailboxEntry, plan: Plan, y: str, rp: ReportPath, at: int | None,
                           key: str | None = None) -> bool:
        key = key or y
        try:
            return await self._deliver_ack_inner(entry, plan, y, rp, at)
        finally:
            self._ack_finished(key)

    def _ack_reserve(self, now: float) -> bool:
        """Reserve one slot of the hourly ACK budget before any wait or claim round: a bridge at the cap must
        not claim (it would win the round and keep the others from sending). Sends in progress count."""
        if self.b.ledger.ack_tx_count(now - 3600) + self.ack_reserved >= self.cfg.acks_per_hour:
            return False
        self.ack_reserved += 1
        return True

    async def _deliver_ack_inner(self, entry: MailboxEntry, plan: Plan, y: str, rp: ReportPath,
                                 at: int | None) -> bool:
        stats, cfg = self.b.stats, self.cfg
        if not self._ack_reserve(self.b.clock()):
            stats.inc("lt_ack_hourly_cap")
            what = "ack_near" if plan.form == "near" else "ack_routed"
            fieldlog.ev("tx_skip", id=entry.event_id, y=y, what=what, at=at, reason="hourly_cap")
            if at is not None:
                self._miss(entry, "blocked", self.b.clock())  # a timed ACK that falls due and is not sent
            return False
        try:
            return await self._deliver_ack_reserved(entry, plan, y, rp, at)
        finally:
            self.ack_reserved -= 1

    async def _ack_takeover(self, entry: MailboxEntry, y: str, rp: ReportPath, t0: float) -> bool:
        """The runner-up of a lost ACK round: send when the winner's "ack sent" note does not come within
        ack_takeover_s after the round while the copy is still within ack_live_window_s."""
        await asyncio.sleep(self.cfg.ack_takeover_s)
        if self._noted(entry, y, t0 - 1):
            return False
        return self.b.clock() - rp.heard_at <= self.cfg.ack_live_window_s

    async def _deliver_ack_reserved(self, entry: MailboxEntry, plan: Plan, y: str, rp: ReportPath,
                                    at: int | None) -> bool:
        stats, ledger, cfg = self.b.stats, self.b.ledger, self.cfg
        pa, dg = self._ack_datagram(entry, plan)
        what = "ack_near" if plan.form == "near" else "ack_routed"
        skip = lambda reason: fieldlog.ev("tx_skip", id=entry.event_id, y=y, xa=pa[:4], what=what,  # noqa: E731
                                          at=at, reason=reason)
        t0 = self.b.clock()
        if at is not None:
            wait = at - self.b.clock()
            if wait > 0:
                await asyncio.sleep(wait)
        elif plan.form == "near":
            await asyncio.sleep(self.b.rng.uniform(cfg.ack_jitter_min_s, cfg.ack_jitter_max_s))
        elif not rp.is_direct and cfg.claim:
            # the first routed ACK of a flood: several bridges may have heard it over hops
            place = await self._claim(entry, plan.hops, cfg.claim_routed_ack_s, None, y)
            if place == 0 and self._noted(entry, y, t0 - 1):
                stats.inc("lt_ack_note_seen")  # a bridge in direct range answered already
                skip("ack_note")
                return False
            if place == 1 and await self._ack_takeover(entry, y, rp, t0):
                stats.inc("lt_ack_takeover")  # the winner sent no note in time: the runner-up answers
                fieldlog.ev("ack_takeover", id=entry.event_id, y=y, xa=pa[:4])
            elif place != 0:
                stats.inc("lt_ack_lost_claim")
                skip("lost_claim")
                return False
        if ledger.payload_sent(b"ack" + pa):
            stats.inc("lt_ack_dup_on_air")
            skip("dup_on_air")
            return False
        if not ledger.mailbox_pending(entry.event_id):
            skip("cancelled")
            return False
        until = (at + cfg.timed_retry_until_s) if at is not None else None
        max_tries = self._max_tries()
        tries = 0
        while True:
            tries += 1
            ok = self.b.health.can_send() and await self.b.radio_send(
                frames.CHANNEL_LIBRETAG, frames.DATA_TYPE_LIBRETAG, dg, plan.route, plan.path_hash_size, spend=False,
                priority_now=True, log_fields={"what": what, "xa": pa[:4], "id": entry.event_id, "y": y, "at": at,
                                               "tries": tries,
                                               "late_ms": round((self.b.clock() - at) * 1000) if at else None})
            if ok or until is None or self.b.clock() + cfg.timed_retry_s > until or tries >= max_tries:
                break
            await asyncio.sleep(cfg.timed_retry_s)
        if not ok:
            if at is not None:
                self._miss(entry, "radio", self.b.clock())
            return False
        now = self.b.clock()
        ledger.ack_tx_add(now)
        ledger.payload_mark_sent(b"ack" + pa, now)
        ledger.mailbox_mark_sent(entry.event_id, now)
        stats.inc("lt_ack_sent_near" if plan.form == "near" else "lt_ack_sent_routed")
        ledger.report_path_touch(y, now)
        for v in entry.via_list:
            ledger.report_path_touch(v, now)  # R33: renew record and lock on both near and routed ACKs
        if plan.form == "routed":
            if rp.is_direct and (not rp.path or rp.scope is None) and \
                    len(plan.tag_path or []) <= quietmesh.PATH_MAX_HOPS:
                ledger.report_path_learn(y, plan.tag_path, plan.path_hash_size, now,
                                         scope=plan.report_scope)  # the path (and its flood's scope) under the new x
            self.path_sends[y] = {"t": now, "via": entry.via, "hops": len(plan.tag_path)}
            while len(self.path_sends) > 2048:
                self.path_sends.popitem(last=False)
        log.info("LT2 ACK for %s sent %s%s", y, plan.form, f" along {len(plan.route)} hops" if plan.route else "")
        tags = [["y", y], ["ack", NOTE_ACK_NEAR if plan.form == "near" else NOTE_ACK_ROUTED], ["e", entry.event_id]]
        if plan.form == "routed":
            n = len(plan.tag_path)
            tags.append(["hops", str(n)])  # path entries in the routed ACK (1..3)
            if plan.path_x and n <= quietmesh.PATH_MAX_HOPS:
                # the path record the tag's next routed copy names (PROTOCOL.md 4.3); with 3 hops the ACK is
                # evidence only: the tag stores no path, so no later command may name it as via
                tags.append(["via", plan.path_x])
        if at is not None:
            tags.append(["at", str(at)])
        self._note(tags, now)
        return True

    # ------------------------------------------------------------ timed entries (slots, PROTOCOL.md 2.6)

    async def timed_loop(self) -> None:
        while True:
            try:
                self.timed_tick(self.b.clock())
            except Exception:  # noqa: BLE001  (one bad tick must not end every later slot)
                log.exception("timed tick")
            await asyncio.sleep(TIMED_TICK_S)

    def _max_tries(self) -> int:
        """Tries of a timed send within its retry window (also a bound when the clock does not move)."""
        return int(self.cfg.timed_retry_until_s / max(self.cfg.timed_retry_s, 0.001)) + 1

    def _final(self, rows: list[MailboxEntry], now: float) -> None:
        for e in rows:
            prefix = "a:" if e.ack else ""
            self.b.ledger.answer(f"{prefix}{e.y}:{e.pubkey or ''}", now)

    def timed_tick(self, now: float) -> None:
        """Start the delivery of every timed entry whose claim time (`at` - claim lead) has come. An entry is
        answered (never due again) only once its outcome is known: sent, missed, or not for this bridge."""
        ledger, cfg = self.b.ledger, self.cfg
        groups: dict[str, list[MailboxEntry]] = {}
        for e in ledger.mailbox_timed_due(now + cfg.timed_claim_lead_s, now):
            if e.event_id not in self.timed_busy:
                groups.setdefault(e.event_id, []).append(e)
        # ACKs first: a command for the same slot waits for its ACK
        for rows in sorted(groups.values(), key=lambda r: (r[0].at, 0 if r[0].ack else 1)):
            entry = rows[0]
            rp = self._via_record(entry, now)
            if rp is None and not entry.blind:
                self.b.stats.inc("lt_cmd_timed_no_path")  # never caught report `via`: not near the tracker
                self._final(rows, now)
                continue
            if rp is not None and rp.x != entry.via:
                ledger.entry_mark_vias(entry.event_id, rp.x)
                entry.via = rp.x
            if now > entry.at + cfg.timed_retry_until_s:
                self._miss(entry, "late", now)  # the bridge was down (or busy) at `at`
                self._final(rows, now)
                continue
            self.timed_busy.add(entry.event_id)
            if entry.ack:
                self._inflight(f"{entry.via}@{entry.at}")
            self.b._spawn(self._deliver_timed(entry, rows, rp))

    async def _timed_gate(self, entry: MailboxEntry) -> bool:
        """The deletion gate of a timed entry, asked again until the end of the slot's retry window."""
        for _ in range(self._max_tries()):
            if await self._deletion_gate(entry, entry.y):
                return True
            if not self.b.ledger.mailbox_pending(entry.event_id) \
                    or self.b.clock() + self.cfg.timed_retry_s > entry.at + self.cfg.timed_retry_until_s:
                break
            await asyncio.sleep(self.cfg.timed_retry_s)
        return False

    async def _deliver_timed(self, entry: MailboxEntry, rows: list[MailboxEntry], rp: ReportPath | None) -> None:
        stats, ledger, cfg = self.b.stats, self.b.ledger, self.cfg
        key = f"{entry.via}@{entry.at}"
        try:
            now = self.b.clock()
            if rp is not None and entry.pubkey not in ledger.locked(rp.x):
                stats.inc("lt_cmd_unsigned")  # not signed by the key report `via` committed to
                return
            if rp is not None and not (rp.heard_at - cfg.timed_max_late_s <= entry.at
                                       <= max(rp.heard_at, rp.used_at or 0) + cfg.timed_max_after_report_s):
                stats.inc("lt_spam_timed_window")  # A1, for entries that came before report `via`
                return
            if entry.grp is not None and not ledger.group_done(entry.grp) and rp is not None:
                x = self._answered_before(entry, rp, now)
                if x is not None:  # the tracker reported again after this entry's anchor: the slot is useless
                    self._close_group(entry.grp, x, now, "next report, seen at the slot")
            if entry.grp is not None and ledger.group_done(entry.grp):
                stats.inc("lt_cmd_group_done")
                fieldlog.ev("tx_skip", id=entry.event_id, y=entry.y, at=entry.at, reason="group_done")
                return
            if entry.ack:
                plan = self._plan_record("ack", entry, rp, now)
                if plan is None:
                    self._miss_no_path(entry, now)
                    return
                if not ledger.answer(f"ack:{entry.via}@{entry.at}:{entry.pubkey}", now):
                    return  # one per timed slot
                if await self._deliver_ack(entry, plan, entry.y, rp, entry.at, key=key):
                    stats.inc("lt_ack_timed_sent")
                return
            if not entry.ack and ledger.payload_sent(entry.payload):
                ledger.mailbox_mark_sent(entry.event_id, now)
                stats.inc("lt_cmd_dup_payload")
                return
            plan = self._plan("cmd", entry, None, None, 1, None, blind=True) if rp is None else \
                self._plan_record("cmd", entry, rp, now)
            if plan is None:
                stats.inc("lt_cmd_route_too_far")
                self._miss_no_path(entry, now)
                return
            why = self._timed_blocked(entry, now) or self._send_blocked(entry, plan, now)
            if not why and not await self._timed_gate(entry):
                if ledger.mailbox_pending(entry.event_id):
                    self._miss(entry, "blocked", self.b.clock())  # the relays did not answer until the slot was over
                return
            if why:
                stats.inc(why)
                if why == "lt_cmd_group_done":
                    return
                self._miss(entry, "blocked", now)
                return
            wait = max(entry.at - self.b.clock(), 0.0)
            if cfg.claim:
                if await self._claim(entry, plan.hops, max(wait, cfg.claim_wait_s)) != 0:
                    stats.inc("lt_cmd_lost_claim")
                    return
            elif wait:
                await asyncio.sleep(wait)
            await self._after_ack(key)
            until = entry.at + cfg.timed_retry_until_s
            tries = 0
            while True:
                tries += 1
                ok, why = await self._send(entry, plan)
                if ok or why != "radio" or self.b.clock() + cfg.timed_retry_s > until or tries >= self._max_tries():
                    break
                stats.inc("lt_cmd_timed_retry")
                await asyncio.sleep(cfg.timed_retry_s)
            if ok:
                stats.inc("lt_cmd_timed_sent")
                if entry.grp:
                    t_ref = rp.heard_at if rp else self.b.clock()
                    self.send_refs[entry.grp][entry.via] = t_ref
                    self.cmd_refs[entry.grp][entry.via] = t_ref  # F10: report via + 1 may be the answer
                self._cmd_sent_note(entry, entry.via, NOTE_CMD_SENT, self.b.clock())
                self._arm_fallback(entry, plan, entry.via, self.b.clock())
            elif why in ("radio", "blocked"):
                self._miss(entry, why, self.b.clock())
        finally:
            self._final(rows, self.b.clock())
            self.timed_busy.discard(entry.event_id)
            fut = self.ack_inflight.pop(key, None) if entry.ack else None  # an ACK that never started
            if fut is not None and not fut.done():
                fut.set_result(None)
