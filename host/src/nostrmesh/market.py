"""Bridge identity, announcements, receipts and targeted mailbox entries (PROTOCOL.md 4.1).

Pure functions shared by the bridge (lt2svc.py) and the vectors (host/tests/vectors/mailbox-v2.json, copied
to android-bridge and the app):

- format 3 entries (["v", "3"], LT3), the only format: binding route, ["p", bridge] targeting, ["r", network];
- the claim proof SHA-256(P || pubkey) that only a bridge which heard report P can make in time;
- the receipt hop class and the announcement (kind 38244) tags.
"""
from __future__ import annotations

import hashlib
import json
import re

RECEIPT_KIND = 4245
ANNOUNCE_KIND = 38244
FORMAT3 = "3"
ROUTES = ("near", "direct", "flood", "both")  # "both": flood, and the fallback after a zero-hop send
MAX_P = 4            # bridges named per entry that count
MAX_P_TAGS = 8       # more p tags than this: the entry is invalid
NETWORK = re.compile(r"^[a-z0-9-]{1,32}$")
RECEIPT_TTL_S = 48 * 3600
ANNOUNCE_TTL_S = 7 * 86400
DIRECT_MAX_HOPS = 2
RADIO_STATES = ("up", "down")


def is_network(s) -> bool:
    return isinstance(s, str) and bool(NETWORK.match(s))


def _lower_hex(s, n) -> bool:
    return isinstance(s, str) and len(s) == 2 * n and all(c in "0123456789abcdef" for c in s)


class Targeting:
    """What a 4244 event's tags say about who may send it and how."""

    def __init__(self, route: str, p: list[str], r: str | None):
        self.route, self.p, self.r = route, p, r

    @property
    def open(self) -> bool:
        return not self.p

    def p_index(self, pubkey: str | None) -> int | None:
        return self.p.index(pubkey) if pubkey in self.p else None

    def to_dict(self) -> dict:
        return {"format": int(FORMAT3), "route": self.route, "p": self.p, "r": self.r}


def targeting(tags) -> Targeting | None:
    """None: malformed (no ["v", "3"], bad p or r, too many p tags, unknown route)."""
    tags = [t for t in tags if isinstance(t, list) and len(t) >= 2 and isinstance(t[1], str)]
    if not any(t[0] == "v" and t[1] == FORMAT3 for t in tags):
        return None
    route = next((t[1] for t in tags if t[0] == "route"), None)
    if route is None:
        route = "flood"
    if route not in ROUTES:
        return None
    ps = [t[1] for t in tags if t[0] == "p"]
    if len(ps) > MAX_P_TAGS or not all(_lower_hex(p, 32) for p in ps):
        return None
    rs = [t[1] for t in tags if t[0] == "r"]
    if len(rs) > 1 or not all(is_network(r) for r in rs):
        return None
    return Targeting(route, list(dict.fromkeys(ps))[:MAX_P], rs[0] if rs else None)


# A "command sent" note of a key that is only announced: how long the tag's answer or the owner's deletion may take
# (the answer leaves the tag within 2 s, PROTOCOL.md 3.5; the same time as answer_wait_s in 4.3).
HINT_WAIT_S = 8.0


def claim_proof(p: bytes, pubkey_hex: str) -> str:
    """Hearing proof on an untimed claim: only a bridge that heard report P can make it before P is on the relays."""
    return hashlib.sha256(p + bytes.fromhex(pubkey_hex)).hexdigest()


def cmd_claim_counts(peer: bool, announced: bool, named: bool, timed: bool, proof: str | None, p: bytes | None,
                     pubkey_hex: str) -> bool:
    """PROTOCOL.md 4.1: a rival command claim counts from a configured peer, or, for an untimed entry, from an
    announced bridge (or one the entry names in p) whose proof matches the report P this bridge heard. A timed
    entry has no secret to prove hearing with: only peers. The same rule in lt_bridge_cmd_claim_counts."""
    if peer:
        return True
    if timed or p is None or proof is None or not (announced or named):
        return False
    return proof == claim_proof(p, pubkey_hex)


def cmd_round_step(stage: str, place: int, noted: bool, pending: bool, age_s: float,
                   late_max_s: float = 40.0, answer_wait_s: float = 0.0, takeover_s: float = 4.0,
                   hint_age_s: float | None = None, late_entry: bool = False,
                   hint_wait_s: float = HINT_WAIT_S) -> str:
    """The command claim round (PROTOCOL.md 4.1), one decision per stage; lt_bridge_cmd_round_step in C.
    stage "round" (after claim_wait_s): noted, send (won), wait (won, but a hint came), takeover (the runner-up
    waits cmd_takeover_s) or lost.
    stage "takeover": noted (a "command sent" note of a trusted key, a peer or a key the entry names in p, came
    at any time), gone (the entry was deleted, or the tag answered), wait, lost, late (the report is older than
    late_max_s) or send. hint_age_s: the age of the first note of a key that is only announced, since the report
    was heard (None: no such note). It proves nothing, so it delays the send by hint_wait_s instead of ending it.
    The runner-up waits takeover_s longer: after one note both wait, and it must see the winner's send.
    late_entry: the entry came after its report. The tag may then have an ACK without MORE and stop listening
    before hint_wait_s is over, so a late entry has no delayed send: the winner sends at once, the runner-up not
    at all. age_s counts from the hearing of the
    report. answer_wait_s > 0: this bridge knows a send of the entry's group for another report, so the winner
    may be in its answer wait (PROTOCOL.md 4.3) and sends only answer_wait_s after the hearing; the runner-up
    gives its note takeover_s after that ("wait" until age_s reaches answer_wait_s + takeover_s, then ask again
    with answer_wait_s 0)."""
    if noted:
        return "noted"
    if stage == "round":
        if place == 0:
            return "wait" if hint_age_s is not None and not late_entry else "send"
        return "takeover" if place == 1 else "lost"
    if not pending:
        return "gone"
    if hint_age_s is not None and late_entry:
        return "lost"
    if answer_wait_s > 0 and age_s < answer_wait_s + takeover_s:
        return "wait"
    if hint_age_s is not None and hint_age_s < hint_wait_s + (takeover_s if place else 0.0):
        return "wait"
    return "send" if age_s <= late_max_s else "late"


def hops_class(hops: int | None) -> str:
    if hops is None:
        return "?"
    if hops == 0:
        return "0"
    return "1-3" if hops <= 3 else "4+"


def receipt_tags(x: str, direct: bool, heard_at: int) -> list[list[str]]:
    """A receipt is only for a report heard directly (PROTOCOL.md 4.1, 0.10.0): on a DIRECT route, where the
    hop count is unknown (["route", "direct"]), or as a flood with 0 hops (["hops", "0"])."""
    how = ["route", "direct"] if direct else ["hops", "0"]
    return [["y", x], how, ["expiration", str(heard_at + RECEIPT_TTL_S)]]


def announce_tags(network: str, now: int, *, regions=(), preset=None, relays=(),
                  accept_open: bool = True, receipts: bool = True, anchor_lead_s: float = 60,
                  late_max_s: float = 40, radio: tuple[str, int] | None = None) -> list:
    """Kind 38244 tags: one ["region", …] per scope served, narrow first; ["radio", up|down, since] the
    state of the radio itself (SPEC 3.2 "Radio health")."""
    tags = [["d", network], ["k", "4244"], ["v", FORMAT3]]
    tags += [["region", r] for r in regions if r]
    if radio is not None:
        tags.append(["radio", radio[0], str(int(radio[1]))])
    if preset:
        tags.append(["preset", *[str(int(v)) for v in preset]])
    tags += [["relay", u] for u in relays]
    tags += [["signed", str(int(anchor_lead_s)), str(int(late_max_s))],
             ["open", "1" if accept_open else "0"], ["receipts", "1" if receipts else "0"],
             ["expiration", str(now + ANNOUNCE_TTL_S)]]
    return tags


def parse_announcement(ev, now: float) -> dict | None:
    """A valid, unexpired announcement's fields (signature checked by the caller), or None."""
    if getattr(ev, "kind", None) != ANNOUNCE_KIND or not isinstance(ev.tags, list):
        return None
    tags = [t for t in ev.tags if isinstance(t, list) and len(t) >= 2 and all(isinstance(v, str) for v in t)]
    get = {}
    for t in tags:
        get.setdefault(t[0], t)
    if get.get("k", [None, None])[1] != "4244" or get.get("v", [None, None])[1] != FORMAT3 or "d" not in get:
        return None
    exp = get.get("expiration", [None, ""])[1]
    if not (exp.isascii() and exp.isdigit() and len(exp) <= 12) or int(exp) <= now:
        return None
    d = get["d"][1]
    if d and not is_network(d):
        return None
    sg = get.get("signed", [])
    signed = [int(v) for v in sg[1:3] if v.isascii() and v.isdigit() and len(v) <= 6] if sg else []
    rd = get.get("radio", [])
    radio = (rd[1], int(rd[2])) if len(rd) >= 3 and rd[1] in RADIO_STATES and rd[2].isascii() and rd[2].isdigit() and len(rd[2]) <= 12 else None
    return {"pubkey": ev.pubkey, "network": d, "region": get.get("region", [None, None])[1],
            "regions": [t[1] for t in tags if t[0] == "region"], "radio": radio,
            "signed": signed if len(signed) == 2 else None, "open": get.get("open", ["", "1"])[1] == "1",
            "receipts": get.get("receipts", ["", "0"])[1] == "1", "expires": int(exp)}


def newest_of_key(entries: list) -> list:
    """The entries (of one key, in the order seen) with the highest created_at (PROTOCOL.md 4.2, F6)."""
    if not entries:
        return []
    top = max(e.created_at for e in entries)
    return [e for e in entries if e.created_at == top]


def pick(entries: list[dict], heard_at: int) -> list[str]:
    """mailbox-v2.json "pick": the untimed command entry each locked key sends for a report heard at heard_at."""
    from types import SimpleNamespace

    known = sorted((SimpleNamespace(**e) for e in entries if e["known_at"] < heard_at), key=lambda e: (e.known_at, e.id))
    chosen = [newest_of_key([e for e in known if e.pubkey == pk])[0] for pk in dict.fromkeys(e.pubkey for e in known)]
    return [e.id for e in sorted(chosen, key=lambda e: (e.known_at, e.id))]


def vectors() -> dict:
    """host/tests/vectors/mailbox-v2.json: targeting, claim proofs, hop classes, and the signed mailbox
    (PROTOCOL.md 4.2): which keys a heard report locks, and events a bridge stores or turns down."""
    import base64

    from libretag import lt2
    from libretag.lt2 import Keys, Report

    from . import secp
    from .nostr import sign_event

    def key(i):
        return secp.seckey_from_bytes(hashlib.sha256(f"mailbox v2 vector {i}".encode()).digest())

    t0 = 1_763_200_000
    bridge = secp.pubkey(key(100)).hex()
    other = secp.pubkey(key(101)).hex()
    out = {
        "note": "LibreTag LT3 mailbox (PROTOCOL.md 4.1, 4.2). Only format 3 (['v','3']) is valid. proof = "
                "sha256(P || pubkey). hops class 0, 1-3, 4+, ? (unknown). lock: c = sha256('LT3-mbc' || pk || "
                "P[0:4] || P[8:61])[0:4] must equal P[4:8]; the tag keys are lt2.json's (k0 = 00..1f).",
        "bridge_pubkey": bridge,
        "proof": [],
        "hops_class": [{"hops": h, "class": hops_class(h)} for h in (None, 0, 1, 3, 4, 12)],
        "targeting": [],
        "lock": [],
        "events": [],
    }
    for note, tags in [
        ("two bridges, network sk", [["v", "3"], ["route", "flood"], ["p", bridge], ["p", other], ["r", "sk"]]),
        ("without route = flood", [["v", "3"], ["p", bridge]]),
        ("open, near", [["v", "3"], ["route", "near"]]),
        ("no v tag (format 1): invalid", [["route", "near"], ["p", bridge], ["r", "sk"]]),
        ("old v2 tag: invalid", [["v", "2"], ["route", "near"], ["p", bridge], ["r", "sk"]]),
        ("unknown route: invalid", [["v", "3"], ["route", "far"]]),
        ("bad network: invalid", [["v", "3"], ["r", "SK"]]),
        ("two r tags: invalid", [["v", "3"], ["r", "sk"], ["r", "cz"]]),
        ("bad p: invalid", [["v", "3"], ["p", "abc"]]),
    ]:
        t = targeting(tags)
        out["targeting"].append({"note": note, "tags": tags, "valid": t is not None,
                                 **({"parsed": t.to_dict()} if t else {})})
    p = bytes(range(61))
    for pk in (bridge, other):
        out["proof"].append({"p": p.hex(), "pubkey": pk, "proof": claim_proof(p, pk)})

    tag_keys = Keys(bytes(range(32)))
    rep = Report(has_fix=True, fix_time=t0, lat=48.7, lon=21.25, battery_pct=80)
    for n, j in ((70, 0), (70, 1), (200, 0)):
        pn = lt2.seal_report_keys(tag_keys, n, j, rep)
        ce = tag_keys.cmd(lt2.epoch(n))
        cands = [("pk_n", lt2.mailbox_pk(ce, n).hex()), ("pk of n + 1", lt2.mailbox_pk(ce, n + 1).hex()),
                 ("stranger", secp.pubkey(key(7)).hex()),
                 ("view key as a secret", secp.pubkey(lt2.mailbox_sk(tag_keys.view(lt2.epoch(n)), n)).hex())]
        out["lock"].append({"n": n, "j": j, "p": pn.hex(), "x": pn[:4].hex(),
                            "keys": [{"note": nt, "pubkey": k, "fits": lt2.commit_matches(bytes.fromhex(k), pn)}
                                     for nt, k in cands]})

    pc = base64.b64encode(bytes(range(29))).decode()
    n = 70
    ve, ce = tag_keys.view(lt2.epoch(n)), tag_keys.cmd(lt2.epoch(n))
    ys = [["y", lt2.report_tag(ve, n, 0).hex()], ["y", lt2.report_tag(ve, n, 1).hex()]]
    exp = ["expiration", str(t0 + 6 * 3600)]
    sk_n = lt2.mailbox_sk(ce, n)

    def add(note, sk, tags, content, valid):
        ev = sign_event(sk, t0, 4244, tags, content)
        out["events"].append({"note": note, "event": ev.to_dict(), "n": n, "valid": valid,
                              "signed_by_pk_n": ev.pubkey == lt2.mailbox_pk(ce, n).hex(),
                              "for_bridge": bool(valid and (targeting(ev.tags).open or bridge in targeting(ev.tags).p))})

    def e(id_, pk, created, known):
        return {"id": id_, "pubkey": pk, "created_at": created, "known_at": known}

    picks = [
        ("replacement next to the old entry (a lost deletion): the newer goes", [e("a", "k1", 100, 10), e("b", "k1", 200, 20)]),
        ("newer seen first: still the newer", [e("b", "k1", 200, 10), e("a", "k1", 100, 20)]),
        ("equal created_at: the one seen first", [e("a", "k1", 100, 10), e("b", "k1", 100, 20)]),
        ("two locked keys: one entry each", [e("a", "k1", 100, 10), e("b", "k1", 200, 30), e("c", "k2", 50, 20)]),
        ("the newer arrived after the report: it is a late entry (sent on its own), the report takes the older",
         [e("a", "k1", 100, 10), e("b", "k1", 200, 60)]),
    ]
    out["pick"] = {
        "note": "PROTOCOL.md 4.2, which untimed command entry answers a report (F6): of the entries known before the "
                "report was heard (known_at < heard_at) and signed by a locked key, per key the highest created_at; "
                "among equal created_at the one seen first (known_at, then id). chosen: one id per key, in order of "
                "known_at.",
        "cases": [{"note": nt, "heard_at": 50, "entries": es, "chosen": pick(es, 50)} for nt, es in picks],
    }

    # the command claim round (PROTOCOL.md 4.1): who counts, and the decisions after the round and the takeover
    p_rep = bytes(range(61))
    good = claim_proof(p_rep, other)
    counts = []
    for note, peer, ann, named, timed, proof, has_p in [
        ("announced, proof of the heard P", False, True, False, False, good, True),
        ("named in p, proof of the heard P", False, False, True, False, good, True),
        ("announced, proof of another P", False, True, False, False, claim_proof(bytes(61), other), True),
        ("announced, proof made for another key", False, True, False, False, claim_proof(p_rep, bridge), True),
        ("announced, no proof", False, True, False, False, None, True),
        ("a stranger with the right proof", False, False, False, False, good, True),
        ("announced, this bridge never heard P", False, True, False, False, good, None),
        ("announced, timed entry", False, True, False, True, good, True),
        ("a peer: always", True, False, False, True, None, None),
    ]:
        p_arg = p_rep if has_p else None
        counts.append({"note": note, "peer": peer, "announced": ann, "named": named, "timed": timed,
                       "proof": proof, "p": p_arg.hex() if p_arg is not None else None, "pubkey": other,
                       "counts": cmd_claim_counts(peer, ann, named, timed, proof, p_arg, other)})
    steps = []
    for stage, place, noted, pending, age, aw, note, *hint in [
        ("round", 0, False, True, 2, 0, None), ("round", 0, True, True, 2, 0, None),
        ("round", 1, False, True, 2, 0, None), ("round", 2, False, True, 2, 0, None),
        ("round", 3, False, True, 2, 0, None),
        ("takeover", 1, False, True, 6, 0, None), ("takeover", 1, True, True, 6, 0, None),
        ("takeover", 1, False, False, 6, 0, None), ("takeover", 1, False, True, 40, 0, None),
        ("takeover", 1, False, True, 40.5, 0, None), ("takeover", 1, True, False, 50, 0, None),
        ("takeover", 1, False, True, 5.5, 8, "the winner may be in its answer wait: no takeover at 5.5 s"),
        ("takeover", 1, False, True, 11.999, 8, "still inside answer wait + takeover"),
        ("takeover", 1, False, True, 12, 8, "answer wait and takeover over, no note"),
        ("takeover", 1, True, True, 9, 8, "the winner's note after its answer wait"),
        ("takeover", 1, False, False, 6, 8, "deleted during the answer wait (the tag answered)"),
        ("round", 1, True, True, 2, 0, "a trusted note during the own round, runner-up"),
        ("round", 0, False, True, 2, 0, "won, but an announced key says it sent: wait for the answer", 1, False),
        ("round", 1, False, True, 2, 0, "the runner-up looks at the hint after its takeover wait", 1, False),
        ("round", 2, False, True, 2, 0, "third place never sends", 1, False),
        ("round", 0, False, True, 2, 0, "a late entry: the winner sends at once", 1, True),
        ("takeover", 0, False, True, 9.5, 0, "the winner, 7.999 s after the hint", 7.999, False),
        ("takeover", 0, False, True, 9.5, 0, "the winner, 8 s after the hint, no answer", 8, False),
        ("takeover", 1, False, True, 6, 0, "the runner-up, 4 s after the hint", 4, False),
        ("takeover", 1, False, True, 13.5, 0, "the runner-up, 11.999 s after the hint", 11.999, False),
        ("takeover", 1, False, True, 13.5, 0, "the runner-up, 12 s after the hint, no answer", 12, False),
        ("takeover", 1, False, False, 10, 0, "answered or deleted after the hint", 8, False),
        ("takeover", 1, True, True, 10, 0, "a trusted note after the hint", 8, False),
        ("takeover", 1, False, True, 6, 0, "a late entry: no delayed send", 4, True),
        ("takeover", 1, False, True, 40.5, 0, "the hint came too late in the window", 12, False),
        ("takeover", 1, False, True, 11.9, 8, "hint nearly over, still inside answer wait + takeover", 11.5, False),
        ("takeover", 1, False, True, 12, 8, "answer wait over, the hint is newer", 4, False),
    ]:
        hint_age, late_entry = hint or (None, False)
        c = {"stage": stage, "place": place, "noted": noted, "pending": pending, "age_ms": int(round(age * 1000)),
             "answer_wait_ms": aw * 1000,
             "hint_age_ms": None if hint_age is None else int(round(hint_age * 1000)), "late_entry": late_entry,
             "step": cmd_round_step(stage, place, noted, pending, age, 40.0, aw, 4.0, hint_age, late_entry)}
        steps.append({"note": note, **c} if note else c)
    out["cmd_round"] = {
        "note": "PROTOCOL.md 4.1 command claim round: claim_wait 1.5 s, cmd_takeover 4 s, late_max 40 s. counts: "
                "whether a rival command claim counts (p null: this bridge has no P for y). steps: the decision "
                "after the round (place among the counted claims) and after the runner-up's takeover wait. "
                "noted: a \"command sent\" note of a trusted key (a peer, or a key the entry names in p) names the "
                "entry, whenever it came (also before the round, or before the entry reached this bridge). "
                "hint_age_ms: the age of the first such note of a key that is only announced, since this bridge heard "
                "the report (null: none); it delays the winner's send by hint_wait_ms, the runner-up's by "
                "takeover_ms more. late_entry: the entry came after its report. pending: not deleted, and no answer of "
                "the tag seen. answer_wait_ms: 8000 when this bridge knows a send of "
                "the entry's group for another report, so the winner may be in its answer wait (PROTOCOL.md 4.3); "
                "the runner-up then waits until the report is answer_wait_ms + takeover_ms old and asks again "
                "with answer_wait_ms 0. age_ms counts from the hearing of the report.",
        "claim_wait_ms": 1500, "takeover_ms": 4000, "late_max_ms": 40000, "answer_wait_ms": 8000,
        "hint_wait_ms": int(HINT_WAIT_S * 1000),
        "counts": counts, "steps": steps,
    }

    add("anchor for report 70 at the bridge", sk_n, [["v", "3"], *ys, ["p", bridge], exp], "", True)
    add("untimed command, flood, at the bridge", sk_n,
        [["v", "3"], *ys, ["route", "flood"], ["p", bridge], ["g", "0123456789abcdef"], exp], pc, True)
    add("open untimed command", sk_n, [["v", "3"], *ys, ["route", "flood"], ["g", "0123456789abcdef"], exp], pc, True)
    add("the same tags under a stranger's key: stored, never locks", key(7),
        [["v", "3"], *ys, ["route", "flood"], ["p", bridge], exp], pc, True)
    add("at another bridge", sk_n, [["v", "3"], *ys, ["route", "flood"], ["p", other], exp], pc, True)
    add("format 1 (no v): refused", sk_n, [*ys, ["route", "flood"], exp], pc, False)
    add("old format 2: refused", sk_n, [["v", "2"], *ys, ["route", "flood"], exp], pc, False)
    add("timed entry, via report 70", sk_n, [["v", "3"], ["y", lt2.command_tag(ce, n, 1).hex()], ["route", "flood"],
                                             ["p", bridge], ["at", str(t0 + 3600)], ["via", ys[0][1]],
                                             ["g", "0123456789abcdef"], exp], pc, True)
    return out


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["vectors"]:
        print(json.dumps(vectors(), indent=2))
