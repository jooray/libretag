--------------------------- MODULE CommandDelivery ---------------------------
(***************************************************************************)
(* LibreTag: delivery of a command from an app to the tag through the      *)
(* signed Nostr mailbox and the bridges (PROTOCOL.md 3, 3.5, 4, 4.1, 4.3). *)
(*                                                                         *)
(* The default constants model the design after the fixes of 2026-12-18/19 *)
(* (tracker 0.12.0, app 0.18.0, web app 0.7.0, Python bridge 0.9.0,        *)
(* Android bridge 0.8.0, ZephCore patch 0089): cmd_seq is a serial number  *)
(* and the tag runs only a newer one, the apps confirm by the pair and     *)
(* know "superseded", bridges publish a "command sent" note, the runner-up *)
(* takes over, deletions are checked with the relays after a start, the    *)
(* newest entry of a key wins, a deletion ends the fallback, every known   *)
(* send of a group counts for the answer wait (F10), a done claim needs no *)
(* own send (F11). The older behaviours stay selectable: OldTag, OldApp,   *)
(* NoReplaceDelete, OldBridge, AnyTxSetsRefs, DoneNeedsOwnSend.            *)
(* ZephCore is the bridge node as it is now (no claim round, no note).     *)
(*                                                                         *)
(* Every participant keeps its own state and sees the others only through  *)
(* two channels:                                                           *)
(*   radio  : `rep' (the reports the tag put on air), `air' (commands and  *)
(*            ACKs on their way to the tag);                               *)
(*   relays : `pubRep', `entLo/entHi', `delRelay', `claims', `notes',      *)
(*            `doneClaims'.                                                *)
(* A receiver takes a message in its own step, any time later or never.    *)
(* Variables marked "ghost" are history for the invariants; no action      *)
(* guard of a participant reads another participant's variables or a ghost.*)
(* Three things stand outside that rule and belong to the environment:     *)
(*   `good' (tn >= GoodFrom): from then on nothing fails and guards are    *)
(*   strengthened so that deliveries are timely;                           *)
(*   SyncRounds and ~LossyNotes: the same idealisation for the claim round *)
(*   and the notes alone, while everything else may still fail;            *)
(*   OnAirNow: a packet sealed for another report is dropped at once,      *)
(*   because the tag could never open it.                                  *)
(*                                                                         *)
(* See README.md for the abstraction, the code mapping and the expected    *)
(* result of each invariant per configuration.                             *)
(***************************************************************************)
EXTENDS Naturals, FiniteSets, Sequences, TLC

CONSTANTS
    Bridges,            \* set of naturals; the lower number wins a claim round
    Apps,               \* controllers (model values): devices holding the command key
    Cmds,               \* command instances (model values); each gets one (cmd_seq, cmd_fp) pair when queued
    None, Console,      \* model values
    MaxN,               \* the tag sends reports 1..MaxN
    Ahead,              \* untimed entries reach this many counters ahead (10 in the apps)
    MaxCrash,           \* bridge restarts in a behaviour
    MaxReboot,          \* tag reboots in a behaviour
    OrphanK,            \* reports within which a command must be settled once channels are good
    GoodFrom,           \* channels are reliable and nothing restarts once tn >= GoodFrom (MaxN + 2: never)
    RadioFails,         \* a bridge's radio may refuse a frame
    Fallbacks,          \* sends have a fallback flood (a send along a path, or route "both")
    AppAcks,            \* the apps ACK reports
    \* --- tag ---
    OldTag,             \* firmware 0.11.x: one remembered pair, any other pair runs; console `track' clears the pair
    ConsoleTrack,       \* the USB console `track' command is used once
    \* --- bridges (sets of bridges) ---
    ZephCore,           \* the ZephCore node: no command claim round, no note, RAM only, sent at enqueue
    OldBridge,          \* before Python 0.9.0 / Android 0.8.0 / patch 0087: no note, the loser believes the winner,
                        \* answered before the send, first seen wins, no deletion check, no fallback cancel
    \* --- bridge switches ---
    ZcClaims,           \* F12 (not implemented): ZephCore runs the claim round, publishes the note, sent = on air
    AnyTxSetsRefs,      \* F10 (commit ba2b2ec): a timed send and a fallback note count for answer_wait, and an
                        \* entry made before a restart waits. FALSE: the bridges before that commit
    DoneNeedsOwnSend,   \* TRUE: a done claim closes a group only at a bridge that sent it itself (before
                        \* ba2b2ec). FALSE: F11, the code now
    LossyClaims,        \* a bridge may miss a rival's claim
    LossyNotes,         \* a "command sent" note may be lost or late
    SyncRounds,         \* idealised timing of the claim round and the takeover (see BridgeDecide, BridgeTakeover)
    Timed,              \* timed (slot) entries are modelled
    \* --- apps ---
    OldApp,             \* apps before 0.18.0 / 0.7.0: confirm needs CMD_ACK, a claim means "sent", no "superseded",
                        \* ended commands are forgotten
    NoReplaceDelete,    \* web app up to 0.6.4: a replaced command's entries stay
    Requeue,            \* D3: a superseded command is queued once more with the next number
    LossyDelPub         \* a deletion may never reach the relays the bridges read

VARIABLES
    \* ---- tag (firmware/zephcore/zephcore/src/main_tracker.cpp) ----
    tn,         \* next counter (n_cur)
    nrep,       \* last report sent (n_report), 0 before the first
    tphase,     \* "sleep" | "listen" (window of nrep) | "slot" (a check on nrep's grid)
    last,       \* last executed command (last_cmd_seq, last_cmd_fp), persisted
    pack,       \* pending_ack (RAM)
    left,       \* cmd_ack_left (RAM)
    lsca,       \* last_sent.cmd_ack (RAM)
    answered,   \* this wake-up already sent a quick answer (RAM)
    slotUsed,   \* one slot per report in this model
    reboots, consoleUsed,
    \* ---- radio ----
    rep,        \* rep[n]: what report n says: [ack, seq]; seq is the command whose pair it shows
    air,        \* packets on their way to the tag: [t, c, n]
    \* ---- relays ----
    pubRep,     \* counters whose kind 4243 is on the relays
    entLo, entHi, \* untimed entries of command c cover counters entLo[c]..entHi[c] (0: none)
    delRelay,   \* commands whose deletions (NIP-09) are on the relays
    claims,     \* command claims [b, n]
    notes,      \* "command sent" notes [c, n, b, f ("1" | "2"), tm (for a timed entry)]
    doneClaims, \* done claims [c, n]
    \* ---- apps ----
    pend,       \* pend[a]: None or [c, qn, sent, qt, rq] (qt is a ghost: the tag's next counter then)
    lastN,      \* newest report the app has
    conf,       \* commands the app shows as confirmed
    ended,      \* commands the app cancelled, replaced, let expire or ended as superseded
    told,       \* ended commands the app reported as "carried out anyway"
    by,         \* by[c]: the app that queued c (None: not queued yet; each instance is queued once)
    num,        \* num[c]: its cmd_seq, a serial number (0: not queued yet)
    qlog,       \* commands in the order they were queued (created_at of their entries)
    \* ---- bridges ----
    bst,        \* bst[b][c]: "none" | "stored" | "deleted" | "dropped"
    bhi,        \* bhi[b][c]: highest counter of c's entries this bridge holds
    order,      \* order[b]: commands in the order their entries arrived (OldBridge: first seen wins)
    hd,         \* newest report heard live
    dn,         \* newest report that counts as answered for the key
    dl,         \* delivery under way: [ph, c, n, old], ph "idle" | "claim" | "runner" | "won" | "wait"
    ref,        \* cmd_refs: ref[b][c] = the reports the group's command is known to have gone out for
    sref,       \* send_refs: the same, own sends only
    tsent,      \* tsent[b][c]: newest `via' a timed entry was sent for
    fb,         \* armed fallback [c, n] (c = None: none)
    gdone,      \* groups this bridge holds as done
    delSeen,    \* deletions this bridge has processed
    loaded,     \* the deletions of the last 48 h were read from the relays since the start
    crashes,
    \* ---- ghosts ----
    execLog,    \* what the tag executed, in order
    execEnded,  \* the tag executed a command some app had already ended
    execSup,    \* the tag executed a command after an app had ended it as superseded
    supd,       \* commands ended as superseded
    txBy,       \* txBy[n]: bridges that transmitted an untimed command for report n
    txNW,       \* the same, without those that sent after the answer wait
    txCN,       \* [c, n]: command c went on air for report n (untimed, timed or fallback)
    everDel,    \* everDel[b]: deletions that reached b at any time (survives a restart)
    gsent,      \* gsent[b][c]: report the bridge itself last sent c for (survives a restart)
    cmdTxAfterDel, fbAfterDel, noWait

tagVars    == <<tn, nrep, tphase, last, pack, left, lsca, answered, slotUsed, reboots, consoleUsed>>
radioVars  == <<rep, air>>
relayVars  == <<pubRep, entLo, entHi, delRelay, claims, notes, doneClaims>>
appVars    == <<pend, lastN, conf, ended, told, by, num, qlog>>
bridgeVars == <<bst, bhi, order, hd, dn, dl, ref, sref, tsent, fb, gdone, delSeen, loaded, crashes>>
ghostVars  == <<execLog, execEnded, execSup, supd, txBy, txNW, txCN, everDel, gsent, cmdTxAfterDel, fbAfterDel, noWait>>
vars == <<tagVars, radioVars, relayVars, appVars, bridgeVars, ghostVars>>

\* symmetry sets for the cfg files (never with a temporal property)
SymCmds == Permutations(Cmds)
SymCmdsApps == Permutations(Cmds) \cup Permutations(Apps)

\* the environment's switch: from report GoodFrom on, deliveries are timely and nothing fails
good == tn >= GoodFrom
goodAt == GoodFrom

-----------------------------------------------------------------------------
Min2(a, b) == IF a <= b THEN a ELSE b
Max2(a, b) == IF a >= b THEN a ELSE b
MinSet(S) == CHOOSE x \in S : \A y \in S : x <= y
MaxSet(S) == IF S = {} THEN 0 ELSE CHOOSE x \in S : \A y \in S : x >= y
Range(s) == {s[i] : i \in 1..Len(s)}

\* A packet is sealed for one report: the tag opens it only in that report's window or at a slot of
\* its grid. Packets for another report are lost on arrival, so the model drops them at once.
OnAirNow(S) == {p \in S : p.n = nrep}

Idle == [ph |-> "idle", c |-> None, n |-> 0, old |-> FALSE]
NoFb == [c |-> None, n |-> 0]
NoRep == [ack |-> FALSE, seq |-> None]
RestartRef == MaxN + 1      \* AnyTxSetsRefs: the entry was made before this start, a send may have gone out

NumOf(x) == IF x = None THEN 0 ELSE num[x]

\* ---- what a bridge of each kind does ----
Claims(b)     == b \notin ZephCore \/ (ZcClaims /\ b \notin OldBridge)
Notes(b)      == b \notin OldBridge /\ Claims(b)        \* publishes the note and acts on a rival's
DelMemory(b)  == ~(b \in ZephCore /\ b \in OldBridge)   \* a deletion of an entry not seen yet is remembered
Gate(b)       == b \notin OldBridge                     \* deletions are checked with the relays
RamOnly(b)    == b \in ZephCore
SentAtEnq(b)  == b \in ZephCore /\ ~ZcClaims            \* an abandoned transmission still counts as sent
RelayAnswer(b) == b \notin OldBridge /\ b \notin ZephCore \* a 4243 copy of the answer cancels the fallback

\* the per-event deletion query (kinds [5], #e [id], EOSE from every relay): when the entry arrives, and
\* (Python, Android) again before the claim round while the 48 h of deletions are not read yet
CheckArr(b)   == Gate(b) /\ (b \in ZephCore \/ ~loaded[b])
CheckStart(b) == Gate(b) /\ b \notin ZephCore /\ ~loaded[b]
DelFound(b, c) == CheckStart(b) /\ c \in delRelay

\* bridge b holds an unsent, undeleted untimed entry of c for report n
Covers(b, c, n) == bst[b][c] = "stored" /\ entLo[c] <= n /\ n <= bhi[b][c]

\* one per key and report: the newest entry (highest created_at; PROTOCOL.md 4, 4.2), or with OldBridge
\* the one seen first. All controllers of a tag sign with the same key sk_n.
Pos(c) == CHOOSE i \in 1..Len(qlog) : qlog[i] = c
Idx(ord, c) == CHOOSE i \in 1..Len(ord) : ord[i] = c
PickOf(b, S, ord) ==
    IF S = {} THEN None
    ELSE IF b \in OldBridge THEN CHOOSE c \in S : \A x \in S : Idx(ord, c) <= Idx(ord, x)
    ELSE CHOOSE c \in S : \A x \in S : Pos(x) <= Pos(c)
Pick(b, n) == PickOf(b, {c \in Cmds : Covers(b, c, n)}, order[b])

EntryDue(b, c) == entHi[c] > bhi[b][c] /\ bst[b][c] \in {"none", "stored"}
DelDue(b, c) == c \in delRelay /\ c \notin delSeen[b]

\* a rival's "command sent" note this bridge has not acted on yet. Notes are ephemeral: only one for
\* the current report can still arrive.
NoteDue(b, nt) ==
    /\ Notes(b) /\ nt.b # b /\ nt.n = nrep /\ bst[b][nt.c] # "none"
    /\ \/ nt.f = "1" /\ nt.n \notin ref[b][nt.c]
       \/ nt.f = "2" /\ fb[b] = [c |-> nt.c, n |-> nt.n]
       \/ nt.f = "2" /\ AnyTxSetsRefs /\ nt.n \notin ref[b][nt.c]

\* notes reach the bridges before the tag moves on (within a second or two)
NotesTimely == (good \/ ~LossyNotes) => \A b \in Bridges, nt \in notes : ~NoteDue(b, nt)

\* with reliable channels: everything published has arrived and every pipeline is at rest
Settled ==
    /\ \A a \in Apps : lastN[a] = MaxSet(pubRep)
    /\ \A b \in Bridges : dl[b].ph = "idle" /\ loaded[b]
    /\ \A b \in Bridges, c \in Cmds : ~EntryDue(b, c) /\ ~DelDue(b, c)

-----------------------------------------------------------------------------
Init ==
    /\ tn = 1 /\ nrep = 0 /\ tphase = "sleep" /\ last = None
    /\ pack = FALSE /\ left = 0 /\ lsca = FALSE /\ answered = FALSE /\ slotUsed = FALSE
    /\ reboots = 0 /\ consoleUsed = FALSE
    /\ rep = [n \in 1..MaxN |-> NoRep] /\ air = {}
    /\ pubRep = {} /\ entLo = [c \in Cmds |-> 0] /\ entHi = [c \in Cmds |-> 0]
    /\ delRelay = {} /\ claims = {} /\ notes = {} /\ doneClaims = {}
    /\ pend = [a \in Apps |-> None] /\ lastN = [a \in Apps |-> 0]
    /\ conf = [a \in Apps |-> {}] /\ ended = [a \in Apps |-> {}] /\ told = [a \in Apps |-> {}]
    /\ by = [c \in Cmds |-> None] /\ num = [c \in Cmds |-> 0] /\ qlog = <<>>
    /\ bst = [b \in Bridges |-> [c \in Cmds |-> "none"]]
    /\ bhi = [b \in Bridges |-> [c \in Cmds |-> 0]]
    /\ order = [b \in Bridges |-> <<>>]
    /\ hd = [b \in Bridges |-> 0] /\ dn = [b \in Bridges |-> 0]
    /\ dl = [b \in Bridges |-> Idle]
    /\ ref = [b \in Bridges |-> [c \in Cmds |-> {}]]
    /\ sref = [b \in Bridges |-> [c \in Cmds |-> 0]]
    /\ tsent = [b \in Bridges |-> [c \in Cmds |-> 0]]
    /\ fb = [b \in Bridges |-> NoFb]
    /\ gdone = [b \in Bridges |-> {}] /\ delSeen = [b \in Bridges |-> {}]
    /\ loaded = [b \in Bridges |-> TRUE]
    /\ crashes = 0
    /\ execLog = <<>> /\ execEnded = FALSE /\ execSup = FALSE /\ supd = {}
    /\ txBy = [n \in 1..MaxN |-> {}] /\ txNW = [n \in 1..MaxN |-> {}] /\ txCN = {}
    /\ everDel = [b \in Bridges |-> {}]
    /\ gsent = [b \in Bridges |-> [c \in Cmds |-> 0]]
    /\ cmdTxAfterDel = FALSE /\ fbAfterDel = FALSE /\ noWait = FALSE

-----------------------------------------------------------------------------
(* The tag                                                                 *)

\* A regular report (start_report .. send_report). CMD_ACK rides while pending_ack, at most 3 reports.
\* Every report shows the pair of the last executed command, with or without the flag.
TagReport ==
    /\ tphase \in {"sleep", "slot"} /\ tn <= MaxN
    /\ good => Settled
    /\ NotesTimely
    /\ rep' = [rep EXCEPT ![tn] = [ack |-> pack, seq |-> last]]
    /\ nrep' = tn /\ tn' = tn + 1
    /\ left' = IF pack /\ left > 0 THEN left - 1 ELSE left
    /\ pack' = (pack /\ left' > 0)
    /\ lsca' = pack /\ answered' = FALSE /\ tphase' = "listen" /\ slotUsed' = FALSE
    /\ air' = {}
    /\ UNCHANGED <<last, reboots, consoleUsed>>
    /\ UNCHANGED <<relayVars, appVars, bridgeVars, ghostVars>>

\* take_command with lt_cmd_order (0.12.0). A "cmd" packet is sealed for the window of report n (k = 0),
\* a "tcmd" packet for a slot of the grid anchored at n.
\*   repeat (the last pair again): acknowledge again, never execute; no report when the last one already
\*          carried CMD_ACK (0.11.4) or this wake-up answered (0.10.6);
\*   new    (a newer number, or no command yet): execute, answer with report n + 1 and CMD_ACK (3.5);
\*   stale  (an older number, or the same number with another fingerprint): nothing at all.
\* OldTag (0.11.x): everything that is not a repeat is new.
\* The serial number does not wrap here (1..255 with a window of 127 in the code; formal/lean).
TagRecvCmd(pkt) ==
    LET c == pkt.c
        rpt == c = last
        stale == ~OldTag /\ last # None /\ c # last /\ num[c] <= num[last]
        noRep == rpt /\ (answered \/ (pkt.t = "cmd" /\ lsca))
    IN
    /\ pkt \in air /\ pkt.t \in {"cmd", "tcmd"} /\ pkt.n = nrep
    /\ pkt.t = "cmd" => tphase = "listen"
    /\ pkt.t = "tcmd" => tphase = "slot"
    /\ NotesTimely
    /\ air' = IF stale \/ noRep \/ tn > MaxN THEN air \ {pkt} ELSE {}
    /\ IF stale
       THEN UNCHANGED <<tagVars, rep, ghostVars>>
       ELSE
         /\ last' = c
         /\ execLog' = IF rpt THEN execLog ELSE Append(execLog, c)
         /\ execEnded' = (execEnded \/ (~rpt /\ \E a \in Apps : c \in ended[a]))
         /\ execSup' = (execSup \/ (~rpt /\ c \in supd))
         /\ IF noRep \/ tn > MaxN
            THEN /\ pack' = TRUE /\ left' = 3
                 /\ UNCHANGED <<rep, nrep, tn, lsca, answered, tphase, slotUsed>>
            ELSE \* the answer: report n + 1 with CMD_ACK now (PROTOCOL.md 3.5)
                 /\ rep' = [rep EXCEPT ![tn] = [ack |-> TRUE, seq |-> c]]
                 /\ nrep' = tn /\ tn' = tn + 1
                 /\ pack' = TRUE /\ left' = 2 /\ lsca' = TRUE
                 /\ answered' = TRUE
                 /\ tphase' = "listen" /\ slotUsed' = FALSE
         /\ UNCHANGED <<reboots, consoleUsed, supd, txBy, txNW, txCN, everDel, gsent, cmdTxAfterDel, fbAfterDel, noWait>>
    /\ UNCHANGED <<relayVars, appVars, bridgeVars>>

\* take_ack: an ACK of a report that carried CMD_ACK ends the flag (R4)
TagRecvAck(pkt) ==
    /\ pkt \in air /\ pkt.t = "ack" /\ pkt.n = nrep /\ tphase = "listen"
    /\ air' = air \ {pkt}
    /\ pack' = IF lsca THEN FALSE ELSE pack
    /\ left' = IF lsca THEN 0 ELSE left
    /\ UNCHANGED <<tn, nrep, tphase, last, lsca, answered, slotUsed, reboots, consoleUsed, rep>>
    /\ UNCHANGED <<relayVars, appVars, bridgeVars, ghostVars>>

\* the listen window ends (go_to_sleep). With good channels it ends only after every bridge heard the
\* report, got the entries and finished its send, and the app's ACK arrived.
TagSleep ==
    /\ tphase = "listen"
    /\ good =>
        /\ \A b \in Bridges : hd[b] = nrep /\ dl[b].ph = "idle" /\ (fb[b].c = None \/ fb[b].n # nrep)
        /\ \A b \in Bridges, c \in Cmds : ~EntryDue(b, c)
        /\ \A p \in air : p.n # nrep \/ p.t = "tcmd"
        /\ nrep \in pubRep => \A a \in Apps : lastN[a] >= nrep
    /\ NotesTimely
    /\ tphase' = "sleep" /\ answered' = FALSE
    /\ UNCHANGED <<tn, nrep, last, pack, left, lsca, slotUsed, reboots, consoleUsed>>
    /\ UNCHANGED <<radioVars, relayVars, appVars, bridgeVars, ghostVars>>

\* a listening slot of the grid anchored at nrep opens / closes (IDLE checks, PROTOCOL.md 2.6)
TagSlot ==
    /\ Timed /\ tphase = "sleep" /\ ~slotUsed /\ nrep > 0
    /\ tphase' = "slot" /\ slotUsed' = TRUE
    /\ UNCHANGED <<tn, nrep, last, pack, left, lsca, answered, reboots, consoleUsed>>
    /\ UNCHANGED <<radioVars, relayVars, appVars, bridgeVars, ghostVars>>

TagSlotEnd ==
    /\ tphase = "slot"
    /\ good => \A p \in air : ~(p.t = "tcmd" /\ p.n = nrep)
    /\ tphase' = "sleep"
    /\ UNCHANGED <<tn, nrep, last, pack, left, lsca, answered, slotUsed, reboots, consoleUsed>>
    /\ UNCHANGED <<radioVars, relayVars, appVars, bridgeVars, ghostVars>>

\* reboot: the pair is persisted, pending_ack and the window are not; the counter jumps ahead
TagReboot ==
    /\ ~good /\ reboots < MaxReboot
    /\ reboots' = reboots + 1
    /\ pack' = FALSE /\ left' = 0 /\ lsca' = FALSE /\ answered' = FALSE
    /\ tphase' = "sleep" /\ slotUsed' = TRUE
    /\ tn' = Min2(tn + 1, MaxN + 1)
    /\ UNCHANGED <<nrep, last, consoleUsed>>
    /\ UNCHANGED <<radioVars, relayVars, appVars, bridgeVars, ghostVars>>

\* USB console `track': 0.12.0 runs the opcode and leaves the pair and CMD_ACK alone (exec_command);
\* 0.11.x ran apply_command with seq 0, which overwrote the pair, then cleared pending_ack
TagConsole ==
    /\ ConsoleTrack /\ ~consoleUsed /\ ~good
    /\ consoleUsed' = TRUE
    /\ IF OldTag THEN last' = None /\ pack' = FALSE /\ left' = 0 ELSE UNCHANGED <<last, pack, left>>
    /\ execLog' = Append(execLog, Console)
    /\ UNCHANGED <<tn, nrep, tphase, lsca, answered, slotUsed, reboots>>
    /\ UNCHANGED <<radioVars, relayVars, appVars, bridgeVars>>
    /\ UNCHANGED <<execEnded, execSup, supd, txBy, txNW, txCN, everDel, gsent, cmdTxAfterDel, fbAfterDel, noWait>>

-----------------------------------------------------------------------------
(* The apps                                                                *)

\* the tag's cmd_seq in the newest report the app has, and the app's own last number
TagNum(a) == IF lastN[a] = 0 THEN 0 ELSE NumOf(rep[lastN[a]].seq)
Own(a) == MaxSet({num[x] : x \in {y \in Cmds : by[y] = a}})

\* queue a new command: its number is one after the newer of the tag's and the app's own (pickSeq,
\* nextSeq), its untimed entries cover lastN+1 .. lastN+Ahead (lateToo: also a late entry for lastN).
\* An older pending one is replaced and its entries deleted (the web app up to 0.6.4 left them).
\* d: the deletion reaches the relays.
AppQueue(a, c, lateToo, d) ==
    /\ by[c] = None
    /\ lateToo => lastN[a] >= 1
    /\ ~d => (LossyDelPub /\ ~good /\ pend[a] # None /\ a \notin NoReplaceDelete)
    /\ by' = [by EXCEPT ![c] = a]
    /\ num' = [num EXCEPT ![c] = Max2(TagNum(a), Own(a)) + 1]
    /\ qlog' = Append(qlog, c)
    /\ pend' = [pend EXCEPT ![a] = [c |-> c, qn |-> lastN[a], sent |-> FALSE, qt |-> tn, rq |-> FALSE]]
    /\ entHi' = [entHi EXCEPT ![c] = Min2(lastN[a] + Ahead, MaxN)]
    /\ entLo' = [entLo EXCEPT ![c] = IF lateToo THEN lastN[a] ELSE lastN[a] + 1]
    /\ IF pend[a] # None
       THEN /\ ended' = [ended EXCEPT ![a] = @ \cup {pend[a].c}]
            /\ delRelay' = IF a \notin NoReplaceDelete /\ d THEN delRelay \cup {pend[a].c} ELSE delRelay
       ELSE UNCHANGED <<ended, delRelay>>
    /\ UNCHANGED <<lastN, conf, told, pubRep, claims, notes, doneClaims>>
    /\ UNCHANGED <<tagVars, radioVars, bridgeVars, ghostVars>>

\* The newest report on the relays arrives, together with the published ones the app missed (it reads
\* them in counter order); it may send its ACK for the newest. For the pending command (decide,
\* QuietPlan.kt, cmdorder.js), at the first report above queuedAtN that says anything about it:
\*   confirmed  : the report shows its pair, CMD_ACK or not;
\*   superseded : the report shows the same or a newer number with another pair. The entries are
\*                deleted and, once, the command is queued again with the next number (c2).
\* OldApp: confirmed needs CMD_ACK too, and there is no "superseded".
\* An ended command whose pair a report shows is reported as carried out (ranAfterEnd).
AppSeeReport(a, n, doAck, d, c2) ==
    LET p == pend[a]
        M == {m \in pubRep : lastN[a] < m /\ m <= n}
        D == IF p = None THEN {}
             ELSE IF a \in OldApp
             THEN {m \in M : m > p.qn /\ rep[m].ack /\ rep[m].seq = p.c}
             ELSE {m \in M : m > p.qn /\ rep[m].seq # None
                             /\ (rep[m].seq = p.c \/ num[rep[m].seq] >= num[p.c])}
        hit == D # {}
        cf == hit /\ rep[MinSet(D)].seq = p.c
        sp == hit /\ ~cf
        free == {x \in Cmds : by[x] = None}
        rq == sp /\ Requeue /\ ~p.rq /\ free # {}
        ended1 == IF sp THEN ended[a] \cup {p.c} ELSE ended[a]
        shown == {rep[m].seq : m \in M}
    IN
    /\ n = MaxSet(pubRep) /\ n > lastN[a]
    /\ IF rq THEN c2 \in free ELSE c2 = None
    /\ ~d => (LossyDelPub /\ ~good /\ hit)
    /\ doAck => AppAcks
    /\ lastN' = [lastN EXCEPT ![a] = n]
    /\ conf' = IF cf THEN [conf EXCEPT ![a] = @ \cup {p.c}] ELSE conf
    /\ ended' = [ended EXCEPT ![a] = ended1]
    /\ told' = IF a \in OldApp THEN told ELSE [told EXCEPT ![a] = @ \cup (ended1 \cap shown)]
    /\ supd' = IF sp THEN supd \cup {p.c} ELSE supd
    /\ delRelay' = IF hit /\ d THEN delRelay \cup {p.c} ELSE delRelay
    /\ pend' = IF rq THEN [pend EXCEPT ![a] = [c |-> c2, qn |-> n, sent |-> FALSE, qt |-> tn, rq |-> TRUE]]
               ELSE IF hit THEN [pend EXCEPT ![a] = None]
               ELSE pend
    /\ by' = IF rq THEN [by EXCEPT ![c2] = a] ELSE by
    /\ num' = IF rq THEN [num EXCEPT ![c2] = Max2(NumOf(rep[n].seq), Own(a)) + 1] ELSE num
    /\ qlog' = IF rq THEN Append(qlog, c2) ELSE qlog
    /\ entLo' = IF rq THEN [entLo EXCEPT ![c2] = n + 1] ELSE entLo
    /\ entHi' = IF rq THEN [entHi EXCEPT ![c2] = Min2(n + Ahead, MaxN)]
                ELSE IF p # None /\ ~hit   \* still waiting: entries for the next counters (publishMailbox)
                THEN [entHi EXCEPT ![p.c] = Max2(@, Min2(n + Ahead, MaxN))]
                ELSE entHi
    /\ air' = IF doAck THEN OnAirNow(air \cup {[t |-> "ack", c |-> None, n |-> n]}) ELSE air
    /\ UNCHANGED <<rep, pubRep, claims, notes, doneClaims>>
    /\ UNCHANGED <<tagVars, bridgeVars>>
    /\ UNCHANGED <<execLog, execEnded, execSup, txBy, txNW, txCN, everDel, gsent, cmdTxAfterDel, fbAfterDel, noWait>>

\* "sent": a "command sent" note that names one of the pending command's entries (onCmdNote). OldApp:
\* a claim with a y of one of its entries, which names the report and not the entry.
AppSeeSent(a) ==
    /\ pend[a] # None /\ ~pend[a].sent
    /\ IF a \in OldApp
       THEN \E cl \in claims : entLo[pend[a].c] # 0 /\ entLo[pend[a].c] <= cl.n /\ cl.n <= entHi[pend[a].c]
       ELSE \E nt \in notes : nt.c = pend[a].c
    /\ pend' = [pend EXCEPT ![a].sent = TRUE]
    /\ UNCHANGED <<lastN, conf, ended, told, by, num, qlog>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, bridgeVars, ghostVars>>

\* the owner cancels, or the command's lifetime runs out
AppEnd(a, d) ==
    /\ pend[a] # None
    /\ ~d => (LossyDelPub /\ ~good)
    /\ ended' = [ended EXCEPT ![a] = @ \cup {pend[a].c}]
    /\ delRelay' = IF d THEN delRelay \cup {pend[a].c} ELSE delRelay
    /\ pend' = [pend EXCEPT ![a] = None]
    /\ UNCHANGED <<lastN, conf, told, by, num, qlog, pubRep, entLo, entHi, claims, notes, doneClaims>>
    /\ UNCHANGED <<tagVars, radioVars, bridgeVars, ghostVars>>

-----------------------------------------------------------------------------
(* The bridges                                                             *)

\* answer_wait_s: the group's command already went out for another report, so this report may
\* be the tag's answer; the send waits for the owner's deletion (PROTOCOL.md 4.3, "The tag's answer")
WonPh(b, c, n) == IF ref[b][c] \ {n} # {} THEN "wait" ELSE "won"
\* a send of the group becomes known (the restart mark is only for "no send known")
AddRef(S, n) == (S \ {RestartRef}) \cup {n}

\* delivery of c for report n starts: the claim goes out (or straight on for a bridge without claims).
\* old: a note for this entry was there before the round began; the takeover does not count it.
StartDl(b, c, n) ==
    LET old == \E nt \in notes : nt.c = c /\ nt.n = n /\ nt.b # b /\ nt.f = "1" IN
    /\ dn' = IF b \in OldBridge THEN [dn EXCEPT ![b] = n] ELSE dn   \* answered before the send (B7)
    /\ IF Claims(b)
       THEN /\ dl' = [dl EXCEPT ![b] = [ph |-> "claim", c |-> c, n |-> n, old |-> old]]
            /\ claims' = claims \cup {[b |-> b, n |-> n]}
       ELSE /\ dl' = [dl EXCEPT ![b] = [ph |-> WonPh(b, c, n), c |-> c, n |-> n, old |-> old]]
            /\ UNCHANGED claims

\* an entry of c (or more of them) arrives. With the deletion check on, the relays are asked for its
\* deletion first. late: the report it answers was heard already and is fresh enough (late_max_s), so
\* the key's entry for that report goes out at once (PROTOCOL.md 4.2).
BridgeRecvEntry(b, c, late) ==
    LET hit == CheckArr(b) /\ c \in delRelay
        ord == IF b \in OldBridge /\ c \notin Range(order[b]) THEN Append(order[b], c) ELSE order[b]
        x == PickOf(b, {y \in Cmds : y = c \/ Covers(b, y, hd[b])}, ord)
        start == late /\ ~hit /\ hd[b] >= 1 /\ dn[b] < hd[b] /\ dl[b].ph = "idle"
                 /\ entLo[c] <= hd[b] /\ hd[b] <= entHi[c]
        found == start /\ DelFound(b, x)
        gone == IF hit THEN {c} ELSE IF found THEN {x} ELSE {}
    IN
    /\ EntryDue(b, c)
    /\ (good \/ SyncRounds) => late
    /\ bhi' = [bhi EXCEPT ![b][c] = entHi[c]]
    /\ order' = [order EXCEPT ![b] = ord]
    /\ bst' = [bst EXCEPT ![b] = [y \in Cmds |-> IF y \in gone THEN "deleted" ELSE IF y = c THEN "stored" ELSE @[y]]]
    /\ delSeen' = [delSeen EXCEPT ![b] = @ \cup gone]
    /\ everDel' = [everDel EXCEPT ![b] = @ \cup gone]
    /\ fb' = IF fb[b].c \in gone THEN [fb EXCEPT ![b] = NoFb] ELSE fb   \* the check goes through the deletion handler
    /\ IF start /\ ~found THEN StartDl(b, x, hd[b]) ELSE UNCHANGED <<dn, dl, claims>>
    /\ UNCHANGED <<hd, ref, sref, tsent, gdone, loaded, crashes>>
    /\ UNCHANGED <<pubRep, entLo, entHi, delRelay, notes, doneClaims>>
    /\ UNCHANGED <<tagVars, radioVars, appVars>>
    /\ UNCHANGED <<execLog, execEnded, execSup, supd, txBy, txNW, txCN, gsent, cmdTxAfterDel, fbAfterDel, noWait>>

\* NIP-09 deletion of c's entries from the subscription (lt2svc._on_deletion, Bridge.onDeletion,
\* handleRelayDelete5). It also ends an armed fallback of the command (F5).
BridgeRecvDel(b, c) ==
    /\ DelDue(b, c)
    /\ delSeen' = [delSeen EXCEPT ![b] = @ \cup {c}]
    /\ everDel' = [everDel EXCEPT ![b] = @ \cup {c}]
    /\ bst' = [bst EXCEPT ![b][c] =
                 IF @ = "stored" THEN (IF DelMemory(b) THEN "deleted" ELSE "dropped")
                 ELSE IF @ = "none" /\ DelMemory(b) THEN "deleted"
                 ELSE @]
    /\ fb' = IF b \notin OldBridge /\ fb[b].c = c THEN [fb EXCEPT ![b] = NoFb] ELSE fb
    /\ UNCHANGED <<bhi, order, hd, dn, dl, ref, sref, tsent, gdone, loaded, crashes>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, appVars>>
    /\ UNCHANGED <<execLog, execEnded, execSup, supd, txBy, txNW, txCN, gsent, cmdTxAfterDel, fbAfterDel, noWait>>

\* after a start: the deletions of the last 48 h, from every relay, to EOSE (_load_deletions)
BridgeLoadDel(b) ==
    /\ ~loaded[b]
    /\ loaded' = [loaded EXCEPT ![b] = TRUE]
    /\ delSeen' = [delSeen EXCEPT ![b] = @ \cup delRelay]
    /\ everDel' = [everDel EXCEPT ![b] = @ \cup delRelay]
    /\ bst' = [bst EXCEPT ![b] = [y \in Cmds |-> IF y \in delRelay /\ @[y] \in {"none", "stored"}
                                               THEN "deleted" ELSE @[y]]]
    /\ fb' = IF fb[b].c \in delRelay THEN [fb EXCEPT ![b] = NoFb] ELSE fb
    /\ UNCHANGED <<bhi, order, hd, dn, dl, ref, sref, tsent, gdone, crashes>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, appVars>>
    /\ UNCHANGED <<execLog, execEnded, execSup, supd, txBy, txNW, txCN, gsent, cmdTxAfterDel, fbAfterDel, noWait>>

\* first live hearing of report nrep: publish it, see whether it answers a send (fallback, group
\* done), and start the delivery of the key's entry for it, unless the report already counts as
\* answered (a rival's note came first) or the deletion check finds the entry deleted.
BridgeHear(b, pub) ==
    LET n == nrep
        c == Pick(b, n)
        go == c # None /\ dn[b] < n
        found == go /\ DelFound(b, c)
        ansFb == fb[b].c # None /\ fb[b].n # n /\ Covers(b, fb[b].c, n)
        closing == {g \in Cmds : sref[b][g] \notin {0, n} /\ Covers(b, g, n) /\ g \notin gdone[b]}
    IN
    /\ tphase = "listen" /\ hd[b] < n
    /\ ~pub => (~good /\ RamOnly(b))        \* no durable uplink: the report event may be lost
    /\ hd' = [hd EXCEPT ![b] = n]
    /\ pubRep' = IF pub THEN pubRep \cup {n} ELSE pubRep
    /\ fb' = IF ansFb \/ (found /\ fb[b].c = c) THEN [fb EXCEPT ![b] = NoFb] ELSE fb
    /\ gdone' = [gdone EXCEPT ![b] = @ \cup closing]
    /\ doneClaims' = doneClaims \cup {[c |-> g, n |-> n] : g \in closing}
    /\ IF ~go
       THEN /\ dl' = [dl EXCEPT ![b] = Idle]
            /\ UNCHANGED <<dn, claims, bst, delSeen, everDel>>
       ELSE IF found
       THEN /\ dl' = [dl EXCEPT ![b] = Idle]
            /\ bst' = [bst EXCEPT ![b][c] = "deleted"]
            /\ delSeen' = [delSeen EXCEPT ![b] = @ \cup {c}]
            /\ everDel' = [everDel EXCEPT ![b] = @ \cup {c}]
            /\ UNCHANGED <<dn, claims>>
       ELSE /\ StartDl(b, c, n)
            /\ UNCHANGED <<bst, delSeen, everDel>>
    /\ UNCHANGED <<bhi, order, ref, sref, tsent, loaded, crashes>>
    /\ UNCHANGED <<entLo, entHi, delRelay, notes>>
    /\ UNCHANGED <<tagVars, radioVars, appVars>>
    /\ UNCHANGED <<execLog, execEnded, execSup, supd, txBy, txNW, txCN, gsent, cmdTxAfterDel, fbAfterDel, noWait>>

\* The claim round ends (1.5 s). Place 0 sends; place 1 becomes the runner-up; the rest do nothing.
\* OldBridge: every loser notes "the winner sends it" (cmd_refs) and stops (B4).
\* Idealised timing (good, SyncRounds): the round ends only after every bridge heard the report and
\* got the command's entries, so every claim that will come is there.
BridgeDecide(b) ==
    LET n == dl[b].n
        c == dl[b].c
        better == Cardinality({r \in Bridges : r < b /\ [b |-> r, n |-> n] \in claims})
        places == IF LossyClaims /\ ~good THEN 0..better ELSE {better}
    IN
    /\ dl[b].ph = "claim"
    /\ ((good \/ SyncRounds) /\ tphase = "listen" /\ nrep = n) =>
            \A r \in Bridges : hd[r] >= n /\ ~EntryDue(r, c)
    /\ SyncRounds => \A r \in Bridges : hd[r] >= n => ~EntryDue(r, c)   \* a late entry reaches all at once
    /\ \E pl \in places :
        IF pl = 0
        THEN dl' = [dl EXCEPT ![b].ph = WonPh(b, c, n)] /\ UNCHANGED ref
        ELSE IF pl = 1 /\ b \notin OldBridge
        THEN dl' = [dl EXCEPT ![b].ph = "runner"] /\ UNCHANGED ref
        ELSE /\ dl' = [dl EXCEPT ![b] = Idle]
             /\ ref' = IF b \in OldBridge THEN [ref EXCEPT ![b][c] = AddRef(@, n)] ELSE ref
    /\ UNCHANGED <<bst, bhi, order, hd, dn, sref, tsent, fb, gdone, delSeen, loaded, crashes>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, appVars, ghostVars>>

\* cmd_takeover_s (4 s) after the round: no counting note for this entry since the round began, the
\* entry is still there and the report is at most late_max_s old: the runner-up goes on to send
\* (through the answer wait, if it applies). The code does not look at whether the winner is itself
\* in its answer wait (8 s after the report), so then both send.
\* Idealised timing (good, SyncRounds): the 4 s are over only after a winner that sends at once has sent.
BridgeTakeover(b) ==
    LET n == dl[b].n
        c == dl[b].c
        noted == ~dl[b].old /\ \E nt \in notes : nt.c = c /\ nt.n = n /\ nt.b # b /\ nt.f = "1"
    IN
    /\ dl[b].ph = "runner"
    /\ (good \/ SyncRounds) => \A r \in Bridges : r < b => ~(dl[r].n = n /\ dl[r].ph \in {"claim", "won"})
    /\ \/ /\ noted \/ bst[b][c] # "stored"
          /\ dl' = [dl EXCEPT ![b] = Idle]
          \* the note it got did what _on_cmd_note does: the report is answered, the group went out
          /\ dn' = IF noted /\ bst[b][c] = "stored" THEN [dn EXCEPT ![b] = Max2(@, n)] ELSE dn
          /\ ref' = IF noted /\ bst[b][c] = "stored" THEN [ref EXCEPT ![b][c] = AddRef(@, n)] ELSE ref
       \/ /\ ~noted \/ (LossyNotes /\ ~good)
          /\ bst[b][c] = "stored"
          /\ dl' = [dl EXCEPT ![b].ph = WonPh(b, c, n)]
          /\ UNCHANGED <<dn, ref>>
       \/ /\ ~good /\ ~SyncRounds          \* the report is older than late_max_s by now
          /\ dl' = [dl EXCEPT ![b] = Idle]
          /\ UNCHANGED <<dn, ref>>
    /\ UNCHANGED <<bst, bhi, order, hd, sref, tsent, fb, gdone, delSeen, loaded, crashes>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, appVars, ghostVars>>

\* a rival's "command sent" note for an entry this bridge holds (_on_cmd_note). "1": the report counts
\* as answered for the key and the group's command went out for it (a timed entry's note names its
\* `via' and sets only the latter). "2": the fallback flood went out, an own armed one is dropped;
\* since F10 it counts as a send of the group too.
BridgeRecvNote(b, nt) ==
    /\ nt \in notes /\ NoteDue(b, nt)
    /\ IF nt.f = "1"
       THEN /\ ref' = [ref EXCEPT ![b][nt.c] = AddRef(@, nt.n)]
            /\ dn' = IF nt.tm THEN dn ELSE [dn EXCEPT ![b] = Max2(@, nt.n)]
            /\ UNCHANGED fb
       ELSE /\ fb' = IF fb[b] = [c |-> nt.c, n |-> nt.n] THEN [fb EXCEPT ![b] = NoFb] ELSE fb
            /\ ref' = IF AnyTxSetsRefs THEN [ref EXCEPT ![b][nt.c] = AddRef(@, nt.n)] ELSE ref
            /\ UNCHANGED dn
    /\ UNCHANGED <<bst, bhi, order, hd, dl, sref, tsent, gdone, delSeen, loaded, crashes>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, appVars, ghostVars>>

\* the send itself, after the claim round and the answer wait. ok: the radio took the frame; only then
\* the report counts as answered, the refs are set and the note goes out. arm: the plan has a fallback.
BridgeSend(b, ok, arm) ==
    LET n == dl[b].n
        c == dl[b].c
        waited == dl[b].ph = "wait"
    IN
    /\ dl[b].ph \in {"won", "wait"}
    /\ (waited /\ good /\ n \in pubRep) =>
            /\ \A a \in Apps : lastN[a] >= n
            /\ \A g \in delRelay : g \in delSeen[b]
    /\ ~ok => (RadioFails /\ ~good)
    /\ arm = Fallbacks
    /\ dl' = [dl EXCEPT ![b] = Idle]
    /\ IF bst[b][c] # "stored"
       THEN \* deleted while it waited for the claim round or the answer: nothing goes out
            UNCHANGED <<air, notes, ref, sref, dn, fb, txBy, txNW, txCN, gsent, cmdTxAfterDel, noWait>>
       ELSE IF ok
       THEN /\ air' = OnAirNow(air \cup {[t |-> "cmd", c |-> c, n |-> n]})
            /\ notes' = IF Notes(b) THEN notes \cup {[c |-> c, n |-> n, b |-> b, f |-> "1", tm |-> FALSE]} ELSE notes
            /\ ref' = [ref EXCEPT ![b][c] = AddRef(@, n)]
            /\ sref' = [sref EXCEPT ![b][c] = n]
            /\ dn' = [dn EXCEPT ![b] = Max2(@, n)]
            /\ fb' = IF arm THEN [fb EXCEPT ![b] = [c |-> c, n |-> n]] ELSE fb
            /\ txBy' = [txBy EXCEPT ![n] = @ \cup {b}]
            /\ txNW' = IF waited THEN txNW ELSE [txNW EXCEPT ![n] = @ \cup {b}]
            /\ txCN' = txCN \cup {[c |-> c, n |-> n]}
            /\ gsent' = [gsent EXCEPT ![b][c] = n]
            /\ cmdTxAfterDel' = (cmdTxAfterDel \/ c \in everDel[b])
            /\ noWait' = (noWait \/ (~waited /\ gsent[b][c] \notin {0, n}))
       ELSE IF SentAtEnq(b)
       THEN /\ ref' = [ref EXCEPT ![b][c] = AddRef(@, n)]
            /\ sref' = [sref EXCEPT ![b][c] = n]
            /\ dn' = [dn EXCEPT ![b] = Max2(@, n)]
            /\ fb' = IF arm THEN [fb EXCEPT ![b] = [c |-> c, n |-> n]] ELSE fb
            /\ UNCHANGED <<air, notes, txBy, txNW, txCN, gsent, cmdTxAfterDel, noWait>>
       ELSE \* the radio refused the frame: the report stays open for the key
            UNCHANGED <<air, notes, ref, sref, dn, fb, txBy, txNW, txCN, gsent, cmdTxAfterDel, noWait>>
    /\ UNCHANGED <<bst, bhi, order, hd, tsent, gdone, delSeen, loaded, crashes>>
    /\ UNCHANGED <<rep, pubRep, entLo, entHi, delRelay, claims, doneClaims>>
    /\ UNCHANGED <<tagVars, appVars, execLog, execEnded, execSup, supd, everDel, fbAfterDel>>

\* 12 s without an answer: the same Pc once more as a flood (data type 0xFF6C), with a "2" note
BridgeFallback(b) ==
    /\ fb[b].c # None
    /\ air' = OnAirNow(air \cup {[t |-> "cmd", c |-> fb[b].c, n |-> fb[b].n]})
    /\ notes' = IF Notes(b) THEN notes \cup {[c |-> fb[b].c, n |-> fb[b].n, b |-> b, f |-> "2", tm |-> FALSE]}
                ELSE notes
    /\ fbAfterDel' = (fbAfterDel \/ fb[b].c \in everDel[b])
    /\ txCN' = txCN \cup {[c |-> fb[b].c, n |-> fb[b].n]}
    /\ fb' = [fb EXCEPT ![b] = NoFb]
    /\ UNCHANGED <<bst, bhi, order, hd, dn, dl, ref, sref, tsent, gdone, delSeen, loaded, crashes>>
    /\ UNCHANGED <<rep, pubRep, entLo, entHi, delRelay, claims, doneClaims>>
    /\ UNCHANGED <<tagVars, appVars>>
    /\ UNCHANGED <<execLog, execEnded, execSup, supd, txBy, txNW, everDel, gsent, cmdTxAfterDel, noWait>>

\* a kind 4243 copy of the tag's answer (a later report of the group) reaches the bridge from a relay
\* before its own radio hears it: the armed fallback is cancelled (F5; Python and Android bridges)
BridgeRelayAnswer(b) ==
    /\ RelayAnswer(b) /\ fb[b].c # None
    /\ \E m \in pubRep : m > fb[b].n /\ m > hd[b] /\ entLo[fb[b].c] <= m /\ m <= bhi[b][fb[b].c]
    /\ fb' = [fb EXCEPT ![b] = NoFb]
    /\ UNCHANGED <<bst, bhi, order, hd, dn, dl, ref, sref, tsent, gdone, delSeen, loaded, crashes>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, appVars, ghostVars>>

\* a timed entry of c for a slot of the grid anchored at report n = hd[b] falls due. Its note names
\* `via'. The sender's own cmd_refs are set with AnyTxSetsRefs (F10; before it only at the receivers
\* of the note).
BridgeTimedSend(b, c) ==
    LET n == hd[b] IN
    /\ Timed /\ bst[b][c] = "stored" /\ c \notin gdone[b]
    /\ n >= 1 /\ tsent[b][c] < n /\ entLo[c] # 0 /\ entLo[c] <= n + 1 /\ n <= bhi[b][c]
    /\ IF DelFound(b, c)
       THEN /\ bst' = [bst EXCEPT ![b][c] = "deleted"]
            /\ delSeen' = [delSeen EXCEPT ![b] = @ \cup {c}]
            /\ everDel' = [everDel EXCEPT ![b] = @ \cup {c}]
            /\ fb' = IF fb[b].c = c THEN [fb EXCEPT ![b] = NoFb] ELSE fb
            /\ UNCHANGED <<air, notes, tsent, sref, ref, gsent, txCN, cmdTxAfterDel>>
       ELSE /\ air' = OnAirNow(air \cup {[t |-> "tcmd", c |-> c, n |-> n]})
            /\ notes' = IF Notes(b) THEN notes \cup {[c |-> c, n |-> n, b |-> b, f |-> "1", tm |-> TRUE]} ELSE notes
            /\ tsent' = [tsent EXCEPT ![b][c] = n]
            /\ sref' = [sref EXCEPT ![b][c] = n]
            /\ ref' = IF AnyTxSetsRefs THEN [ref EXCEPT ![b][c] = AddRef(@, n)] ELSE ref
            /\ gsent' = [gsent EXCEPT ![b][c] = n]
            /\ txCN' = txCN \cup {[c |-> c, n |-> n]}
            /\ cmdTxAfterDel' = (cmdTxAfterDel \/ c \in everDel[b])
            /\ UNCHANGED <<bst, delSeen, everDel, fb>>
    /\ UNCHANGED <<bhi, order, hd, dn, dl, gdone, loaded, crashes>>
    /\ UNCHANGED <<rep, pubRep, entLo, entHi, delRelay, claims, doneClaims>>
    /\ UNCHANGED <<tagVars, appVars>>
    /\ UNCHANGED <<execLog, execEnded, execSup, supd, txBy, txNW, fbAfterDel, noWait>>

\* a done claim of another bridge: own evidence of the report; before F11 also an own send
BridgeRecvDone(b, dc) ==
    /\ dc \in doneClaims /\ dc.c \notin gdone[b]
    /\ hd[b] >= dc.n /\ Covers(b, dc.c, dc.n)
    /\ DoneNeedsOwnSend => sref[b][dc.c] # 0
    /\ gdone' = [gdone EXCEPT ![b] = @ \cup {dc.c}]
    /\ fb' = IF fb[b].c = dc.c THEN [fb EXCEPT ![b] = NoFb] ELSE fb
    /\ UNCHANGED <<bst, bhi, order, hd, dn, dl, ref, sref, tsent, delSeen, loaded, crashes>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, appVars, ghostVars>>

\* restart. cmd_refs, send_refs, fallbacks, the delivery under way and "deletions read" are RAM
\* everywhere; a RamOnly bridge also loses its mailbox, its deletion memory, its done groups and its
\* dedup ring. AnyTxSetsRefs (F10): an entry made before the start waits answer_wait_s until a send of
\* its group is known (_answer_wait: no refs and created_at < started_at).
BridgeCrash(b) ==
    /\ ~good /\ crashes < MaxCrash
    /\ crashes' = crashes + 1
    /\ dl' = [dl EXCEPT ![b] = Idle]
    /\ fb' = [fb EXCEPT ![b] = NoFb]
    /\ ref' = [ref EXCEPT ![b] = [c \in Cmds |-> IF AnyTxSetsRefs /\ by[c] # None THEN {RestartRef} ELSE {}]]
    /\ sref' = [sref EXCEPT ![b] = [c \in Cmds |-> 0]]
    /\ loaded' = [loaded EXCEPT ![b] = ~(Gate(b) /\ b \notin ZephCore)]
    /\ IF RamOnly(b)
       THEN /\ bst' = [bst EXCEPT ![b] = [c \in Cmds |-> "none"]]
            /\ bhi' = [bhi EXCEPT ![b] = [c \in Cmds |-> 0]]
            /\ order' = [order EXCEPT ![b] = <<>>]
            /\ tsent' = [tsent EXCEPT ![b] = [c \in Cmds |-> 0]]
            /\ gdone' = [gdone EXCEPT ![b] = {}]
            /\ delSeen' = [delSeen EXCEPT ![b] = {}]
            /\ hd' = [hd EXCEPT ![b] = 0]
            /\ dn' = [dn EXCEPT ![b] = 0]
       ELSE UNCHANGED <<bst, bhi, order, tsent, gdone, delSeen, hd, dn>>
    /\ UNCHANGED <<tagVars, radioVars, relayVars, appVars, ghostVars>>

-----------------------------------------------------------------------------
\* what the protocol does by itself
SysNext ==
    \/ TagReport \/ TagSleep \/ TagSlot \/ TagSlotEnd
    \/ \E p \in air : TagRecvAck(p) \/ TagRecvCmd(p)
    \/ \E a \in Apps :
        \/ \E n \in pubRep, k \in BOOLEAN, d \in BOOLEAN, c2 \in Cmds \cup {None} : AppSeeReport(a, n, k, d, c2)
        \/ AppSeeSent(a)
    \/ \E b \in Bridges :
        \/ \E c \in Cmds : \/ \E l \in BOOLEAN : BridgeRecvEntry(b, c, l)
                           \/ BridgeRecvDel(b, c)
                           \/ BridgeTimedSend(b, c)
        \/ \E p \in BOOLEAN : BridgeHear(b, p)
        \/ BridgeDecide(b) \/ BridgeTakeover(b)
        \/ \E ok \in BOOLEAN, arm \in BOOLEAN : BridgeSend(b, ok, arm)
        \/ BridgeFallback(b) \/ BridgeRelayAnswer(b) \/ BridgeLoadDel(b)
        \/ \E nt \in notes : BridgeRecvNote(b, nt)
        \/ \E dc \in doneClaims : BridgeRecvDone(b, dc)

\* what the owner and the environment may do at any time
UserNext ==
    \/ TagReboot \/ TagConsole
    \/ \E a \in Apps :
        \/ \E c \in Cmds, l \in BOOLEAN, d \in BOOLEAN : AppQueue(a, c, l, d)
        \/ \E d \in BOOLEAN : AppEnd(a, d)
    \/ \E b \in Bridges : BridgeCrash(b)

Next == SysNext \/ UserNext

Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(SysNext)

-----------------------------------------------------------------------------
(* Invariants                                                              *)

TypeOK ==
    /\ tn \in 1..(MaxN + 1) /\ nrep \in 0..MaxN
    /\ tphase \in {"sleep", "listen", "slot"}
    /\ last \in Cmds \cup {None}
    /\ pack \in BOOLEAN /\ left \in 0..3 /\ lsca \in BOOLEAN /\ answered \in BOOLEAN
    /\ \A a \in Apps : pend[a] = None \/ (pend[a].c \in Cmds /\ pend[a].qn \in 0..MaxN /\ by[pend[a].c] = a)
    /\ \A c \in Cmds : num[c] \in 0..Cardinality(Cmds) /\ (num[c] = 0 <=> by[c] = None)
    /\ \A b \in Bridges : dl[b].ph \in {"idle", "claim", "runner", "won", "wait"}
    /\ \A b \in Bridges, c \in Cmds : bst[b][c] \in {"none", "stored", "deleted", "dropped"}

Executed == Range(execLog) \ {Console}

\* F1: the numbers of the executed commands are strictly increasing. So no command runs twice and
\* none runs after a newer one, whatever the relays, bridges and apps do.
ExecIncreasing ==
    \A i, j \in 1..Len(execLog) :
        (i < j /\ execLog[i] # Console /\ execLog[j] # Console) => num[execLog[i]] < num[execLog[j]]

\* the app never shows "confirmed" for a command the tag did not execute
ConfirmedWasExecuted == \A a \in Apps : conf[a] \subseteq Executed

\* F2: an app that has a report above queuedAtN showing its pending command's pair does not keep it
\* pending (CMD_ACK gone after 3 reports, cleared by another controller's ACK, or lost at a reboot)
PairConfirms ==
    \A a \in Apps : pend[a] # None =>
        ~\E m \in pubRep : pend[a].qn < m /\ m <= lastN[a] /\ rep[m].seq = pend[a].c

\* F2: an app whose newest report shows the same or a newer number with another pair has ended its
\* pending command as superseded
SupersededTold ==
    \A a \in Apps : (pend[a] # None /\ lastN[a] > pend[a].qn) =>
        LET s == rep[lastN[a]].seq IN s = None \/ s = pend[a].c \/ num[s] < num[pend[a].c]

\* a command an app ended as superseded never runs afterwards
SupersededNeverRuns == ~execSup

\* F7: a command the app ended and whose pair a report it has shows was reported as carried out
EndedExecTold ==
    \A a \in Apps : \A c \in ended[a] :
        (\E m \in pubRep : m <= lastN[a] /\ rep[m].seq = c) => c \in told[a]

\* F8: the app shows "sent" only for a command that went on air
SentMeansOnAir == \A a \in Apps : (pend[a] # None /\ pend[a].sent) => \E x \in txCN : x.c = pend[a].c

\* F8: a bridge that holds "the group's command went out for report n" is right about it
RefMeansOnAir ==
    \A b \in Bridges, c \in Cmds : \A r \in ref[b][c] \cap (1..MaxN) : [c |-> c, n |-> r] \in txCN

\* a bridge sends no command (untimed or timed) after the deletion reached it
NoCmdTxAfterDelete == ~cmdTxAfterDel

\* a bridge sends no fallback flood after the deletion reached it
NoFallbackAfterDelete == ~fbAfterDel

\* one transmission per report (informational: PROTOCOL.md 4.1 accepts a second one)
SingleTxPerReport == \A n \in 1..MaxN : Cardinality(txBy[n]) <= 1

\* the same, counting only sends that did not go through the answer wait
SingleTxPrompt == \A n \in 1..MaxN : Cardinality(txNW[n]) <= 1

\* winner and runner-up: at most two transmissions per report
TxBound == \A n \in 1..MaxN : Cardinality(txBy[n]) <= 2

\* a bridge that itself sent the group's command for another report waits answer_wait_s
AnswerWaitHonoured == ~noWait

\* with good channels, a command queued OrphanK good reports before the end is settled (confirmed,
\* superseded or ended). Counted from the first report sent after it was queued and after the
\* channels became good; one report more when its entries did not reach that report (the app was
\* behind the tag: it has to see one report before its entries cover the tag's counters).
Room(a) ==
    LET base == Max2(pend[a].qt, goodAt)
        k == IF pend[a].qn + Ahead < base THEN OrphanK + 1 ELSE OrphanK
    IN base + k <= MaxN + 1
NoOrphan == (good /\ ~ENABLED SysNext) => \A a \in Apps : pend[a] = None \/ ~Room(a)

\* the strengthened guards never block the tag before its last report
GoodNoDeadlock == (good /\ ~ENABLED SysNext) => tn > MaxN

\* a done claim closes the group at every bridge that heard the answering report and still holds
\* the group's entries (at once, or as soon as the claim is delivered)
DoneAgreement ==
    \A dc \in doneClaims, b \in Bridges :
        (hd[b] >= dc.n /\ Covers(b, dc.c, dc.n)) => (dc.c \in gdone[b] \/ ENABLED BridgeRecvDone(b, dc))

\* ---- probes: states in which two participants disagree, EXPECTED to be violated. The
\* counterexample is the shortest way into the disagreement (README, "Views that diverge").
\* the tag executes a command an app had cancelled, replaced or let expire (the deletion raced the report)
Probe_EndedNeverExecuted == ~execEnded
\* an app ended a command as superseded although the tag had executed it (its answer never reached the relays)
Probe_SupersededButRan == supd \cap Executed = {}
\* the tag executed the pending command and the app is up to date, yet it still waits (the model's last report)
Probe_TagRanAppPending ==
    ~\E a \in Apps : pend[a] # None /\ pend[a].c \in Executed /\ lastN[a] = nrep /\ tphase = "sleep"

-----------------------------------------------------------------------------
(* Liveness (FairSpec): the same as NoOrphan, as a leads-to.                *)
Live ==
    \A a \in Apps, c \in Cmds :
        (good /\ pend[a] # None /\ pend[a].c = c /\ Room(a)) ~> (pend[a] = None \/ pend[a].c # c)
=============================================================================
