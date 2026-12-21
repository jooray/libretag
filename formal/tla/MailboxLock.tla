----------------------------- MODULE MailboxLock -----------------------------
(***************************************************************************)
(* LibreTag: which mailbox keys a bridge locks for a report                *)
(* (PROTOCOL.md 4.2 "Lock"; lt2svc._lock, Bridge.lockReport,               *)
(* lt_bridge_core.c lt_bridge_lock_report since ZephCore patch 0085).      *)
(* All three bridges apply the same rule now; NoLead and SingleLock keep   *)
(* the ZephCore node before patch 0085 for regression.                     *)
(*                                                                         *)
(* One report x. Time is three phases relative to the moment the report is *)
(* on air: "pre" (more than anchor_lead_s before), "lead" (within          *)
(* anchor_lead_s before), "post" (after). Each bridge remembers in which   *)
(* phase an anchor of a key reached it. The owner's key fits the           *)
(* commitment c of the genuine packet P; a stranger's key fits only the    *)
(* variant Pe he re-sends with another c.                                  *)
(***************************************************************************)
EXTENDS Naturals, FiniteSets, TLC

CONSTANTS
    Bridges,
    Own, Evil,      \* keys (model values)
    NoLead,         \* bridges without the anchor_lead check (ZephCore before patch 0085)
    SingleLock,     \* bridges that keep one key per report and refuse frames it does not fit (the same)
    RamBridges,     \* bridges that keep anchors and locks in RAM (ZephCore): a restart loses them
    MaxRestart,     \* restarts in a behaviour
    EvilKnowsX      \* the stranger can compute x before the report (a view share)

VARIABLES
    gph,        \* "pre" | "lead" | "post"
    pubKey,     \* keys whose anchor is on the relays
    onair,      \* variants of the report on air: "P", "Pe"
    kat,        \* kat[b][k]: phase in which k's anchor reached b ("none": not yet)
    heard,      \* heard[b]: variants b has processed
    hfirst,     \* the variant b heard first ("none": nothing yet)
    lock,       \* lock[b]: keys locked for x
    restarts

vars == <<gph, pubKey, onair, kat, heard, hfirst, lock, restarts>>
Keys == {Own, Evil}

Fits(k, v) == (k = Own /\ v = "P") \/ (k = Evil /\ v = "Pe")

Init ==
    /\ gph = "pre" /\ pubKey = {} /\ onair = {}
    /\ kat = [b \in Bridges |-> [k \in Keys |-> "none"]]
    /\ heard = [b \in Bridges |-> {}] /\ hfirst = [b \in Bridges |-> "none"]
    /\ lock = [b \in Bridges |-> {}]
    /\ restarts = 0

Advance == gph = "pre" /\ gph' = "lead" /\ UNCHANGED <<pubKey, onair, kat, heard, hfirst, lock, restarts>>

\* the tag transmits the report
TagTx ==
    /\ gph # "post" /\ gph' = "post" /\ onair' = {"P"}
    /\ UNCHANGED <<pubKey, kat, heard, hfirst, lock, restarts>>

\* the app publishes its anchor (normally long before; late for a new install or session)
OwnerAnchor == Own \notin pubKey /\ pubKey' = pubKey \cup {Own} /\ UNCHANGED <<gph, onair, kat, heard, hfirst, lock, restarts>>

\* a stranger names x: after the report he read it from the air or the relays
EvilAnchor ==
    /\ Evil \notin pubKey /\ (gph = "post" \/ EvilKnowsX)
    /\ pubKey' = pubKey \cup {Evil}
    /\ UNCHANGED <<gph, onair, kat, heard, hfirst, lock, restarts>>

\* ... and re-sends the packet with a c that fits his key
EvilTx ==
    /\ "P" \in onair /\ Evil \in pubKey /\ "Pe" \notin onair
    /\ onair' = onair \cup {"Pe"}
    /\ UNCHANGED <<gph, pubKey, kat, heard, hfirst, lock, restarts>>

Deliver(b, k) ==
    /\ k \in pubKey /\ kat[b][k] = "none"
    /\ kat' = [kat EXCEPT ![b][k] = gph]
    /\ UNCHANGED <<gph, pubKey, onair, heard, hfirst, lock, restarts>>

Hear(b, v) ==
    LET leadOK(k) == IF b \in NoLead THEN kat[b][k] # "none" ELSE kat[b][k] = "pre"
        cand == {k \in Keys : leadOK(k) /\ Fits(k, v)}
    IN
    /\ v \in onair /\ v \notin heard[b]
    /\ heard' = [heard EXCEPT ![b] = @ \cup {v}]
    /\ hfirst' = [hfirst EXCEPT ![b] = IF @ = "none" THEN v ELSE @]
    /\ lock' = [lock EXCEPT ![b] = IF b \in SingleLock /\ @ # {} THEN @ ELSE @ \cup cand]
    /\ UNCHANGED <<gph, pubKey, onair, kat, restarts>>

\* a restart of a node that keeps everything in RAM: the anchors come again from the relays and count
\* as known from then on (node uptime, never created_at), so nothing locks for the first
\* anchor_lead_s. The lock for x and what was heard are gone too; a later copy can be heard again.
Restart(b) ==
    /\ b \in RamBridges /\ restarts < MaxRestart
    /\ restarts' = restarts + 1
    /\ kat' = [kat EXCEPT ![b] = [k \in Keys |-> "none"]]
    /\ heard' = [heard EXCEPT ![b] = {}]
    /\ hfirst' = [hfirst EXCEPT ![b] = "none"]
    /\ lock' = [lock EXCEPT ![b] = {}]
    /\ UNCHANGED <<gph, pubKey, onair>>

Next ==
    \/ Advance \/ TagTx \/ OwnerAnchor \/ EvilAnchor \/ EvilTx
    \/ \E b \in Bridges : (\E k \in Keys : Deliver(b, k)) \/ (\E v \in {"P", "Pe"} : Hear(b, v)) \/ Restart(b)

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
TypeOK ==
    /\ gph \in {"pre", "lead", "post"}
    /\ \A b \in Bridges : lock[b] \subseteq Keys /\ heard[b] \subseteq {"P", "Pe"}

\* the owner's key, known in time, is locked at every bridge that heard the genuine report:
\* a stranger can add a key, never remove the owner's
OwnerLocked == \A b \in Bridges : ("P" \in heard[b] /\ kat[b][Own] = "pre") => Own \in lock[b]

\* a stranger's key locks only when it was known anchor_lead_s before the report
StrangerNeedsLead == \A b \in Bridges : Evil \in lock[b] => kat[b][Evil] = "pre"

\* bridges that saw the same anchors at the same times and heard the same packets lock the same keys
LockAgreement ==
    \A b1, b2 \in Bridges : (heard[b1] = heard[b2] /\ kat[b1] = kat[b2]) => lock[b1] = lock[b2]

\* two bridges that both heard the genuine report never hold disjoint non-empty key sets
NoDisjointLocks ==
    \A b1, b2 \in Bridges :
        ("P" \in heard[b1] /\ "P" \in heard[b2] /\ kat[b1] = kat[b2] /\ lock[b1] # {} /\ lock[b2] # {})
            => (lock[b1] \cap lock[b2]) # {}

\* probe (expected to be violated, by design): an owner's anchor that arrived within anchor_lead_s
\* of the report does not lock
Probe_LateAnchorLocks == \A b \in Bridges : ("P" \in heard[b] /\ kat[b][Own] = "lead") => Own \in lock[b]
=============================================================================
