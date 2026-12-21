"""State definitions for the LibreTag multi-actor protocol model.

Models the exact separated knowledge (epistemic state) of every actor:
  - Tag (firmware 0.11.0, LT3 wire format)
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
    """Schedule anchor grid: anchor report counter n, base time t0_s (unix s), early extension s, interval & report_every, and signing via_n."""
    n: int
    t0_s: int
    early_s: int = 0
    vias: tuple[str, ...] = ()
    interval_s: int = 1800
    report_every: int = 3
    via_n: int | None = None

    @property
    def signing_n(self) -> int:
        return self.via_n if self.via_n is not None else self.n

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
    """LT3 protocol (firmware 0.11.2, app 0.17.1) plus ablations that switch one rule off.

    The ablations exist to show that each rule is load-bearing: each one names the scenarios that must
    fail without the rule (`expect_fail`). The checker treats any other failure as a real violation."""
    name: str = "lt3"
    # App: a hello or routed copy with MUST_FLOOD (the tag floods and moves its anchor to n unless an ACK
    # arrives) makes n the single candidate, exactly like a re-anchoring live ACK. Passed to
    # quietmesh.AppAnchor.on_report as must_flood=True (quietmesh, PWA and Android apply it).
    must_flood_candidate: bool = True
    # App UI: stop claiming the exact schedule once the report the last one announced (next_in) is overdue by
    # more than half an interval. A flood the app missed entirely moves the tag's anchor; the old grid then
    # lives on for only 3 slots (and 1 slot if a second report follows). AppAnchor.claims_schedule in quietmesh, PWA, Android.
    claim_expiry: bool = True
    # App: an "ack sent" note (kind 24244) naming another event than our own KEEP_ANCHOR ACK for report n
    # makes n a candidate (pwa acks.js shouldReconcileForeignAck).
    ack_note_reconcile: bool = True
    # App: its own BLE sight of the tag suppresses SILENT while the tag may be QUIET_OWNER.
    ble_owner_suppresses_silent: bool = True
    # Heltec bridge 0.10.8: locked owner entries are never evicted by unlocked spam.
    heltec_priority_eviction: bool = True
    # Tag 0.11.1: only an ACK or a command is evidence that a flood scope works; a heard repeat is not
    # (PROTOCOL.md 2.7). False models 0.11.0, where a repeat stopped the ladder.
    ladder_ack_evidence: bool = True
    # Tag ladder rules (formal/model/ladder.py): "0.11.2" after the review (proven levels survive one
    # miss, no time reset of an unproven climb, 24 h probe of one narrower level, quiet only after a climb
    # from level 0 went round, a quiet ladder never sends copy 0 unscoped); "0.11.2-first" (the 24 h
    # reset of 0.11.1 plus quiet on every wrap); "0.11.2-review1" (after the first review); "0.11.1"
    # (24 h reset, copy 10 after every unanswered flood).
    ladder_rules: str = "0.11.2"
    # Bridges 0.11.2: a routed ACK goes back over up to 3 repeaters (evidence only for the tag). 2 before.
    ack_max_hops: int = 3
    expect_fail: tuple[str, ...] = ()

    @classmethod
    def lt3(cls) -> "ProtoConfig":
        return cls()

    @classmethod
    def lt3_apps_as_is(cls) -> "ProtoConfig":
        """The apps as they are today (pwa 0.17.0 candidate): MUST_FLOOD is not passed to AppAnchor and the
        exact schedule is shown with no time limit."""
        return cls(name="lt3-apps-as-is", must_flood_candidate=False, claim_expiry=False,
                   expect_fail=("S19_must_flood_unacked_missed_flood", "S21_missed_scheduled_flood_no_hello"))

    @classmethod
    def lt3_no_must_flood_candidate(cls) -> "ProtoConfig":
        return cls(name="lt3-no-must-flood-candidate (ablation)", must_flood_candidate=False,
                   expect_fail=("S19_must_flood_unacked_missed_flood",))

    @classmethod
    def lt3_no_claim_expiry(cls) -> "ProtoConfig":
        return cls(name="lt3-no-claim-expiry (ablation)", claim_expiry=False,
                   expect_fail=("S21_missed_scheduled_flood_no_hello",))

    @classmethod
    def lt3_no_ack_note(cls) -> "ProtoConfig":
        return cls(name="lt3-no-ack-note (ablation)", ack_note_reconcile=False,
                   expect_fail=("S15_two_clients_keep_vs_reanchor_ack",))

    @classmethod
    def lt3_ladder_0_11_1(cls) -> "ProtoConfig":
        """Firmware 0.11.1: copy 10 after every unanswered flood for ever; ACKs only within 2 hops."""
        return cls(name="lt3-ladder-0.11.1", ladder_rules="0.11.1", ack_max_hops=2,
                   expect_fail=("S33_kosice_3hop_ack_settles", "S34_no_answer_goes_quiet",
                                "S35_idle_heartbeat_four_levels", "S36_indoor_nofix_backoff",
                                "S37_lossy_3hop_ack_keeps_level", "S39_probe_narrower",
                                "S30_reboot_ladder_persistence", "S41_quiet_after_two_rounds"))

    @classmethod
    def lt3_ladder_0_11_2_first(cls) -> "ProtoConfig":
        """The first 0.11.2 ladder (before the review): the 24 h wall-clock reset of 0.11.1, and every wrap
        makes the ladder quiet; routed ACKs over 3 repeaters."""
        return cls(name="lt3-ladder-0.11.2-first", ladder_rules="0.11.2-first",
                   expect_fail=("S27_flat_country_wildcard_denied", "S35_idle_heartbeat_four_levels",
                                "S36_indoor_nofix_backoff", "S37_lossy_3hop_ack_keeps_level",
                                "S38_quiet_flat_country_copy0_scoped", "S39_probe_narrower",
                                "S30_reboot_ladder_persistence", "S40_ch_day_after_unscoped_copy10",
                                "S41_quiet_after_two_rounds"))

    @classmethod
    def lt3_ladder_0_11_2_review1(cls) -> "ProtoConfig":
        """The 0.11.2 ladder after the first review: proven levels, 24 h probes, no time reset, but quiet
        after one unanswered round, every ACK restarting the probe clock, unscoped allowed as copy 0, a
        24 h allowance gap, and an answer to copy 10 proving copy 10's level."""
        return cls(name="lt3-ladder-0.11.2-review1", ladder_rules="0.11.2-review1",
                   expect_fail=("S30_reboot_ladder_persistence", "S39_probe_narrower",
                                "S40_ch_day_after_unscoped_copy10", "S41_quiet_after_two_rounds"))

    @classmethod
    def lt3_ladder_repeat_evidence(cls) -> "ProtoConfig":
        """Firmware 0.11.0: a repeat heard by the tag stopped the scope ladder."""
        return cls(name="lt3-ladder-repeat-evidence (0.11.0)", ladder_ack_evidence=False, ladder_rules="0.11.1",
                   ack_max_hops=2,
                   expect_fail=("S33_kosice_3hop_ack_settles", "S34_no_answer_goes_quiet", "S22_kosice_bridge_only_on_country", "S23_no_bridge_cycles", "S24_routed_ack_keeps_level",
                                "S26_wildcard_denied", "S29_r29_hold_flood_repeat_vs_silent",
                                "S35_idle_heartbeat_four_levels", "S36_indoor_nofix_backoff",
                                "S37_lossy_3hop_ack_keeps_level", "S39_probe_narrower",
                                "S41_quiet_after_two_rounds"))

    @classmethod
    def lt3_fifo_heltec(cls) -> "ProtoConfig":
        return cls(name="lt3-fifo-heltec (ablation)", heltec_priority_eviction=False,
                   expect_fail=("S12_heltec_memory_pressure_eviction",))


@dataclass
class ReportPacket:
    """The LT3 report fields the model needs (PROTOCOL.md 2, report plaintext)."""
    n: int
    j: CopyKind
    x: str                     # unique 4B tag hex for (n, j)
    anchor_delta: int          # bytes 33-34: n - n_a before n goes out (0 none, 65535 stale)
    sched_mismatch: bool       # byte 2 bit 7: the anchor grid runs another interval/report_every than sched_cfg
    must_flood: bool           # flags bit 7: the tag floods if this hello/routed copy is not ACKed
    boot: bool                 # byte 2 bit 2
    link: LinkMode             # byte 2 bits 4-5
    prev_active: bool          # byte 2 bit 6
    sched_interval_s: int      # bytes 35-36: interval_min (x 60)
    sched_report_every: int    # bytes 35-36: report_every
    mode: TagMode
    quiet: bool
    quiet_reason: QuietReason
    has_fix: bool
    moved: bool                # ground truth only (not on the wire)
    cmd_ack: bool
    cmd_seq: int               # byte 37: full 8-bit seq of the last executed command
    cmd_fp: int                # byte 38: SHA-256("LT3-cfp" || pt)[0] of that command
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
    keep_anchor: bool = False  # info bit 6 (0x40): keep a valid matching IDLE anchor, do not move it to n
    ev_id: str = ""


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
    new_interval_s: int | None = None
    new_report_every: int | None = None
    beep_s: int = 5

    @property
    def pt(self) -> bytes:
        """The 17 B command plaintext (reference encoder lt2.Command)."""
        from libretag.lt2 import Command, Mode
        if self.kind == "BEEP":
            c = Command.buzz(self.seq, self.beep_s)
        elif self.kind == "INTERVAL":
            c = Command.set_idle(self.seq, (self.new_interval_s or 0) // 60, report_every=self.new_report_every or 0)
        else:
            c = Command.set_mode(self.seq, {"TRACK": Mode.TRACK, "LOST": Mode.LOST, "NORMAL": Mode.IDLE}[self.kind])
        return c.encode()

    @property
    def fp(self) -> int:
        from libretag.lt2 import command_fp
        return command_fp(self.pt)


@dataclass
class CommandPacket:
    cmd_id: str
    seq: int
    fp: int
    pt: bytes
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
    last_cmd_fp: int = 0
    cmd_ack_left: int = 0            # 0..3 reports carrying CMD_ACK
    old_firmware: bool = False       # up to 0.11.x: one pair, no command order (PROTOCOL.md 3)
    boot_pending: bool = False       # the next transmitted report carries BOOT
    acked_near_this_window: bool = False
    acked_routed_this_window: bool = False
    # Ground-truth counters for verification
    total_floods: int = 0
    total_direct_tx: int = 0
    total_routed_tx: int = 0
    executed_cmds: list[tuple[str, int, int, bytes]] = field(default_factory=list)  # (cmd_id, seq, t_s, pt)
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

    def sched_mismatch(self) -> bool:
        """main_tracker.cpp sched_mismatch(): the anchor grid runs another interval/report_every than cfg."""
        a = self.anchor
        return a is not None and (a.interval_s != self.interval_s or a.report_every != self.report_every)

    def anchor_delta_for(self, n: int) -> int:
        """lt_sched_anchor_delta_for: 0 no anchor, n - n_a, 65535 stale."""
        if self.anchor is None or self.anchor.n >= n:
            return 0
        return min(n - self.anchor.n, 65535)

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
        # Exact non-PSRAM Heltec V3 caps from firmware/zephcore/zephcore/app/BridgeMesh.h (0.10.8)!
        return cls(
            kind="heltec",
            anchor_cap=128,
            mb_cap=24,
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
    used_at_s: int = 0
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
    keep_anchor: bool = False
    ev_id: str = ""


@dataclass
class PendingClientCmd:
    spec: CommandSpec
    queued_at_n: int
    confirmed: bool = False
    confirmed_by_n: int | None = None
    confirmed_at_s: int | None = None
    superseded_by_n: int | None = None   # 0.12.0: the tag showed the same or a newer cmd_seq with another pair


@dataclass
class ClientState:
    client_id: str
    kind: Literal["android", "pwa"] = "android"
    own_node_bridge: str | None = None
    ble_sees_tag: bool = False
    online: bool = True
    # Client's own knowledge: hold it writes into ACKs; interval/report_every as last read from sched_cfg
    hold: int = 4
    interval_s: int = 1800
    report_every: int = 3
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

    @property
    def period_s(self) -> int:
        return self.interval_s * max(1, self.report_every)

    def hold_s(self, hold_units: int | None = None) -> int | None:
        h = self.hold if hold_units is None else hold_units
        if h == 0:
            return None
        return max(h * 3 * 3600, self.period_s + 300)

    def shows_exact_schedule(self, now_s: int | None = None, claim_expiry: bool = True) -> Grid | None:
        """What grid (if any) the UI claims as the tag's known exact check schedule: A while known and no
        candidate is pending (PROTOCOL.md 2.6), only for an IDLE tag; with claim_expiry only until the
        announced next report is overdue by half an interval."""
        if self.last_report is None or self.last_report.mode != TagMode.IDLE:
            return None
        if not self.known or self.a is None or self.cands:
            return None
        if claim_expiry and now_s is not None and self.last_report_at_s is not None:
            next_in = self.last_report.next_in_s if self.last_report.next_in_s > 0 else self.period_s
            if now_s > self.last_report_at_s + next_in + self.a.interval_s // 2:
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
    spam_mailbox_on_heltec: int = 0                                                # flood Heltec MB_CAP=24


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
