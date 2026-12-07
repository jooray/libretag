"""State definitions for the LibreTag multi-actor protocol model.

Models the exact separated knowledge (epistemic state) of every actor:
  - Tag (firmware LT2 / Quiet Mesh 0.10.6)
  - MeshCore Radio Medium & Region Topology
  - 1..N Bridges with distinct implementation profiles (Python, Android, Own-Node, Heltec ESP32-S3)
  - Nostr Relays (latency, ephemeral 24244 drops, expirations)
  - 1..M Clients (Android app, PWA, control-share device)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class LinkMode(str, Enum):
    FAR = "FAR"
    NEAR = "NEAR"
    ROUTED = "ROUTED"


class TagMode(str, Enum):
    IDLE = "IDLE"
    TRACK = "TRACK"
    LOST = "LOST"


class QuietReason(str, Enum):
    NONE = "none"
    ZONE = "zone"
    OWNER = "owner"
    PARKED = "parked"


class CopyKind(int, Enum):
    FLOOD_HOME = 0
    FLOOD_BORDER = 1
    HELLO = 9
    FLOOD_WIDE = 10
    ROUTED = 11

    @property
    def is_flood(self) -> bool:
        return self in (CopyKind.FLOOD_HOME, CopyKind.FLOOD_BORDER, CopyKind.FLOOD_WIDE)

    @property
    def is_direct(self) -> bool:
        return self in (CopyKind.HELLO, CopyKind.ROUTED)


@dataclass(frozen=True)
class Grid:
    """Schedule anchor grid: anchor report counter n, base time t0_s (unix s), early extension s."""
    n: int
    t0_s: int
    early_s: int = 0
    vias: tuple[str, ...] = ()

    def slot_time_s(self, k: int, interval_s: int) -> int:
        # Deterministic simplified slot time (exact jitter is bounded within +/-10% and known identically
        # to tag and app from ks; for schedule-alignment and epistemic modeling, exact slot offset is k * interval_s).
        return self.t0_s + k * interval_s

    def window_s(self, k: int, interval_s: int, check_s: int) -> tuple[int, int]:
        tk = self.slot_time_s(k, interval_s)
        guard_s = 2 + (k * interval_s) // 10_000
        return (tk - guard_s - self.early_s, tk + check_s + guard_s)


@dataclass(frozen=True)
class ProtoConfig:
    """Protocol variant knobs to compare baseline v0.16.3 against candidate improvements."""
    name: str = "current-0.16.3"

    # Candidate A (Epistemic schedule honesty):
    # 1. When AppAnchor has non-empty candidates (unconfirmed live ACK), do NOT display A as a single exact
    #    known schedule (because the tag may have already moved to cand and dropped A!). Show uncertain/windowed
    #    instead of claiming exact single-grid knowledge.
    honest_candidates_ui: bool = False
    # 2. When n == m + 2 with sync == False: if m was NOT confirmed as a flood and could have flooded
    #    (missed copy 0 of m, then missed m+1 which carried SYNC), mark known = False unless m was already A.
    strict_gap2_unknown: bool = False
    # 3. When n > m + 2 with sync == False: even if standing still, another control client or event could
    #    have moved the anchor during the gap -> mark known = False (never assume anchor stayed fixed across >= 2 missed reports).
    strict_gap_gt2_unknown: bool = False

    # Candidate B (Owner-nearby / Quiet silence honesty):
    # 4. When client knows its own BLE sees the tag (or is paired owner anchor near the tag), suppress
    #    false SILENT alerts while tag is deliberately QUIET_OWNER (even if the QUIET_OWNER report was dropped!).
    ble_owner_suppresses_silent: bool = False
    # 5. Carry 2-bit anchor_mod4 (n_a & 3) or anchor_delta (min(3, n - n_a)) in report flags/header (v3 idea)
    #    instead of only 1-bit SYNC (n_a == n - 1). Lets app detect missed floods across gaps of up to 3 reports!
    anchor_delta_2bit: bool = False

    # Candidate C (Multi-client cmd_seq safety):
    # 6. Include 4-bit random command tag correlation or require either no rival client OR matching mode/time/slot
    #    (or 8-bit cmd_seq in v3 report) to prevent 4-bit nibble aliasing across concurrent control-share clients.
    full_cmd_seq_8bit: bool = False

    # Candidate D (Heltec bridge resilience):
    # 7. Protect locked/active entries from eviction by unverified spam anchors; evict expired/sent first.
    heltec_priority_eviction: bool = False

    # Candidate E (Timed ACK / anchor recovery without extra floods):
    # 8. On a live ACK sent for hello n, if an "ack sent" note (kind 24244) is NOT received within 3 s,
    #    do NOT add n to cands (because no bridge actually transmitted the ACK, so tag could NOT have moved to n!).
    #    Wait: only safe when bridge publishes ack notes (all modern bridges do; own-node knows locally).
    require_ack_sent_for_cand: bool = False

    # Candidate F (Explicit KEEP_ANCHOR bit in ACK_INFO bit 6 = 0x40 — ZERO extra RF bytes, 0 extra floods!):
    # Wire polarity is inverted for 0.10.0–0.10.6 compatibility: bit 6 = 0 means legacy re-anchor (reanchor=True),
    # bit 6 = 1 (KEEP_ANCHOR, firmware >= 0.10.7) means keep existing valid anchor (reanchor=False).
    # Routine hellos confirm link & reset hold WITHOUT churning anchor; refreshed every 12 h (< 25 h via cap)!
    explicit_ack_anchor_bit: bool = False

    @classmethod
    def current(cls) -> "ProtoConfig":
        return cls(name="current-0.16.3")

    @classmethod
    def improved_v2_compat(cls) -> "ProtoConfig":
        """Improvements that require ZERO wire-format changes (100% LT2 v2 compatible!)."""
        return cls(
            name="improved-v2-compat",
            honest_candidates_ui=True,
            strict_gap2_unknown=True,
            strict_gap_gt2_unknown=True,
            ble_owner_suppresses_silent=True,
            heltec_priority_eviction=True,
        )

    @classmethod
    def improved_v2_anchor_bit(cls) -> "ProtoConfig":
        """Uses reserved bit 6 (0x40) of 13 B ACK for explicit re-anchoring + v2 epistemic fixes."""
        return cls(
            name="improved-v2-anchor-bit",
            honest_candidates_ui=True,
            strict_gap2_unknown=True,
            strict_gap_gt2_unknown=True,
            ble_owner_suppresses_silent=True,
            heltec_priority_eviction=True,
            explicit_ack_anchor_bit=True,
        )

    @classmethod
    def improved_v3_wire(cls) -> "ProtoConfig":
        """Next-gen improvements including 2-bit anchor delta + 8-bit cmd_seq (would be LT2 v3)."""
        return cls(
            name="improved-v3-wire",
            honest_candidates_ui=True,
            strict_gap2_unknown=True,
            strict_gap_gt2_unknown=True,
            ble_owner_suppresses_silent=True,
            anchor_delta_2bit=True,
            full_cmd_seq_8bit=True,
            heltec_priority_eviction=True,
        )


@dataclass
class ReportPacket:
    n: int
    j: CopyKind
    x: str                     # unique 4B tag hex for (n, j)
    sync: bool                 # n_a == n - 1
    anchor_delta: int          # for v3 experiment: min(3, n - n_a) if anchor else 3
    mode: TagMode
    quiet: bool
    quiet_reason: QuietReason
    has_fix: bool
    moved: bool
    cmd_ack: bool
    cmd_seq_low4: int          # wire v2: 4 bits
    cmd_seq_full: int          # wire v3 experiment: 8 bits
    next_in_s: int
    scope: str | None          # region scope on flood, None on direct/unscoped
    path: tuple[str, ...]      # repeater hashes collected (flood) or send path (copy 11)
    tx_time_s: int
    author_pk: str             # commitment pk_n


@dataclass
class AckPacket:
    n: int                     # report counter being ACKed
    k: int                     # 0 = live window, >=1 = slot k
    routed: bool
    hold: int
    more: bool
    path: tuple[str, ...]      # tag->bridge repeater path (if routed)
    pa_id: str                 # unique Pa identifier for dedupe
    sender_bridge: str
    tx_time_s: int
    reanchor: bool = True      # True = legacy re-anchor (wire KEEP_ANCHOR=0); False = KEEP_ANCHOR=1 (0x40, fw >= 0.10.7)


@dataclass
class CommandSpec:
    cmd_id: str                # ground-truth unique ID (not on wire!)
    client_id: str
    seq: int                   # 1..255 (8-bit)
    kind: Literal["BEEP", "TRACK", "LOST", "NORMAL", "INTERVAL"]
    group: str                 # 16-hex group ID
    queued_at_s: int
    expires_at_s: int
    route_pref: Literal["near", "direct", "flood", "both"] = "flood"


@dataclass
class CommandPacket:
    cmd_id: str
    seq: int
    kind: str
    group: str
    target_n: int              # report n (for untimed) or anchor n_a (for timed)
    slot_k: int                # 0 = report window, >=1 = slot k
    is_retry: bool             # False = 0xFF4C, True = 0xFF6C fallback flood
    is_direct: bool            # True = zero-hop or path DIRECT, False = FLOOD
    path: tuple[str, ...]
    scope: str | None
    payload_id: str            # unique Pc identifier
    sender_bridge: str
    tx_time_s: int


@dataclass
class MailboxEvent:
    ev_id: str
    author_pk: str             # pk_n (must match locked report commitment)
    ys: tuple[str, ...]        # target report tags x (untimed) or slot tag (timed)
    is_ack: bool
    is_anchor: bool            # empty content anchor
    route: Literal["near", "direct", "flood", "both"]
    created_at_s: int
    expires_at_s: int
    target_ps: tuple[str, ...] = ()
    group: str | None = None
    at_s: int | None = None
    vias: tuple[str, ...] = ()
    fb_allowed: bool = True
    # Payload reference
    cmd: CommandSpec | None = None
    slot_k: int = 0
    ack_n: int = -1
    ack_hold: int = 4
    ack_more: bool = False
    ack_routed_offered: bool = False  # True = 26B near+routed, False = 13B


@dataclass
class TagState:
    n: int = 10
    mode: TagMode = TagMode.IDLE
    mode_until_s: int = 0
    link: LinkMode = LinkMode.NEAR
    path: tuple[str, ...] = ()
    hold: int = 4                    # 4 * 3h = 12h
    interval_s: int = 1800           # 30 min wake interval
    report_every: int = 3            # 90 min report period
    check_s: int = 30
    ack_patience: int = 1
    in_zone: bool = False
    owner_near: bool = False
    parked_count: int = 0
    still_after: int = 3
    quiet_reason: QuietReason = QuietReason.NONE
    last_quiet_report_s: int = -10**9
    has_fix: bool = True
    moved: bool = False
    anchor: Grid | None = None
    prev: Grid | None = None
    prev_slots_left: int = 0
    last_ack_s: int = 0
    last_flood_s: int = 0
    pending_moved: bool = False
    ladder_level: int = 0            # 0=area, 1=macro, 2=country, 3=unscoped
    idle_flood_times: list[int] = field(default_factory=list)
    all_flood_times: list[int] = field(default_factory=list)
    last_cmd_seq: int = 0
    cmd_ack_left: int = 0            # 0..3 reports carrying CMD_ACK
    answered_seqs_wakeup: set[int] = field(default_factory=set)
    # Ground-truth counters for verification
    total_floods: int = 0
    total_direct_tx: int = 0
    total_routed_tx: int = 0
    executed_cmds: list[tuple[str, int, int]] = field(default_factory=list)  # (cmd_id, seq, t_s)
    wakeup_idx: int = 0

    @property
    def period_s(self) -> int:
        return self.interval_s * max(1, self.report_every)

    def hold_s(self) -> int | None:
        if self.hold == 0:
            return None
        return max(self.hold * 3 * 3600, self.period_s + 300)

    def idle_budget_left(self, now_s: int) -> int:
        self.idle_flood_times = [t for t in self.idle_flood_times if now_s - t < 86400]
        return max(0, 8 - len(self.idle_flood_times))

    def active_grids(self) -> list[Grid]:
        out: list[Grid] = []
        if self.anchor is not None:
            out.append(self.anchor)
        if self.prev is not None and self.prev_slots_left > 0:
            out.append(self.prev)
        return out


@dataclass(frozen=True)
class BridgeProfile:
    kind: Literal["python", "android", "own_node", "heltec"]
    anchor_cap: int = 200_000
    mb_cap: int = 200_000
    lock_cap: int = 10_000
    fb_cap: int = 1024
    sref_cap: int = 1024
    done_cap: int = 1024
    onair_cap: int = 4096
    has_claim_election: bool = True
    is_own_node: bool = False
    ephemeral_keys: bool = False

    @classmethod
    def python(cls) -> "BridgeProfile":
        return cls(kind="python")

    @classmethod
    def android(cls, ephemeral: bool = False) -> "BridgeProfile":
        return cls(kind="android", ephemeral_keys=ephemeral)

    @classmethod
    def own_node(cls) -> "BridgeProfile":
        return cls(kind="own_node", is_own_node=True, ephemeral_keys=True, has_claim_election=False)

    @classmethod
    def heltec(cls) -> "BridgeProfile":
        # Exact non-PSRAM Heltec V3 caps from firmware/zephcore/zephcore/app/BridgeMesh.h!
        return cls(
            kind="heltec",
            anchor_cap=176,
            mb_cap=16,
            lock_cap=32,
            fb_cap=8,
            sref_cap=8,
            done_cap=8,
            onair_cap=32,
            has_claim_election=False,
        )


@dataclass
class PathRecord:
    x: str
    heard_direct: bool
    path: tuple[str, ...]       # tag->bridge order
    hops: int                   # 0 if direct/0-hop flood, else len(path) or >=3
    scope: str | None
    heard_at_s: int
    locked_pks: set[str] = field(default_factory=set)


@dataclass
class ArmedFallback:
    group: str
    ref_x: str
    due_s: int
    sent_s: int
    cmd_pkt: CommandPacket


@dataclass
class BridgeState:
    bridge_id: str
    pubkey: str
    profile: BridgeProfile
    regions: tuple[str, ...] = ("sk-ba", "sk")
    online: bool = True
    accept_open: bool = True
    tx_fail_count: int = 0          # injected radio TX failures remaining
    # Internal state (bounded by profile caps)
    anchors: dict[str, tuple[set[str], int]] = field(default_factory=dict)  # pk -> (ys, expires_s)
    mailbox: list[MailboxEvent] = field(default_factory=list)
    sent_ev_ids: set[str] = field(default_factory=set)
    locks: dict[str, PathRecord] = field(default_factory=dict)              # x -> PathRecord
    onair_payloads: list[str] = field(default_factory=list)                 # bounded ring
    send_refs: dict[str, list[tuple[str, int]]] = field(default_factory=dict)  # g -> [(ref_x, sent_s)]
    done_groups: list[str] = field(default_factory=list)                    # bounded ring
    fallbacks: list[ArmedFallback] = field(default_factory=list)
    heard_fallback_payloads: set[str] = field(default_factory=set)
    # Metrics
    tx_direct_cmds: int = 0
    tx_routed_cmds: int = 0
    tx_flood_cmds: int = 0
    tx_fallback_floods: int = 0
    tx_acks: int = 0
    evictions: int = 0


@dataclass
class ClientAckRec:
    n: int
    at_s: int
    hold: int
    timed: bool
    routed: bool
    note_received: bool = False


@dataclass
class PendingClientCmd:
    spec: CommandSpec
    queued_at_n: int
    confirmed: bool = False
    confirmed_by_n: int | None = None
    confirmed_at_s: int | None = None


@dataclass
class ClientState:
    client_id: str
    kind: Literal["android", "pwa"] = "android"
    own_node_bridge: str | None = None
    ble_sees_tag: bool = False
    online: bool = True
    # Epistemic anchor state (AppAnchor)
    a: Grid | None = None
    cands: list[Grid] = field(default_factory=list)
    last_n: int = -1
    seen: dict[int, tuple[int, tuple[str, ...]]] = field(default_factory=dict)  # n -> (t_s, vias)
    known: bool = True
    # Last heard report & status
    last_report: ReportPacket | None = None
    last_report_at_s: int | None = None
    last_report_via_direct_node: bool = False
    last_ack: ClientAckRec | None = None
    # Active command
    pending: PendingClientCmd | None = None
    cmd_seq_prev: int = 0
    # Known bridges from receipts
    known_bridge_pks: set[str] = field(default_factory=set)
    # History of status evaluations
    false_confirm_count: int = 0

    def grids(self) -> list[Grid]:
        return ([self.a] if self.a else []) + list(self.cands)

    def shows_exact_schedule(self, cfg: ProtoConfig) -> Grid | None:
        """What grid (if any) the UI claims as the tag's known exact check schedule."""
        if self.last_report is None or self.last_report.mode != TagMode.IDLE:
            return None
        if not self.known or self.a is None:
            return None
        if cfg.honest_candidates_ui and self.cands:
            return None
        return self.a


@dataclass
class RadioTopology:
    """Who can hear whom on MeshCore RF."""
    direct_bridges: set[str] = field(default_factory=set)          # zero-hop from/to tag
    routed_bridges: dict[str, tuple[str, ...]] = field(default_factory=dict)  # bridge -> path (1..2 hops)
    flood_bridges: dict[str, tuple[int, str | None]] = field(default_factory=dict)  # bridge -> (hops, scope)
    bridge_overhears_direct: dict[str, set[str]] = field(default_factory=dict)  # tx_bridge -> {rx_bridges}


@dataclass
class FaultInjector:
    """Deterministic adversarial fault injection schedule."""
    drop_report_copies: set[tuple[int, CopyKind]] = field(default_factory=set)     # (n, j) dropped completely
    drop_report_to_bridge: set[tuple[int, CopyKind, str]] = field(default_factory=set)
    drop_report_to_client: set[tuple[int, CopyKind, str]] = field(default_factory=set)
    drop_ack_for_n: set[int] = field(default_factory=set)                          # ACK lost on air
    drop_timed_ack_for_n: set[int] = field(default_factory=set)
    drop_cmd_direct: set[tuple[str, int]] = field(default_factory=set)             # (cmd_id, slot_k)
    drop_cmd_path: set[tuple[str, int]] = field(default_factory=set)
    drop_cmd_flood: set[tuple[str, int]] = field(default_factory=set)
    drop_ephemeral_claims: bool = False                                            # drop all kind 24244
    delay_relay_report_s: int = 0                                                  # relay propagation delay
    forged_done_claims: list[tuple[int, str, str]] = field(default_factory=list)   # (t_s, g, fake_x)
    spam_anchors_on_heltec: int = 0                                                # flood Heltec anchor table
    spam_mailbox_on_heltec: int = 0                                                # flood Heltec MB_CAP=16


@dataclass
class TraceEvent:
    t_s: int
    actor: str
    action: str
    detail: str


@dataclass
class World:
    cfg: ProtoConfig
    now_s: int = 1_760_000_000
    tag: TagState = field(default_factory=TagState)
    bridges: dict[str, BridgeState] = field(default_factory=dict)
    clients: dict[str, ClientState] = field(default_factory=dict)
    topology: RadioTopology = field(default_factory=RadioTopology)
    faults: FaultInjector = field(default_factory=FaultInjector)
    relay_reports: dict[str, tuple[ReportPacket, int]] = field(default_factory=dict)  # x -> (rep, avail_s)
    relay_mailbox: list[MailboxEvent] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)
    next_ev_seq: int = 1
    # Cumulative mesh traffic metrics
    mesh_floods_total: int = 0
    mesh_direct_total: int = 0
    mesh_routed_total: int = 0

    def log(self, actor: str, action: str, detail: str) -> None:
        self.trace.append(TraceEvent(self.now_s, actor, action, detail))

    def new_ev_id(self, prefix: str = "ev") -> str:
        eid = f"{prefix}{self.next_ev_seq:04d}"
        self.next_ev_seq += 1
        return eid
