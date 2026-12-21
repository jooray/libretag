"""Command order (PROTOCOL.md 3): docs/vectors/command-order-v1.json, and the app flow against old and new tags."""
import json
from pathlib import Path

import pytest

from libretag import lt2
from libretag.lt2 import Command, Mode, cmd_order, cmd_order_old_firmware, command_decision, next_seq, superseded_action, may_run_older
from libretag.sim import TrackerState

from test_proto import setup

V = json.loads((Path(__file__).resolve().parents[2] / "docs/vectors/command-order-v1.json").read_text())


@pytest.mark.parametrize("c", V["order"], ids=lambda c: c["name"])
def test_order_vectors(c):
    assert cmd_order(c["last_seq"], c["last_fp"], c["seq"], c["fp"]) == c["result"]
    assert cmd_order_old_firmware(c["last_seq"], c["last_fp"], c["seq"], c["fp"]) == c["old_firmware"]


@pytest.mark.parametrize("s", V["sequences"], ids=lambda s: s["name"])
def test_order_sequences(s):
    last = fp = 0
    for st in s["steps"]:
        if st.get("console"):
            continue
        o = cmd_order(last, fp, st["seq"], st["fp"])
        assert o == st["result"]
        if o == lt2.CMD_NEW:
            last, fp = st["seq"], st["fp"]
    assert (last, fp) == (s["last_seq"], s["last_fp"])


@pytest.mark.parametrize("c", V["next_seq"], ids=lambda c: c["name"])
def test_next_seq_vectors(c):
    assert next_seq(c["tag_seq"], c["own_seq"]) == c["seq"]


@pytest.mark.parametrize("c", V["old_order"], ids=lambda c: c["name"])
def test_old_order_vectors(c):
    assert may_run_older(c["firmware"], c["cmd_seq"], c["cmd_fp"]) == c["result"]


@pytest.mark.parametrize("c", V["superseded"], ids=lambda c: c["name"])
def test_superseded_vectors(c):
    assert superseded_action(c["queued_at_n"], c["seen"], c["n"], c["requeued"]) == c["result"]


@pytest.mark.parametrize("c", V["app"], ids=lambda c: c["name"])
def test_app_decision_vectors(c):
    p, r = c["pending"], c["report"]
    fp = r["cmd_fp"] | r["cmd_fp_ext"][0] << 8 | r["cmd_fp_ext"][1] << 16
    assert command_decision(p["seq"], p["fp"], p["queued_at_n"], r["n"], r["cmd_seq"], fp, r["newest"]) == c["result"]


@pytest.mark.parametrize("f", V["fingerprints"], ids=lambda f: f["pt"][:8])
def test_fingerprint_vectors(f):
    pt = bytes.fromhex(f["pt"])
    assert lt2.command_fp24(pt) == f["fp"] and lt2.command_fp(pt) == f["byte38"]
    rep = lt2.Report(cmd_seq=pt[1], cmd_fp=f["byte38"], cmd_fp_ext=f["bytes44_45"][0] | f["bytes44_45"][1] << 8)
    dec = lt2.Report.decode(rep.encode())
    assert lt2.report_fp24(dec) == f["fp"]


def test_next_seq_always_runs_on_an_old_tag():
    """An old tag runs any pair other than its last: the new app's number is never the tag's own."""
    for tag in range(256):
        for own in range(256):
            assert next_seq(tag, own) != tag
            assert 1 <= next_seq(tag, own) <= 255


def _flow(old_firmware: bool):
    """Queue, the tag's report, the command in its window, the next report confirms (CMD_ACK or not)."""
    st, radio, clock, base, tr, report, deliver = setup()
    tr.old_firmware = old_firmware
    tr.last_cmd_seq, tr.last_cmd_fp = 200, 7  # an old app's random number on the tag
    base.handle_raw(report())
    seq = st.queue_command("car", lambda s: Command.set_mode(s, Mode.TRACK, 300, 60))
    assert seq == next_seq(200, 0)
    base.handle_raw(report())
    cmd = deliver(radio.out[-1])
    assert cmd is not None and tr.mode == Mode.TRACK and tr.last_cmd_seq == seq
    clock.t += 30
    rep = report()
    tr.pending_ack = False
    base.handle_raw(rep)  # a report without the flag (another controller ACKed the one with it)
    assert st.pending_command("car") is None
    return st, tr


def test_new_app_against_old_firmware_tag_confirms():
    _flow(old_firmware=True)


def test_new_app_against_new_firmware_tag_confirms():
    _flow(old_firmware=False)


def test_late_old_entry_does_not_run_after_its_replacement():
    """A, then B; a late copy of A: the new tag refuses it, an old tag would run it again."""
    for old, ran_again in ((False, False), (True, True)):
        tr = TrackerState(k0=bytes(32), old_firmware=old)
        a, b = Command.buzz(5, 1), Command.set_mode(6, Mode.IDLE)
        for c, want in ((a, lt2.CMD_NEW), (b, lt2.CMD_NEW)):
            rule = cmd_order_old_firmware if old else cmd_order
            assert rule(tr.last_cmd_seq or 0, tr.last_cmd_fp, c.seq, c.fp24()) == want
            tr.apply(c, 0)
        rule = cmd_order_old_firmware if old else cmd_order
        assert (rule(tr.last_cmd_seq, tr.last_cmd_fp, a.seq, a.fp24()) == lt2.CMD_NEW) == ran_again


def test_console_leaves_the_pair():
    tr = TrackerState(k0=bytes(32))
    tr.apply(Command.buzz(10, 1), 0)
    tr.console(Command.set_mode(0, Mode.TRACK, 300, 60), 0)
    assert tr.mode == Mode.TRACK and (tr.last_cmd_seq, tr.last_cmd_fp) == (10, Command.buzz(10, 1).fp24())
    assert cmd_order(tr.last_cmd_seq, tr.last_cmd_fp, 10, Command.buzz(10, 1).fp24()) == lt2.CMD_REPEAT


def test_report_byte_43_bit_6_says_the_command_was_refused():
    # tag 0.12.0: a command with an opcode the tag does not know is taken (the pair is recorded and acknowledged)
    # but not run; the report says so in byte 43 bit 6 next to hold_cfg and ack_patience
    from libretag.lt2 import Report
    r = Report(has_fix=False, cmd_ack=True, cmd_seq=9, cmd_fp=0x5A, hold_cfg=4, ack_patience=2, cmd_refused=True)
    pt = r.encode()
    assert pt[43] == 0x40 | 0x20 | 4
    d = Report.decode(pt)
    assert d.cmd_refused and d.hold_cfg == 4 and d.ack_patience == 2 and d.cmd_seq == 9
    assert not Report.decode(Report(has_fix=False, hold_cfg=4, ack_patience=2).encode()).cmd_refused
