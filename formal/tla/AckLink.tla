------------------------------- MODULE AckLink -------------------------------
(***************************************************************************)
(* LibreTag: the ACK and the link state (PROTOCOL.md 3.3, 3.4, 4.1         *)
(* "Routed-ACK claims", 4.3 "A bridge and ACK entries", SPEC.md 3.2).      *)
(*                                                                         *)
(* Tag: link NEAR / ROUTED / FAR and the path (lt_link.c, take_ack).       *)
(* Bridges: near ACK after a jitter, routed ACK after a 2 s claim round,   *)
(* runner-up takeover 3 s later without an "ack sent" note, path records   *)
(* that expire. App: its view of the link, from the copies it sees and the *)
(* notes it gets.                                                          *)
(*                                                                         *)
(* `reach' is the physical world (how each bridge and the tag hear each    *)
(* other right now); nobody reads it except the radio steps, where it      *)
(* decides what can be received. A bridge's own way of hearing a copy is   *)
(* its local observation and equals reach[b] during the window, because    *)
(* the world changes only between windows in this model.                   *)
(***************************************************************************)
EXTENDS Naturals, FiniteSets, TLC

CONSTANTS
    Bridges,        \* set of naturals; lower wins the ACK claim round
    MaxN,           \* reports 1..MaxN
    MaxMoves, MaxCrash, MaxExpire,
    LossyNotes,     \* an "ack sent" note may be lost (it is ephemeral)
    LateNotes,      \* a note may arrive after the runner-up's 3 s
    LossyClaims,    \* a bridge may miss a rival's ACK claim
    LinkBits,       \* the app takes the tag's own `link' bits of a report (byte 2 bits 4, 5) when it has no
                    \* note for that report (QuietPlan.link); FALSE: an app that only reads copies and notes
    SyncRounds,     \* idealised: a round is decided only after every bridge over hops has claimed
    StuckRouted     \* a deliberate fault, to see that RoutedEnds can fail: the tag keeps a dead path (FALSE)

VARIABLES
    reach, moves,
    \* ---- tag ----
    link, pathTo,           \* "NEAR" | "ROUTED" | "FAR"; the bridge the stored path leads to (0: none)
    tn, nrep, win,          \* next counter, last report, listen window open
    first, c11To,           \* first copy of this report ("h" | "c11" | "f"); where copy 11 was sent
    must, acked, flooded,   \* has to arrive; ACK taken ("none" | "routed" | "near"); a flood copy is out
    rlink,                  \* rlink[n]: the link state report n was sent in (its `link' bits)
    moved,                  \* the tag moved since its last report
    \* ---- bridges ----
    hn, hc,                 \* report whose copies are being heard, and which copies
    adone,                  \* copies of hn[b] an ACK entry was already handled for
    prec,                   \* a live path record for this tag (48 h from the last use)
    pipe,                   \* ACK under way: [st, n, j], st "idle" | "jit" | "claim" | "runner"
    crashes, expires,
    \* ---- channels ----
    pub,                    \* report copies on the relays: [n, j]
    ents,                   \* ACK entries of the app: [n, j, p]
    claimsA,                \* ACK claims: [b, n]
    notes,                  \* "ack sent" notes: [n, b, form]
    air,                    \* ACKs on air: [n, form, b]
    \* ---- app ----
    aN, aLink, aBridge, aNoteN, aSeen, made,
    \* ---- ghosts ----
    rtxF,                   \* rtxF[n]: bridges that sent a routed ACK for a flood copy of n
    ntx,                    \* ntx[n]: bridges that sent a near ACK for n
    applied,                \* applied[n]: ACKs the tag acted on in the window of n
    lostNotes

worldVars == <<reach, moves>>
tagVars == <<link, pathTo, tn, nrep, win, first, c11To, must, acked, flooded, moved, rlink>>
bridgeVars == <<hn, hc, adone, prec, pipe, crashes, expires>>
chanVars == <<pub, ents, claimsA, notes, air>>
appVars == <<aN, aLink, aBridge, aNoteN, aSeen, made>>
ghostVars == <<rtxF, ntx, applied, lostNotes>>
vars == <<worldVars, tagVars, bridgeVars, chanVars, appVars, ghostVars>>

IdlePipe == [st |-> "idle", n |-> 0, j |-> "h"]

Init ==
    /\ reach \in [Bridges -> {"direct", "hops", "none"}] /\ moves = 0
    /\ link = "FAR" /\ pathTo = 0 /\ tn = 1 /\ nrep = 0 /\ win = FALSE
    /\ first = "h" /\ c11To = 0 /\ must = FALSE /\ acked = "none" /\ flooded = FALSE /\ moved = FALSE
    /\ rlink = [n \in 1..MaxN |-> "FAR"]
    /\ hn = [b \in Bridges |-> 0] /\ hc = [b \in Bridges |-> {}] /\ adone = [b \in Bridges |-> {}]
    /\ prec = [b \in Bridges |-> FALSE] /\ pipe = [b \in Bridges |-> IdlePipe]
    /\ crashes = 0 /\ expires = 0
    /\ pub = {} /\ ents = {} /\ claimsA = {} /\ notes = {} /\ air = {}
    /\ aN = 0 /\ aLink = "FAR" /\ aBridge = 0 /\ aNoteN = 0 /\ aSeen = {} /\ made = {}
    /\ rtxF = [n \in 1..MaxN |-> {}] /\ ntx = [n \in 1..MaxN |-> {}]
    /\ applied = [n \in 1..MaxN |-> 0] /\ lostNotes = {}

-----------------------------------------------------------------------------
(* The world                                                               *)

\* the tag or a repeater moved: bridge b now hears the tag another way (between windows only)
EnvMove(b, r) ==
    /\ ~win /\ moves < MaxMoves /\ reach[b] # r
    /\ reach' = [reach EXCEPT ![b] = r] /\ moves' = moves + 1
    /\ moved' = TRUE
    /\ UNCHANGED <<link, pathTo, tn, nrep, win, first, c11To, must, acked, flooded, rlink>>
    /\ UNCHANGED <<bridgeVars, chanVars, appVars, ghostVars>>

\* the bridge's path record ran out (48 h without a use) while the tag still holds the path
EnvExpire(b) ==
    /\ ~win /\ prec[b] /\ expires < MaxExpire
    /\ prec' = [prec EXCEPT ![b] = FALSE] /\ expires' = expires + 1
    /\ UNCHANGED <<hn, hc, adone, pipe, crashes>>
    /\ UNCHANGED <<worldVars, tagVars, chanVars, appVars, ghostVars>>

-----------------------------------------------------------------------------
(* The tag                                                                 *)

\* m: this report has to arrive (hold ran out, heartbeat, event, TRACK). notice: a ROUTED tag with
\* a fix sees that it moved and forgets the path (lt_link_decide).
TagReport(m, notice) ==
    LET l1 == IF link = "ROUTED" /\ moved /\ notice THEN "FAR" ELSE link
        p1 == IF l1 = "ROUTED" THEN pathTo ELSE 0
        f == IF l1 = "NEAR" \/ ~m THEN "h" ELSE IF l1 = "ROUTED" THEN "c11" ELSE "f"
    IN
    /\ ~win /\ tn <= MaxN
    /\ link' = l1 /\ pathTo' = p1
    /\ first' = f /\ c11To' = (IF f = "c11" THEN p1 ELSE 0) /\ flooded' = (f = "f")
    /\ must' = m /\ acked' = "none" /\ win' = TRUE /\ moved' = FALSE
    /\ nrep' = tn /\ tn' = tn + 1
    /\ rlink' = [rlink EXCEPT ![tn] = l1]
    /\ UNCHANGED <<worldVars, bridgeVars, chanVars, appVars, ghostVars>>

\* 12 s (plus 1.5 s per hop) without an ACK for a report that has to arrive: FAR and a flood
\* (lt_link_on_unconfirmed, lt_link_on_flood_sent)
TagDecide ==
    /\ win /\ must /\ acked = "none" /\ ~flooded
    /\ IF StuckRouted THEN UNCHANGED <<link, pathTo>> ELSE link' = "FAR" /\ pathTo' = 0
    /\ flooded' = TRUE
    /\ UNCHANGED <<tn, nrep, win, first, c11To, must, acked, moved, rlink>>
    /\ UNCHANGED <<worldVars, bridgeVars, chanVars, appVars, ghostVars>>

\* take_ack + lt_link_on_ack. A near ACK arrives only from a bridge in direct range, a routed one
\* only along a path of repeaters. Rank: near > routed; an equal or lower rank changes nothing.
TagRecvAck(pkt) ==
    /\ win /\ pkt \in air /\ pkt.n = nrep
    /\ pkt.form = "near" => reach[pkt.b] = "direct"
    /\ pkt.form = "routed" => reach[pkt.b] = "hops"
    /\ air' = air \ {pkt}
    /\ IF pkt.form = "near" /\ acked # "near"
       THEN /\ link' = "NEAR" /\ pathTo' = 0 /\ acked' = "near"
            /\ applied' = [applied EXCEPT ![nrep] = @ + 1]
       ELSE IF pkt.form = "routed" /\ acked = "none"
       THEN /\ link' = "ROUTED" /\ pathTo' = pkt.b /\ acked' = "routed"
            /\ applied' = [applied EXCEPT ![nrep] = @ + 1]
       ELSE UNCHANGED <<link, pathTo, acked, applied>>
    /\ UNCHANGED <<tn, nrep, win, first, c11To, must, flooded, moved, rlink>>
    /\ UNCHANGED <<worldVars, bridgeVars, pub, ents, claimsA, notes, appVars, rtxF, ntx, lostNotes>>

TagSleep ==
    /\ win
    /\ (must /\ acked = "none") => flooded
    /\ win' = FALSE
    /\ UNCHANGED <<link, pathTo, tn, nrep, first, c11To, must, acked, flooded, moved, rlink>>
    /\ UNCHANGED <<worldVars, bridgeVars, chanVars, appVars, ghostVars>>

-----------------------------------------------------------------------------
(* The bridges                                                             *)

OnAir == {first} \cup (IF flooded THEN {"f"} ELSE {})

CanHear(b, j) ==
    \/ j = "h" /\ reach[b] = "direct"
    \/ j = "c11" /\ b = c11To /\ reach[b] = "hops"
    \/ j = "f" /\ reach[b] # "none"

\* the `link' bits of copy j of report n: a flood copy is always sent FAR (as the first copy of a FAR
\* tag, or after the tag gave up on its first copy)
CopyLink(n, j) == IF j = "f" THEN "FAR" ELSE rlink[n]

\* a copy of the current report is heard and published; a flood over repeaters leaves a path record
BridgeHear(b, j) ==
    /\ win /\ j \in OnAir /\ CanHear(b, j)
    /\ hn[b] # nrep \/ j \notin hc[b]
    /\ hn' = [hn EXCEPT ![b] = nrep]
    /\ hc' = [hc EXCEPT ![b] = (IF hn[b] = nrep THEN @ ELSE {}) \cup {j}]
    /\ adone' = [adone EXCEPT ![b] = IF hn[b] = nrep THEN @ ELSE {}]
    /\ prec' = [prec EXCEPT ![b] = @ \/ (j = "f" /\ reach[b] = "hops")]
    /\ pub' = pub \cup {[n |-> nrep, j |-> j, link |-> CopyLink(nrep, j)]}
    /\ UNCHANGED <<pipe, crashes, expires, ents, claimsA, notes, air>>
    /\ UNCHANGED <<worldVars, tagVars, appVars, ghostVars>>

RoutedTx(b, n, forFlood) ==
    /\ air' = air \cup {[n |-> n, form |-> "routed", b |-> b]}
    /\ notes' = notes \cup {[n |-> n, b |-> b, form |-> "routed"]}
    /\ rtxF' = IF forFlood THEN [rtxF EXCEPT ![n] = @ \cup {b}] ELSE rtxF

\* an ACK entry for a copy this bridge heard (quietmesh.plan, kind "ack")
BridgeAckStart(b, e) ==
    /\ e \in ents /\ hn[b] = e.n /\ e.j \in hc[b] /\ e.j \notin adone[b] /\ pipe[b].st = "idle"
    /\ adone' = [adone EXCEPT ![b] = @ \cup {e.j}]
    /\ IF e.j = "h" \/ (e.j = "f" /\ reach[b] = "direct")
       THEN \* near form, zero-hop, after a random 100 to 600 ms
            /\ pipe' = [pipe EXCEPT ![b] = [st |-> "jit", n |-> e.n, j |-> e.j]]
            /\ UNCHANGED <<claimsA, air, notes, rtxF>>
       ELSE IF e.j = "f"
       THEN \* routed form for a flood copy heard over repeaters: the 2 s claim round
            /\ pipe' = [pipe EXCEPT ![b] = [st |-> "claim", n |-> e.n, j |-> e.j]]
            /\ claimsA' = claimsA \cup {[b |-> b, n |-> e.n]}
            /\ UNCHANGED <<air, notes, rtxF>>
       ELSE \* copy 11: routed form along the stored path, only the bridge the entry names, no round
            /\ IF e.p = b /\ prec[b]
               THEN RoutedTx(b, e.n, FALSE)
               ELSE UNCHANGED <<air, notes, rtxF>>
            /\ UNCHANGED <<pipe, claimsA>>
    /\ UNCHANGED <<hn, hc, prec, crashes, expires, pub, ents>>
    /\ UNCHANGED <<worldVars, tagVars, appVars, ntx, applied, lostNotes>>

\* the near ACK goes out, unless the same Pa was heard on air meanwhile (skip)
BridgeNearSend(b, skip) ==
    LET n == pipe[b].n IN
    /\ pipe[b].st = "jit"
    /\ skip => (ntx[n] \ {b}) # {}
    /\ pipe' = [pipe EXCEPT ![b] = IdlePipe]
    /\ IF skip
       THEN UNCHANGED <<air, notes, ntx>>
       ELSE /\ air' = air \cup {[n |-> n, form |-> "near", b |-> b]}
            /\ notes' = notes \cup {[n |-> n, b |-> b, form |-> "near"]}
            /\ ntx' = [ntx EXCEPT ![n] = @ \cup {b}]
    /\ UNCHANGED <<hn, hc, adone, prec, crashes, expires, pub, ents, claimsA>>
    /\ UNCHANGED <<worldVars, tagVars, appVars, rtxF, applied, lostNotes>>

NoteVisible(b, n) == \E nt \in notes : nt.n = n /\ nt.form = "routed" /\ nt.b # b
Better(b, n) == {r \in Bridges : r < b /\ [b |-> r, n |-> n] \in claimsA}

\* the claim round ends: the winner sends, place 1 becomes the runner-up, the rest do nothing
BridgeAckDecide(b) ==
    LET n == pipe[b].n IN
    /\ pipe[b].st = "claim"
    /\ SyncRounds => \A r \in Bridges : reach[r] = "hops" => [b |-> r, n |-> n] \in claimsA
    /\ \/ /\ NoteVisible(b, n)
          /\ pipe' = [pipe EXCEPT ![b] = IdlePipe]
          /\ UNCHANGED <<air, notes, rtxF>>
       \/ /\ Better(b, n) = {} \/ LossyClaims
          /\ ~NoteVisible(b, n) \/ LateNotes     \* a note seen in the round stops the send
          /\ RoutedTx(b, n, TRUE)
          /\ pipe' = [pipe EXCEPT ![b] = IdlePipe]
       \/ /\ Cardinality(Better(b, n)) = 1
          /\ pipe' = [pipe EXCEPT ![b].st = "runner"]
          /\ UNCHANGED <<air, notes, rtxF>>
       \/ /\ Cardinality(Better(b, n)) >= 2
          /\ pipe' = [pipe EXCEPT ![b] = IdlePipe]
          /\ UNCHANGED <<air, notes, rtxF>>
    /\ UNCHANGED <<hn, hc, adone, prec, crashes, expires, pub, ents, claimsA>>
    /\ UNCHANGED <<worldVars, tagVars, appVars, ntx, applied, lostNotes>>

\* 3 s after the round: no counting "ack sent" note, so the runner-up sends the ACK itself
BridgeTakeover(b) ==
    LET n == pipe[b].n IN
    /\ pipe[b].st = "runner"
    \* idealised timing: the 3 s are over only after the better bridge's round ended
    /\ SyncRounds => \A r \in Better(b, n) : ~(pipe[r].st = "claim" /\ pipe[r].n = n)
    /\ pipe' = [pipe EXCEPT ![b] = IdlePipe]
    /\ \/ /\ NoteVisible(b, n)
          /\ UNCHANGED <<air, notes, rtxF>>
       \/ /\ ~NoteVisible(b, n) \/ LateNotes
          /\ RoutedTx(b, n, TRUE)
    /\ UNCHANGED <<hn, hc, adone, prec, crashes, expires, pub, ents, claimsA>>
    /\ UNCHANGED <<worldVars, tagVars, appVars, ntx, applied, lostNotes>>

BridgeCrash(b) ==
    /\ crashes < MaxCrash /\ pipe[b].st # "idle"
    /\ crashes' = crashes + 1
    /\ pipe' = [pipe EXCEPT ![b] = IdlePipe]
    /\ UNCHANGED <<hn, hc, adone, prec, expires>>
    /\ UNCHANGED <<worldVars, tagVars, chanVars, appVars, ghostVars>>

-----------------------------------------------------------------------------
(* The app                                                                 *)

\* a copy of the newest report: the live ACK entry for it (PROTOCOL.md 4.3, table "ACK entry").
\* A copy 11 gets a routed entry only when the app knows the bridge and the path record to name.
\* The link view (QuietPlan.link): with a note for this report the note decides; without one the
\* report's own `link' bits do (LinkBits), which replace whatever older notes said.
AppSee(cp) ==
    /\ cp \in pub /\ cp \notin made /\ cp.n >= aN
    /\ made' = made \cup {cp}
    /\ aN' = cp.n
    /\ aLink' = IF aNoteN = cp.n THEN aLink
                ELSE IF LinkBits THEN cp.link
                ELSE IF cp.j = "f" THEN "FAR" ELSE aLink
    /\ ents' = IF cp.j = "c11"
               THEN (IF (IF LinkBits THEN aBridge # 0 ELSE aLink = "ROUTED") THEN ents \cup {[n |-> cp.n, j |-> "c11", p |-> aBridge]} ELSE ents)
               ELSE ents \cup {[n |-> cp.n, j |-> cp.j, p |-> 0]}
    /\ UNCHANGED <<aBridge, aNoteN, aSeen, pub, claimsA, notes, air>>
    /\ UNCHANGED <<worldVars, tagVars, bridgeVars, ghostVars>>

\* an "ack sent" note. Near beats routed for the same report; of two routed notes either may stay
\* (the app keeps the one with fewer hops, which this model does not know): repl.
AppNote(nt, repl) ==
    /\ nt \in notes /\ nt \notin aSeen
    /\ aSeen' = aSeen \cup {nt}
    /\ IF nt.n # aN \/ (nt.form = "routed" /\ aNoteN = nt.n /\ (aLink = "NEAR" \/ ~repl))
       THEN UNCHANGED <<aLink, aBridge, aNoteN>>
       ELSE /\ aLink' = (IF nt.form = "near" THEN "NEAR" ELSE "ROUTED")
            /\ aBridge' = nt.b /\ aNoteN' = nt.n
    /\ UNCHANGED <<aN, made, chanVars>>
    /\ UNCHANGED <<worldVars, tagVars, bridgeVars, ghostVars>>

NoteLose(nt) ==
    /\ LossyNotes /\ nt \in notes /\ nt \notin aSeen
    /\ notes' = notes \ {nt}
    /\ lostNotes' = lostNotes \cup {nt}
    /\ UNCHANGED <<pub, ents, claimsA, air, rtxF, ntx, applied>>
    /\ UNCHANGED <<worldVars, tagVars, bridgeVars, appVars>>

-----------------------------------------------------------------------------
MustReport == \E x \in BOOLEAN : TagReport(TRUE, x)

Next ==
    \/ \E b \in Bridges, r \in {"direct", "hops", "none"} : EnvMove(b, r)
    \/ \E b \in Bridges : EnvExpire(b)
    \/ \E m \in BOOLEAN, x \in BOOLEAN : TagReport(m, x)
    \/ TagDecide \/ TagSleep
    \/ \E p \in air : TagRecvAck(p)
    \/ \E b \in Bridges :
        \/ \E j \in {"h", "c11", "f"} : BridgeHear(b, j)
        \/ \E e \in ents : BridgeAckStart(b, e)
        \/ \E s \in BOOLEAN : BridgeNearSend(b, s)
        \/ BridgeAckDecide(b) \/ BridgeTakeover(b) \/ BridgeCrash(b)
    \/ \E cp \in pub : AppSee(cp)
    \/ \E nt \in notes : (\E r \in BOOLEAN : AppNote(nt, r)) \/ NoteLose(nt)

Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(MustReport) /\ WF_vars(TagDecide) /\ WF_vars(TagSleep)

-----------------------------------------------------------------------------
TypeOK ==
    /\ link \in {"NEAR", "ROUTED", "FAR"} /\ pathTo \in Bridges \cup {0}
    /\ link = "ROUTED" <=> pathTo # 0
    /\ acked \in {"none", "routed", "near"}
    /\ aLink \in {"NEAR", "ROUTED", "FAR"}
    /\ \A b \in Bridges : pipe[b].st \in {"idle", "jit", "claim", "runner"}

\* the claim round and the takeover bound the routed ACKs for one flood: winner and runner-up
RoutedAckBound == \A n \in 1..MaxN : Cardinality(rtxF[n]) <= 2

\* with reliable, timely notes and a synchronous round exactly one bridge answers a flood
SingleRoutedAck == \A n \in 1..MaxN : Cardinality(rtxF[n]) <= 1

\* the tag acts on at most two ACKs per window (a routed one, then a near one)
AppliedBound == \A n \in 1..MaxN : applied[n] <= 2

\* a report that had to arrive and got no ACK leaves the tag FAR: no ROUTED belief survives it
NoStuckRouted == (~win /\ nrep > 0 /\ must /\ acked = "none") => link = "FAR"

\* after a report that had to arrive, ROUTED means a routed ACK came in that very window
MustConfirms == (~win /\ nrep > 0 /\ must /\ link = "ROUTED") => acked = "routed"

\* everything about the last report has been delivered and handled
Quiet ==
    /\ ~win /\ nrep > 0 /\ aN = nrep
    /\ \A b \in Bridges : pipe[b].st = "idle"
    /\ \A cp \in pub : cp.n = nrep => cp \in made
    /\ \A nt \in notes : nt.n = nrep => nt \in aSeen

\* F15: an app without a note for the newest report it has holds the link that report was sent in
LinkAgreesAtReport ==
    (aN > 0 /\ aNoteN # aN) =>
        \/ aLink = rlink[aN]
        \/ aLink = "FAR" /\ [n |-> aN, j |-> "f", link |-> "FAR"] \in made

\* The next two are probes since F15: both are real divergences that last until the next report
\* (an ACK is one lossy packet, a note says "transmitted", not "received").
\* the tag took a routed ACK and its note was not lost: the app holds ROUTED through that bridge
Probe_TagRoutedAppKnows ==
    (Quiet /\ acked = "routed" /\ [n |-> nrep, b |-> pathTo, form |-> "routed"] \notin lostNotes)
        => (aLink = "ROUTED" /\ aBridge = pathTo)

\* narrower: when both hold ROUTED from this report, they mean the same bridge
Probe_SameRoutedBridge ==
    (Quiet /\ acked = "routed" /\ aLink = "ROUTED" /\ aNoteN = nrep
        /\ [n |-> nrep, b |-> pathTo, form |-> "routed"] \notin lostNotes) => aBridge = pathTo

\* the tag took a near ACK and no near note of this report was lost: the app holds NEAR
TagNearAppKnows ==
    (Quiet /\ acked = "near" /\ ~\E nt \in lostNotes : nt.n = nrep /\ nt.form = "near")
        => aLink = "NEAR"

\* ---- probes, expected to be violated (README, "Views that diverge") ----
\* the app holds ROUTED or NEAR from a note of this report, the tag never got that ACK
Probe_AppLinkTagFar == ~(Quiet /\ aNoteN = nrep /\ aLink # "FAR" /\ link = "FAR")
\* the tag holds ROUTED while its path is dead or the bridge forgot the record
Probe_RoutedPathLive == link = "ROUTED" => (reach[pathTo] = "hops" /\ prec[pathTo])

\* liveness (FairSpec): a ROUTED belief with a dead path ends at the next report that has to arrive, or the
\* path comes back. The model may run out of reports first: then the last report did not have to arrive, or
\* it got its ACK. (Without this condition the property would hold for a tag that keeps the path for ever.)
PathDead == link = "ROUTED" /\ (reach[pathTo] # "hops" \/ ~prec[pathTo])
RoutedEnds == PathDead ~> (~PathDead \/ (tn > MaxN /\ (~must \/ acked # "none")))
=============================================================================
