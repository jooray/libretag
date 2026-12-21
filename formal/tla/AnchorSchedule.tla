--------------------------- MODULE AnchorSchedule ---------------------------
(***************************************************************************)
(* LibreTag: the tag's schedule anchor and the apps' view of it            *)
(* (PROTOCOL.md 2.6, 3.3 bit 6).                                           *)
(*                                                                         *)
(* Tag: anchor n_a plus the previous grid for 3 slots (lt_core.c           *)
(* lt_sched_*, main_tracker.cpp sched_flood / sched_window_ack / take_ack).*)
(* App: AppAnchor (quietmesh.py, QuietMesh.kt, quietmesh.js): one grid A,  *)
(* at most one candidate, `seen', `known', and the overdue rule.           *)
(*                                                                         *)
(* A grid is [n, cfg]: the anchor report and the schedule configuration    *)
(* (interval_min, report_every) the grid was built with. Each app sees     *)
(* only published report copies, its own ACK decisions and "ack sent"      *)
(* notes; ACKs and notes may be lost. The Lean proof lt3_schedule_sound    *)
(* covers one app under stated assumptions; here the losses are            *)
(* independent, there may be two controllers, and the tag reboots.         *)
(***************************************************************************)
EXTENDS Naturals, FiniteSets, TLC

CONSTANTS
    Apps,               \* controllers (model values)
    MaxN,               \* reports 1..MaxN
    MaxReboot,
    CfgChange,          \* the IDLE schedule is changed once (SET_IDLE or the console)
    OverdueRule,        \* app rule 2: stop claiming once the announced report is overdue
    MustFloodCand,      \* app rule 1: a MUST_FLOOD hello makes n the candidate
    UnscheduledFloods,  \* reports may follow each other without a slot in between (events, answers)
    ForeignNoteRule,    \* another controller's "ack sent" note for the newest report makes n the candidate
    FutureNoteRule,     \* app 0.18.0: such a note for a report the app does not have yet hides the schedule
    PrevOnAck,          \* tag 0.12.0: the previous grid lives 3 slots after an ACK moved the anchor too, and
                        \* an ACK of the report a flood already moved to changes nothing (FALSE: 0.11.x)
    LossyNotes          \* an "ack sent" note may be lost (FALSE: it arrives before the next slot)

VARIABLES
    \* ---- tag ----
    tn, nrep, tph,          \* next counter, last report, "sleep" | "listen"
    anc, gcfg,              \* anchor report (0: none) and the cfg of its grid
    prev, pcfg, prevLeft,   \* previous grid and its slots left
    tcfg,                   \* current interval_min / report_every
    acked, must, flooded,   \* this report: ACK taken, MUST_FLOOD, a flood copy went out
    boot, reboots, ticked,
    aged,                   \* reports sent at least one slot ago (their radio time says so)
    \* ---- channels ----
    pub,                    \* report copies on the relays
    air,                    \* ACKs on their way to the tag: [n, keep, from]
    notes,                  \* "ack sent" notes: [n, from]
    \* ---- apps ----
    A, cand, seen, lastN, known, overdue,
    \* ---- ghost ----
    bootGap                 \* between a reboot and the first slot after its BOOT report

tagVars == <<tn, nrep, tph, anc, gcfg, prev, pcfg, prevLeft, tcfg, acked, must, flooded, boot, reboots, ticked, aged>>
chanVars == <<pub, air, notes>>
appVars == <<A, cand, seen, lastN, known, overdue>>
vars == <<tagVars, chanVars, appVars, bootGap>>

SymApps == Permutations(Apps)   \* symmetry set for the cfg files

NoGrid == [n |-> 0, cfg |-> 0]

Init ==
    /\ tn = 1 /\ nrep = 0 /\ tph = "sleep"
    /\ anc = 0 /\ gcfg = 0 /\ prev = 0 /\ pcfg = 0 /\ prevLeft = 0 /\ tcfg = 0
    /\ acked = FALSE /\ must = FALSE /\ flooded = FALSE
    /\ boot = FALSE /\ reboots = 0 /\ ticked = FALSE /\ aged = {}
    /\ pub = {} /\ air = {} /\ notes = {}
    /\ A = [a \in Apps |-> NoGrid] /\ cand = [a \in Apps |-> 0]
    /\ seen = [a \in Apps |-> {}] /\ lastN = [a \in Apps |-> 0]
    /\ known = [a \in Apps |-> FALSE] /\ overdue = [a \in Apps |-> FALSE]
    /\ bootGap = FALSE

-----------------------------------------------------------------------------
(* The tag                                                                 *)

\* a flood copy of report n starts: the anchor moves, the old grid stays for 3 slots
\* (lt_sched_on_flood_sent; the move happens at TX start even if the packet is lost)
MoveByFlood(n) ==
    /\ anc' = n /\ gcfg' = tcfg
    /\ IF anc # 0
       THEN prev' = anc /\ pcfg' = gcfg /\ prevLeft' = 3
       ELSE UNCHANGED <<prev, pcfg, prevLeft>>

\* report n: a hello or routed copy ("h", carries anchor_delta, SCHED_MISMATCH, MUST_FLOOD), or a
\* flood as the first copy ("f")
TagReport(kind, m) ==
    LET n == tn
        cp == IF kind = "h"
              THEN [n |-> n, j |-> "h", delta |-> IF anc = 0 THEN 0 ELSE n - anc,
                    mis |-> (anc # 0 /\ gcfg # tcfg), must |-> m, boot |-> boot, cfg |-> tcfg]
              ELSE [n |-> n, j |-> "f", delta |-> 0, mis |-> FALSE, must |-> FALSE, boot |-> boot, cfg |-> tcfg]
    IN
    /\ tph = "sleep" /\ tn <= MaxN
    /\ UnscheduledFloods \/ ticked \/ nrep = 0 \/ boot
    /\ kind = "f" => ~m
    /\ pub' = pub \cup {cp}
    /\ IF kind = "f" THEN MoveByFlood(n) ELSE UNCHANGED <<anc, gcfg, prev, pcfg, prevLeft>>
    /\ nrep' = n /\ tn' = n + 1 /\ tph' = "listen"
    /\ acked' = FALSE /\ must' = m /\ flooded' = (kind = "f")
    /\ boot' = FALSE /\ ticked' = FALSE
    /\ air' = {}    \* an ACK for an older report matches nothing any more
    /\ UNCHANGED <<tcfg, reboots, aged, notes, appVars, bootGap>>

\* EV_DECIDE: the MUST_FLOOD hello got no ACK, the flood goes out (report_decide)
TagDecideFlood ==
    /\ tph = "listen" /\ must /\ ~acked /\ ~flooded
    /\ MoveByFlood(nrep)
    /\ flooded' = TRUE
    /\ pub' = pub \cup {[n |-> nrep, j |-> "f", delta |-> 0, mis |-> FALSE, must |-> FALSE,
                         boot |-> FALSE, cfg |-> tcfg]}
    /\ UNCHANGED <<tn, nrep, tph, tcfg, acked, must, boot, reboots, ticked, aged, air, notes, appVars, bootGap>>

\* an ACK for (nrep, 0) in the listen window (take_ack, lt_sched_on_window_ack). KEEP_ANCHOR is
\* honoured only with a valid anchor whose grid matches the current schedule (IDLE assumed).
\* 0.12.0 (PrevOnAck): an ACK of the report a flood already moved the anchor to changes nothing; an
\* ACK that moves the anchor keeps the old grid for 3 slots, as a flood does. 0.11.x dropped the
\* previous grid in both cases.
TagRecvAck(pkt) ==
    LET honour == pkt.keep /\ anc # 0 /\ gcfg = tcfg IN
    /\ pkt \in air /\ pkt.n = nrep /\ tph = "listen" /\ ~acked
    /\ air' = air \ {pkt}
    /\ acked' = TRUE
    /\ IF honour \/ (PrevOnAck /\ anc = nrep)
       THEN UNCHANGED <<anc, gcfg, prev, pcfg, prevLeft>>
       ELSE IF PrevOnAck
       THEN /\ anc' = nrep /\ gcfg' = tcfg
            /\ IF anc # 0
               THEN prev' = anc /\ pcfg' = gcfg /\ prevLeft' = 3
               ELSE UNCHANGED <<prev, pcfg, prevLeft>>
       ELSE /\ anc' = nrep
            /\ gcfg' = IF anc = nrep THEN gcfg ELSE tcfg
            /\ prev' = 0 /\ pcfg' = 0 /\ prevLeft' = 0
    /\ UNCHANGED <<tn, nrep, tph, tcfg, must, flooded, boot, reboots, ticked, aged, pub, notes, appVars, bootGap>>

TagSleep ==
    /\ tph = "listen"
    /\ (must /\ ~acked) => flooded
    /\ tph' = "sleep"
    /\ UNCHANGED <<tn, nrep, anc, gcfg, prev, pcfg, prevLeft, tcfg, acked, must, flooded, boot, reboots, ticked, aged>>
    /\ UNCHANGED <<chanVars, appVars, bootGap>>

\* SET_IDLE or the console changes the schedule; the grid keeps the old one until the next anchor
TagSetCfg ==
    /\ CfgChange /\ tph = "sleep" /\ tcfg = 0
    /\ tcfg' = 1
    /\ UNCHANGED <<tn, nrep, tph, anc, gcfg, prev, pcfg, prevLeft, acked, must, flooded, boot, reboots, ticked, aged>>
    /\ UNCHANGED <<chanVars, appVars, bootGap>>

\* lt_sched_on_reboot: no grid until the boot report
TagReboot ==
    /\ tph = "sleep" /\ reboots < MaxReboot
    /\ reboots' = reboots + 1
    /\ anc' = 0 /\ gcfg' = 0 /\ prev' = 0 /\ pcfg' = 0 /\ prevLeft' = 0
    /\ boot' = TRUE /\ ticked' = FALSE /\ bootGap' = TRUE
    /\ UNCHANGED <<tn, nrep, tph, tcfg, acked, must, flooded, aged>>
    /\ UNCHANGED <<chanVars, appVars>>

-----------------------------------------------------------------------------
(* The apps                                                                *)

\* AppAnchor.on_report for copy cp, then the ACK decision for a new report:
\* "none" (too old, offline), "keep" (KEEP_ANCHOR, steady hello only), "move" (a re-anchoring ACK)
AppSee(a, cp, ackMode) ==
    LET n == cp.n
        flood == cp.j = "f"
        bad == cp.mis \/ cp.delta = 0
        na == n - cp.delta
        g == IF A[a].n = na THEN A[a]
             ELSE IF cand[a] = na \/ na \in seen[a] THEN [n |-> na, cfg |-> cp.cfg]
             ELSE NoGrid
        A1 == IF flood THEN [n |-> n, cfg |-> cp.cfg] ELSE IF bad THEN NoGrid ELSE g
        keepOK == ~flood /\ ~cp.must /\ ~cp.mis /\ ~cp.boot /\ A1.n # 0
        liveAck == ackMode = "move" \/ (MustFloodCand /\ cp.must)
    IN
    /\ cp \in pub /\ n >= lastN[a]
    /\ IF n = lastN[a]
       THEN \* second sighting of the newest report
            /\ ackMode = "none"
            /\ IF flood
               THEN /\ A' = [A EXCEPT ![a] = IF @.n = n THEN @ ELSE [n |-> n, cfg |-> cp.cfg]]
                    /\ cand' = [cand EXCEPT ![a] = 0]
                    /\ known' = [known EXCEPT ![a] = TRUE]
               ELSE /\ cand' = IF MustFloodCand /\ cp.must /\ cand[a] # n /\ A[a].n # n
                               THEN [cand EXCEPT ![a] = n] ELSE cand
                    /\ UNCHANGED <<A, known>>
            /\ UNCHANGED <<seen, lastN, overdue, air, notes>>
       ELSE /\ ackMode = "keep" => keepOK
            /\ A' = [A EXCEPT ![a] = A1]
            /\ known' = [known EXCEPT ![a] = A1.n # 0]
            /\ cand' = [cand EXCEPT ![a] = IF ~flood /\ liveAck /\ A1.n # n THEN n ELSE 0]
            /\ seen' = [seen EXCEPT ![a] = @ \cup {n}]
            /\ lastN' = [lastN EXCEPT ![a] = n]
            \* the deadline counts from the report's radio time: a report that comes a slot late is overdue at once
            /\ overdue' = [overdue EXCEPT ![a] = OverdueRule /\ n \in aged]
            /\ IF ackMode = "none"
               THEN UNCHANGED <<air, notes>>
               ELSE /\ air' = IF n = nrep THEN air \cup {[n |-> n, keep |-> ackMode = "keep", from |-> a]} ELSE air
                    /\ notes' = IF Cardinality(Apps) > 1 THEN notes \cup {[n |-> n, from |-> a]} ELSE notes
    /\ UNCHANGED <<tagVars, pub, bootGap>>

\* another controller's ACK of the newest report went out (PROTOCOL.md 2.6, last paragraph). A note is
\* ephemeral: an app gets it while it is online, within the slot (the app keeps one that came before
\* its report for 5 minutes). An app that reads the report a slot later never sees the note.
AppNote(a, nt) ==
    /\ ForeignNoteRule
    /\ nt \in notes /\ nt.from # a /\ nt.n = lastN[a] /\ nt.n \notin aged
    /\ A[a].n # nt.n /\ cand[a] # nt.n
    /\ cand' = [cand EXCEPT ![a] = nt.n]
    /\ UNCHANGED <<tagVars, chanVars, A, seen, lastN, known, overdue, bootGap>>

\* F14 (onForeignAckAhead): another controller's ACK went out for a report this app does not have.
\* No exact schedule until that report or a later one arrives; the grids stay for sends.
AppNoteAhead(a, nt) ==
    /\ FutureNoteRule
    /\ nt \in notes /\ nt.from # a /\ nt.n > lastN[a] /\ known[a] /\ nt.n \notin aged
    /\ known' = [known EXCEPT ![a] = FALSE]
    /\ UNCHANGED <<tagVars, chanVars, A, cand, seen, lastN, overdue, bootGap>>

\* every note that would change an app's view has arrived
NotesIn == \A a \in Apps, nt \in notes : ~ENABLED AppNote(a, nt) /\ ~ENABLED AppNoteAhead(a, nt)

\* claims_schedule: the announced next report is overdue by more than half an interval
AppOverdue(a) ==
    /\ OverdueRule /\ ~overdue[a]
    /\ overdue' = [overdue EXCEPT ![a] = TRUE]
    /\ UNCHANGED <<tagVars, chanVars, A, cand, seen, lastN, known, bootGap>>

\* one slot passes: the previous grid uses up one of its 3 slots. The app's overdue rule is a
\* timer of half an interval, so by now every app that has not seen the newest report is overdue.
Tick ==
    /\ tph = "sleep" /\ ~boot
    /\ OverdueRule => \A a \in Apps : lastN[a] < nrep => overdue[a]
    /\ ~LossyNotes => NotesIn
    /\ prevLeft' = IF prevLeft > 0 THEN prevLeft - 1 ELSE 0
    /\ prev' = IF prevLeft <= 1 THEN 0 ELSE prev
    /\ pcfg' = IF prevLeft <= 1 THEN 0 ELSE pcfg
    /\ ticked' = TRUE /\ bootGap' = FALSE
    /\ aged' = 1..nrep
    /\ UNCHANGED <<tn, nrep, tph, anc, gcfg, tcfg, acked, must, flooded, boot, reboots>>
    /\ UNCHANGED <<chanVars, appVars>>
\* (defined after the apps: with reliable notes a slot passes only after they arrived)

Next ==
    \/ \E k \in {"h", "f"}, m \in BOOLEAN : TagReport(k, m)
    \/ TagDecideFlood \/ TagSleep \/ Tick \/ TagSetCfg \/ TagReboot
    \/ \E p \in air : TagRecvAck(p)
    \/ \E a \in Apps :
        \/ \E cp \in pub, m \in {"none", "keep", "move"} : AppSee(a, cp, m)
        \/ \E nt \in notes : AppNote(a, nt) \/ AppNoteAhead(a, nt)
        \/ AppOverdue(a)

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
TypeOK ==
    /\ tn \in 1..(MaxN + 1) /\ nrep \in 0..MaxN /\ tph \in {"sleep", "listen"}
    /\ anc \in 0..MaxN /\ prev \in 0..MaxN /\ prevLeft \in 0..3
    /\ \A a \in Apps : A[a].n \in 0..MaxN /\ cand[a] \in 0..MaxN /\ lastN[a] \in 0..MaxN

TagGrids ==
    (IF anc # 0 THEN {[n |-> anc, cfg |-> gcfg]} ELSE {})
        \cup (IF prev # 0 THEN {[n |-> prev, cfg |-> pcfg]} ELSE {})

\* the UI shows A as the exact schedule
Claims(a) == known[a] /\ A[a].n # 0 /\ cand[a] = 0 /\ ~overdue[a]

\* whenever an app shows the schedule as known, its grid is one the tag listens on
Sound == \A a \in Apps : (Claims(a) /\ ~bootGap) => A[a] \in TagGrids

\* the same without the cfg of the grid (the anchor report alone)
SoundN == \A a \in Apps : (Claims(a) /\ ~bootGap) => A[a].n \in {anc, prev} \ {0}

\* an up-to-date app that holds a confirmed grid has at least one grid the tag listens on,
\* so its timed sends reach a listening slot
HeldUseful ==
    \A a \in Apps :
        (tph = "sleep" /\ lastN[a] = nrep /\ ~bootGap /\ A[a].n # 0)
            => ({A[a].n, cand[a]} \cap ({anc, prev} \ {0})) # {}

\* the same for an app that read the newest report in time (not a slot or more late)
HeldUsefulLive ==
    \A a \in Apps :
        (tph = "sleep" /\ lastN[a] = nrep /\ ~bootGap /\ A[a].n # 0 /\ ~overdue[a])
            => ({A[a].n, cand[a]} \cap ({anc, prev} \ {0})) # {}

\* probe (expected to be violated): the app holds only a candidate the tag never anchored on
Probe_CandOnly ==
    \A a \in Apps :
        (tph = "sleep" /\ lastN[a] = nrep /\ ~bootGap /\ A[a].n = 0 /\ cand[a] # 0) => cand[a] \in {anc, prev}
=============================================================================
