# TLA+ specifications of the LibreTag protocol

Four modules model the state machines that the tag, the bridges and the apps run against each
other. `formal/model` is a simulator with fixed scenarios and `formal/lean` holds proofs about
single transition functions. Here TLC explores every interleaving of a small system in which each
participant has only its own state and the channels lose, delay and reorder messages.

| Module | Subject | PROTOCOL.md |
|---|---|---|
| `CommandDelivery.tla` | a command from the app through the mailbox and a bridge to the tag, and the answer back | 3, 3.5, 4, 4.1, 4.3 |
| `AnchorSchedule.tla` | the tag's schedule anchor and the apps' view of it | 2.6, 3.3 bit 6 |
| `AckLink.tla` | ACKs, the link state NEAR / ROUTED / FAR, the routed-ACK claim round | 3.3, 3.4, 4.1, 4.3 |
| `MailboxLock.tla` | which mailbox keys a bridge locks for a report | 4.2 |

The default of every module is the code of 2026-12-19: tag 0.12.0, Android app 0.18.0, web app
0.7.0, Python bridge 0.9.0, Android bridge 0.8.0, ZephCore patches up to 0089. That is the design
after the fixes F1 to F11 and F13 to F15 of the state machine review. F12 (the ZephCore node sends
no command claim and no "command sent" note) is not implemented, so the ZephCore node is modelled
as it is and `ZcClaims = TRUE` shows what F12 would change. Older behaviour stays selectable
through constants, for regression and for the tag that cannot be updated in the field (0.11.x).

The specs are abstractions written by reading the code, not generated from it. A property that
holds here holds for the model, not necessarily for the code.

## Running

```sh
cd formal/tla
./run.sh CommandDelivery_fixed                  # the cfg's expectations, see below
./run.sh CommandDelivery_fixed -each            # every invariant in a run of its own
./run.sh CommandDelivery_fixed -only ExecIncreasing,PairConfirms
./run.sh CommandDelivery_fixed -all             # one run with everything (stops at the first violation)
./run.sh CommandDelivery_stale -simulate num=300000 -depth 80
```

TLC stops at the first violated invariant, so one run with every invariant hides the rest. A cfg
therefore marks what it expects: the names after a line `\* EXPECT-FAIL` (inside `INVARIANTS` or
`PROPERTIES`) are expected to be violated, the names before it to hold. Without a mode, `run.sh`
does one run with all names expected to hold and then one run for each name expected to fail. Each
run prints one line

```
RESULT <cfg> <names> expect=<holds|fails> got=<holds|VIOLATED name|incomplete ...> distinct=N time=Ns ok|UNEXPECTED [log]
```

and the exit status is 0 only when every run came out as expected. When the first run reports
`VIOLATED X`, the other names of that run were not checked to the end: repeat with `-each`. The
full TLC output with the counterexample is in `$TLC_OUT` (default `./out`).

Environment: `JAVA` (default the Homebrew OpenJDK 21), `TLC_HEAP` (`4g`), `TLC_WORKERS` (`auto`),
`TLC_META` (where TLC keeps its state files; each run gets a temporary directory there and removes
it), `TLC_OUT`, `TLC_TIMEOUT` (seconds per run, 0 = none), `TLC_MIN_FREE_GB` (4: a run is stopped
when the disk of `TLC_META` has less free). The module is the part of the cfg name before the first
underscore; `-deadlock` is always passed (every model ends in a state without successors). Parse
only: `java -cp tools/tla2tools.jar tla2sany.SANY CommandDelivery.tla`.

Sizes: TLC does 1 to 4 million distinct states a minute on this machine when it is idle and a
tenth of that under heavy load (the smoke runs saw both). A run that hits `TLC_TIMEOUT` is reported
as `incomplete`, which says nothing either way: run it again with more time. Every cfg except `CommandDelivery_stale` is cut to finish within 15 minutes, and most have
between 50 thousand and 6 million states. The measured sizes are in the tables below. An earlier
run with two bridges and two commands filled the disk at 24 million states, which is why the
two-bridge cfgs have one command and why `_stale` is for simulation only.

## Latest results (2026-12-19)

All 45 cfgs were run.

- 36 runs that expect the invariants to hold completed, and all held.
- 63 expected violations were seen (the names after `\* EXPECT-FAIL`, probes included).
- No violation was unexpected.
- `CommandDelivery_fixed_2apps`: the exhaustive run was cut at 40 minutes with 36.0 million
  distinct states and nothing violated. A simulation of 120 million states in 3.6 million traces
  found no violation either.
- `CommandDelivery_stale` is for simulation only: 168.8 million states, no violation.

## Common conventions

- **Local state only.** A participant's guards and updates use its own variables and the
  channel variables. The channels are sets: a sender adds, a receiver reads in its own step, any
  time later or never. That gives loss (never read), delay, reordering and duplication.
- **Ghost variables** record history for the invariants (what the tag really executed, who
  transmitted, which deletion reached a bridge). No participant reads them.
- **Time** is abstract. A timeout (claim round, `answer_wait_s`, takeover, fallback 12 s, listen
  window, half-interval overdue rule) is a step that may fire at any time. Where a property needs
  "the timeout is long enough", a switch says so and the guard of the step that ends the wait is
  strengthened: `good` and `SyncRounds` in CommandDelivery, `SyncRounds` in AckLink, the guard of
  `Tick` in AnchorSchedule. These guards read other participants' state; they stand for the clock,
  not for knowledge.
- **Counters are bounded** (`MaxN` reports). Liveness is therefore stated as "settled within K
  reports, counted before the end of the model", both as an invariant on final states and as a
  leads-to under weak fairness.
- **Radio.** A command or ACK is sealed for one report. A packet for another report is dropped
  from the model at once, because the tag can never open it.
- **Probes** (`Probe_...`) are invariants written to be violated. The counterexample is the
  shortest way into a disagreement that the design accepts.

## CommandDelivery

### State

| Participant | Variables | Code |
|---|---|---|
| Tag | `tn` (n_cur), `nrep`, `tphase` sleep / listen / slot, `last` (the remembered cmd_seq and cmd_fp, persisted), `pack` (pending_ack), `left` (cmd_ack_left), `lsca`, `answered` | `lt_core.c` `lt_cmd_order`; `main_tracker.cpp` take_command, apply_command |
| Radio | `rep[n]` = [ack, seq] of report n, `air` = packets to the tag | |
| Relays | `pubRep` (4243), `entLo/entHi` per command (untimed 4244 entries cover these counters), `delRelay` (kind 5), `claims`, `notes` ("command sent", 24244 with `cmd`), `doneClaims` | |
| App | `pend[a]` = [c, qn (queuedAtN), sent, qt, rq (queued again once)], `lastN`, `conf`, `ended`, `told` (ended commands reported as carried out), `num[c]` (cmd_seq), `by[c]` | `QuietPlan.kt` decide; `LibreTagApp.kt`; `pwa/src/lib/cmdorder.js`, `app.js` |
| Bridge | `bst[b][c]` none / stored / deleted / dropped, `bhi`, `order` (first seen, old bridges), `hd` (newest report heard live), `dn` (answered y:pk), `dl` = delivery under way (claim, runner, won, wait), `ref` (cmd_refs, a set of reports), `sref` (send_refs), `tsent`, `fb` (armed fallback), `gdone`, `delSeen`, `loaded` (deletions read after a start) | `lt2svc.py` `_deliver`, `_cmd_takeover`, `_on_cmd_note`, `_answer_wait`, `_late`, `_on_deletion`, `_on_done_claim`; `Bridge.kt` deliver, late, answerWait, onCmdNote; `lt_bridge_core.c`, `BridgeMesh.cpp` |
| Ghost | `execLog`, `execEnded`, `execSup`, `supd`, `txBy[n]`, `txNW[n]` (sends without the answer wait), `txCN`, `everDel`, `gsent`, `cmdTxAfterDel`, `fbAfterDel`, `noWait` | |

A command instance `c` stands for one (cmd_seq, cmd_fp) pair; `num[c]` is its cmd_seq, picked when
it is queued as one more than the newer of the tag's number in the app's newest report and the
app's own last number. All entries of one command are one unit at a bridge: they arrive together
and a deletion removes all that are unsent. All controllers hold the same command key.

### What the fixed design does (and the switch that turns it off)

| Rule | In the model | Old behaviour |
|---|---|---|
| F1: cmd_seq is a serial number. The tag runs a command only when its number is newer than the remembered one; the same pair is a repeat; an older or equal number with another pair is dropped. The console command leaves the pair alone | `TagRecvCmd` (`stale`), `TagConsole` | `OldTag = TRUE`: firmware 0.11.x, one remembered pair, any other pair runs, the console clears the pair |
| F2, D3: the app confirms when a report above queuedAtN shows its pair, CMD_ACK or not. A report with the same or a newer number and another pair ends the command as superseded; it is queued once more with the next number | `AppSeeReport` (`cf`, `sp`, `rq`), `Requeue` | `OldApp`: confirm needs CMD_ACK, nothing is superseded |
| F3, F7: a replaced, cancelled or expired command's entries are deleted; a report that shows the pair of an ended command is reported as "it ran after all" | `AppQueue`, `AppEnd`, `told` | `NoReplaceDelete` (web app up to 0.6.4), `OldApp` (nothing told) |
| F4, D6: a bridge remembers deletions and, after a start, checks the relays for a deletion before it claims (Python, Android: until the deletions of the last 48 h are loaded; ZephCore: every command entry at arrival) | `BridgeLoadDel`, `CheckArr`, `CheckStart`, `DelFound` | `OldBridge` |
| F5: a deletion, or a relay copy of the answer, ends an armed fallback | `BridgeRecvDel`, `BridgeRelayAnswer` (not ZephCore) | `OldBridge` |
| F6: of one key the entry with the newest created_at goes first | `Pick` | `OldBridge` (first seen) |
| F8: after its transmission a bridge publishes a "command sent" note that names the entry. The app shows "sent" from it. The runner-up of the claim round takes over 4 s after the round when no note came | `BridgeSend`, `BridgeTakeover`, `BridgeRecvNote`, `AppSeeSent` | `OldBridge` (the loser believes the winner sent), `OldApp` (a claim means sent) |
| F9: a report counts as answered only after the radio took the frame | `BridgeSend(b, ok, arm)` | `OldBridge`, and ZephCore without `ZcClaims` (sent at enqueue) |
| F10: every known transmission of the group counts for the 8 s answer wait (own untimed, timed or fallback send, a rival's note of either form), and an entry made before a restart waits until a send is known | `AddRef`, `RestartRef`, `WonPh` | `AnyTxSetsRefs = FALSE` |
| F11: a done claim closes the group with own evidence of the report alone | `BridgeRecvDone` | `DoneNeedsOwnSend = TRUE` |
| F12 (not implemented): the ZephCore node claims, publishes the note and counts a frame as sent only on air | `ZcClaims = TRUE` | `ZcClaims = FALSE`: ZephCore today |

Other switches: `Bridges`, `Apps`, `Cmds`, `MaxN`, `Ahead`, `MaxCrash`, `MaxReboot`, `GoodFrom`
(channels are reliable and nothing restarts once the tag's counter reaches it), `OrphanK`,
`RadioFails`, `Fallbacks`, `AppAcks`, `ConsoleTrack`, `Timed`, `LossyClaims`, `LossyNotes`,
`LossyDelPub` (a deletion never reaches the relays), `SyncRounds` (ideal timing: a claim round ends
after every bridge that heard the report has the entries, and the 4 s of the takeover are over only
after a winner that sends at once has sent).

### Invariants

| Invariant | In words |
|---|---|
| `ExecIncreasing` | F1: the numbers of the executed commands strictly increase. No command runs twice, none runs after a newer one |
| `ConfirmedWasExecuted` | the app shows "confirmed" only for a command the tag executed |
| `PairConfirms` | F2: an app that has a report above queuedAtN showing its pending command's pair does not keep it pending |
| `SupersededTold` | F2: an app whose newest report shows the same or a newer number with another pair has ended its pending command |
| `SupersededNeverRuns` | a command an app ended as superseded does not run afterwards |
| `EndedExecTold` | F7: an ended command whose pair a report the app has shows was reported as carried out |
| `SentMeansOnAir` | F8: the app shows "sent" only for a command that went on air |
| `RefMeansOnAir` | F8, F9: a bridge that holds "the group's command went out for report n" is right |
| `NoCmdTxAfterDelete` | no command transmission by a bridge after the deletion reached it (subscription, start-up load or relay check) |
| `NoFallbackAfterDelete` | F5: no fallback flood after the deletion reached the bridge |
| `SingleTxPerReport` | one bridge transmits per report. Informational: PROTOCOL.md 4.1 accepts a second transmission |
| `SingleTxPrompt` | the same, counting only sends that did not go through the answer wait |
| `TxBound` | at most two bridges transmit per report (winner and runner-up) |
| `AnswerWaitHonoured` | F10: a bridge that itself sent the group's command for another report waits `answer_wait_s` before it sends again |
| `DoneAgreement` | F11: a done claim closes the group at every bridge that heard the answer and holds the entries |
| `NoOrphan` | with good channels, a command queued `OrphanK` good reports before the end of the model is settled (confirmed, superseded or ended) in the final state; one report more when its entries did not cover the first good report |
| `GoodNoDeadlock` | sanity: the strengthened guards never stop the tag before its last report. A violation is a modelling error |
| `Live` (`FairSpec`) | `NoOrphan` as a leads-to under weak fairness |
| `Probe_EndedNeverExecuted` | probe: the tag never executes a command the app ended. Violated: the deletion races the report |
| `Probe_SupersededButRan` | probe: no command is called superseded although the tag had executed it. Violated with two controllers when the answer report never reached the relays; the command is then queued and executed a second time, with a new number |
| `Probe_TagRanAppPending` | probe: the tag executed the pending command, the app is up to date and still waits |

### Configurations and expected outcome

"holds" in the last column means every invariant listed in the cfg before `\* EXPECT-FAIL`. The
states are from the smoke runs made while writing (complete runs are marked; the rest were cut
after a minute or two with nothing violated and are still to be run in full).

| cfg | System | Expected |
|---|---|---|
| `_fixed` | one Python or Android bridge, two commands, a bridge restart, radio refusals, fallbacks, good from report 3 | holds, with `AnswerWaitHonoured` across the restart. `Probe_EndedNeverExecuted` violated |
| `_fixed_reboot` | the same with a tag reboot in place of the bridge restart | holds. Probe violated |
| `_fixed_zephcore` | one ZephCore node as it is (patches 0087, 0089), two commands, a restart | holds, `NoCmdTxAfterDelete` among it (the restart used to forget the deletion). `RefMeansOnAir` violated: an abandoned frame counts as sent (B8, part of F12). Probe violated. Complete: 1.5 million states |
| `_fixed_2apps` | two controllers (owner and control share, or phone and web app), one bridge, three command instances (two commands and one queued again) | holds. `NoOrphan` is not in this cfg: four reports are too few for two controllers |
| `_probe_2apps` | two controllers and a ZephCore node (a report it heard may never reach the relays), three instances, three reports, channels never good | `Probe_SupersededButRan` violated (about 16 steps deep; only the probe is checked) |
| `_orphan` | one Python or Android bridge, two commands, a restart; losses only during report 1, good from report 2 | `NoOrphan` holds with `OrphanK = 3`, `ExecIncreasing` holds |
| `_orphan_zephcore` | the same with a ZephCore node | the same. Complete: 0.37 million |
| `_orphan_2apps` | two controllers, two commands, one bridge, five reports, good from report 3 | `NoOrphan` holds with `OrphanK = 3`, `ExecIncreasing` holds |
| `_fixed_2bridges` | two Python or Android bridges, one command, claims and notes may be lost, a restart | holds, with `TxBound`, `AnswerWaitHonoured`, `DoneAgreement`. `SingleTxPerReport` violated (see "Findings") |
| `_ideal_2bridges` | two such bridges, reliable claims and notes, ideal round timing, no radio refusals, three reports | holds, with `SingleTxPrompt`. `SingleTxPerReport` violated: the runner-up takes over while the winner is in its answer wait. Complete: 2.6 million states |
| `_ideal_mixed` | the same with bridge 2 a ZephCore node as it is | `SingleTxPrompt` and `SingleTxPerReport` violated without any loss (B5): both transmit for every report. The rest holds. Complete: 2.2 million |
| `_ideal_mixed_f12` | the same with `ZcClaims` (F12) | holds, with `SingleTxPrompt` and `RefMeansOnAir`. `SingleTxPerReport` violated as in `_ideal_2bridges`. Complete: 3.5 million |
| `_3bridges` | three bridges, reliable claims, notes may be lost, two reports | `TxBound` holds. `SingleTxPerReport` violated |
| `_3bridges_lossy` | the same with lost claims | `TxBound` violated (only that is checked) |
| `_timed` | timed (slot) entries, two bridges, one command | holds, with `AnswerWaitHonoured` and `DoneAgreement` |
| `_timed_old` | the same on the bridges before F10 and F11 | `AnswerWaitHonoured` violated (B6), `DoneAgreement` violated (B23). The rest holds |
| `_restart_old` | one bridge before F10, one command, a restart | `AnswerWaitHonoured` violated (B25). The rest holds. Complete: 50 thousand |
| `_console` | the USB console `track` on tag 0.12.0, channels never good | holds. Complete: 1.5 million |
| `_console_oldtag` | the same on tag 0.11.x | `ExecIncreasing` violated: the command runs again from the next entry. `ConfirmedWasExecuted`, `PairConfirms` hold. Complete: 1.6 million |
| `_oldtag_1app` | tag 0.11.x with a new app and a new bridge, two commands, a bridge restart | `ExecIncreasing` violated (15 steps: the first command's deletion reaches the bridge late; the second command runs, then the first). The app side holds |
| `_oldtag` | tag 0.11.x, two controllers, two commands | `ExecIncreasing` and `SupersededNeverRuns` violated. `ConfirmedWasExecuted`, `PairConfirms`, `SupersededTold`, `EndedExecTold`, `SentMeansOnAir`, `RefMeansOnAir`, `NoCmdTxAfterDelete` hold |
| `_oldbridge` | two bridges before Python 0.9.0 / Android 0.8.0, new tag and app, one command | `RefMeansOnAir` violated (B4), `NoFallbackAfterDelete` violated (B10). `ExecIncreasing` and the app side hold. Complete: 0.55 million |
| `_oldzephcore` | a ZephCore node before patch 0087, new tag and app, two commands, a restart | `NoCmdTxAfterDelete` (B26), `NoFallbackAfterDelete`, `RefMeansOnAir` violated. `ExecIncreasing` holds: the tag refuses the old command |
| `_oldapp` | two controllers on apps before 0.18.0 / 0.7.0, new tag and bridge | `SentMeansOnAir`, `SupersededTold`, `EndedExecTold` violated. `ConfirmedWasExecuted`, `ExecIncreasing`, `RefMeansOnAir`, `NoCmdTxAfterDelete` hold. `PairConfirms` is not listed: the model's app reads every published report in order, so an old app misses CMD_ACK only when the answer report never reached the relays |
| `_oldpwa` | the web app up to 0.6.4 for replace, new tag and bridge | holds (the newest entry wins, the tag refuses the older number). Probe violated |
| `_lostdel` | a deletion never reaches the relays, one bridge, two commands, a restart | holds, `ExecIncreasing` among it. Probe violated: the ended command runs and the app says so |
| `_live` | liveness, one bridge, one command | `Live` holds. Complete: 3 thousand states. No symmetry (unsound for temporal properties in TLC) |
| `_stale` | a Python bridge and a ZephCore node, two controllers, three instances, a restart, a reboot, lost claims, notes and deletions | too large for a complete run. Simulation: `./run.sh CommandDelivery_stale -simulate num=300000 -depth 80`; expected: nothing violated |

A violation of `ExecIncreasing` with `OldTag = FALSE` in any cfg would be a real finding: F1 is
meant to hold whatever the relays, bridges and apps do.

### Findings from writing and smoke-checking the model

- **Takeover during the answer wait.** `_cmd_takeover` fires 4 s after the 1.5 s claim round
  without looking at whether the winner is in its 8 s answer wait. When the entry for n + 1 is the
  retry (the command did not arrive and nothing was deleted), the runner-up transmits at about
  5.5 s and the winner at 8 s. `SingleTxPerReport` fails in `_ideal_2bridges` for this reason alone.
  PROTOCOL.md 4.1 allows a second transmission; the tag treats it as a repeat.
- **A late entry at a second bridge.** `_cmd_noted(entry, t0 - 1)` ignores a note that came before
  the bridge's own round began and `_on_cmd_note` ignores a note for an entry the bridge does not
  hold yet. An entry that reaches a second bridge after the first one sent is transmitted again
  (`_fixed_2bridges`). `SyncRounds` rules this out for the ideal cfgs.
- **Superseded but executed.** With two controllers a command can be called superseded although
  the tag executed it, when its answer report never reached the relays and a newer command ran
  before the app saw any report. D3 then queues it again and the tag runs it a second time under a
  new number (`Probe_SupersededButRan`). In the model only a ZephCore node can lose a report it
  heard (no durable uplink); a Python or Android bridge publishes what it hears.
- **`NoOrphan` needs room.** The invariant says nothing unless `GoodFrom + OrphanK <= MaxN + 1`.
  The cfgs keep to that: `OrphanK = 2` where there is one command (`_fixed_2bridges`, `_timed`,
  `_restart_old`, `_oldbridge`), 3 in `_orphan`, `_orphan_zephcore` and `_orphan_2apps`. Two is not
  enough with two commands in the model: a command that replaces one whose bridge is in the answer
  wait misses that report, because the model has one delivery under way per bridge (smoke run of
  `_fixed_zephcore` with `OrphanK = 2`). The code keeps `cmd_busy` per entry and can start the new
  entry for the same report.
- **Old tag, new apps.** F1 lives in the tag. With firmware 0.11.x an older command still runs
  after a newer one when its deletion is late; the apps then say so (`EndedExecTold` holds in
  `_oldtag`).
- The apps queue a command without having a report (`qn = 0`). The model allows it, as the code does.
- The model has one delivery under way per bridge; the code keeps `cmd_busy` per entry, so a late
  entry of another command can start while one waits.

## AnchorSchedule

Tag: `anc` with `gcfg`, `prev` with `pcfg` and `prevLeft` (3 slots), `tcfg` (current
interval_min / report_every), per report `acked`, `must` (MUST_FLOOD), `flooded`; `boot`. A grid is
`[n, cfg]`. App: `A`, `cand`, `seen`, `lastN`, `known`, `overdue`.

| Action | Code |
|---|---|
| `TagReport("h" / "f", must)`: a hello or routed copy with anchor_delta, SCHED_MISMATCH, MUST_FLOOD, or a flood as first copy | `main_tracker.cpp` |
| `MoveByFlood`, `TagDecideFlood`: a flood copy starts, the anchor moves, the old grid stays 3 slots | `lt_core.c` `lt_sched_on_flood` |
| `TagRecvAck`: ACK(n, 0). KEEP_ANCHOR is honoured only with a valid anchor whose grid matches. `PrevOnAck` (tag 0.12.0, F14): an ACK of the report a flood already moved to changes nothing, and an ACK that moves the anchor keeps the old grid for 3 slots. `PrevOnAck = FALSE` (0.11.x): the ACK drops the previous grid at once | `lt_core.c` `lt_sched_on_ack` |
| `Tick`: one slot passes, the previous grid counts down | `lt_core.c` |
| `TagSetCfg`, `TagReboot` | |
| `AppSee`: AppAnchor.on_report, then the ACK decision none / keep / move | `quietmesh.py`, `QuietMesh.kt`, `quietmesh.js` |
| `AppNote`: another controller's "ack sent" note for the newest report makes n the candidate (`ForeignNoteRule`) | `LibreTagApp.kt` |
| `AppNoteAhead`: such a note for a report the app does not have yet hides the schedule (`FutureNoteRule`, app 0.18.0) | `LibreTagApp.kt`, `pwa/src/lib/app.js` |
| `AppOverdue`: claims_schedule | `quietmesh.py` |

Timing assumptions written as guards: a slot passes (`Tick`) only after every app that has not
seen the newest report went overdue (the overdue timer is half an interval); a report that
reaches an app a slot late is overdue on arrival; with `UnscheduledFloods = FALSE` two reports are
at least one slot apart; with `LossyNotes = FALSE` a note reaches the other apps before the next
slot. A note is ephemeral: an app that reads a report a slot late never gets the note for it. The
time between a reboot and the first slot after the boot report is exempt (`bootGap`), as in
PROTOCOL.md 2.6.

| Invariant | In words |
|---|---|
| `Sound`, `SoundN` | when an app shows the schedule as known, its grid (with its cfg, or the anchor alone) is one the tag listens on |
| `HeldUseful` | an up-to-date app with a confirmed grid holds at least one grid the tag listens on |
| `HeldUsefulLive` | the same for an app that read the newest report in time (not overdue) |
| `Probe_CandOnly` | probe: a candidate-only app may hold a grid the tag never anchored on (its ACK was lost after a boot report) |

| cfg | System | Expected |
|---|---|---|
| `_1app` | one controller, tag 0.12.0, four reports, a reboot, a schedule change | all four hold. Probe violated. Complete: 2.7 million states |
| `_1app_oldtag` | one controller, tag 0.11.x | all four hold: the app that made the ACK has the report. Complete: 2.4 million |
| `_2apps` | two controllers, tag 0.12.0, apps 0.18.0, notes arrive within the slot, three reports, no reboot, no schedule change | `Sound`, `SoundN`, `HeldUsefulLive` hold (F14). `HeldUseful` violated: a controller that was offline for more than 3 slots reads a report whose anchor_delta was computed before the other controller's ACK, and holds a dead grid until its next report (shown as overdue, so not claimed). Complete: 1.7 million |
| `_2apps_lossy` | the same, notes may be lost | all four violated: after a lost note the other controller's grid is good for 3 slots, or until the next anchor move, whichever comes first |
| `_2apps_oldtag` | two controllers, tag 0.11.x, notes reliable | all four violated: the design before F14 |
| `_asis` | ablation: no overdue rule, no MUST_FLOOD candidate | `Sound`, `SoundN`, `HeldUseful` violated (S19, S21) |
| `_unscheduled` | one controller, floods without a slot in between | `Sound`, `SoundN` violated (the documented limit of PROTOCOL.md 2.6). `HeldUseful`, `HeldUsefulLive` hold. Complete: 6.0 million |

What F14 gives with two controllers, as the model shows it: with the note, the other controller
hides the schedule within the slot and nothing wrong is shown. Without the note its grid is wrong
only after the 3 slots, and it is wrong earlier when a second anchor move follows within them (one
previous grid is kept, not a list). PROTOCOL.md 2.6 states the 3 slots; the second case is not
stated there.

## AckLink

World: `reach[b]` direct / hops / none. Tag: `link`, `pathTo`, per report `first` (h, c11, f),
`must`, `acked`, `flooded`, `rlink[n]` (the link state report n was sent in, its `link` bits).
Bridge: copies heard, `prec` (path record), `pipe` (jit, claim, runner). App: `aLink`, `aBridge`
from notes and copies.

| Action | Code |
|---|---|
| `TagReport`, `TagDecide`, `TagSleep` | `lt_link.c` |
| `TagRecvAck`: rank near > routed, equal or lower rank ignored | `lt_link.c`; `main_tracker.cpp` |
| `BridgeHear`, `BridgeAckStart` (plan) | `quietmesh.py`; `lt2svc.py`; `Bridge.kt`; `BridgeMesh.cpp` |
| `BridgeNearSend`: jitter, skipped when the same Pa was heard | PROTOCOL.md 4.3 |
| `BridgeAckDecide`, `BridgeTakeover`: 2 s round, runner-up after 3 s without a note | `lt_bridge_core.c`; `BridgeMesh.cpp` |
| `EnvExpire`: the path record ran out while the tag holds the path (B21) | |
| `AppSee`, `AppNote`, `NoteLose` | `QuietPlan.kt` `link`; PROTOCOL.md 4.3 "Ack sent note" |

The app's link view (F15, `LinkBits = TRUE`): a note for the newest report decides; without one
the report's own `link` bits do and replace whatever older notes said. A copy 11 gets a routed
entry when the app knows a routed bridge to name. `LinkBits = FALSE` is an app that reads only
copies and notes (a flood copy without a note means FAR).

| Invariant | In words |
|---|---|
| `AppliedBound` | the tag acts on at most two ACKs per window |
| `NoStuckRouted`, `MustConfirms` | a report that had to arrive and got no ACK leaves the tag FAR; ROUTED after such a report means a routed ACK in that window |
| `RoutedAckBound` | at most two routed ACKs per flood (winner, runner-up) |
| `SingleRoutedAck` | one routed ACK per flood |
| `TagNearAppKnows` | tag NEAR by this report's ACK and no near note lost: the app holds NEAR |
| `LinkAgreesAtReport` | F15: an app without a note for the newest report it has holds the link that report was sent in |
| `RoutedEnds` (`FairSpec`) | a ROUTED belief with a dead path ends at the next report that has to arrive |
| `Probe_TagRoutedAppKnows` | probe: tag ROUTED by this report's ACK and its note not lost: the app holds ROUTED through that bridge. Violated: a near ACK the tag never received, its note makes the app hold NEAR |
| `Probe_SameRoutedBridge` | probe: both hold ROUTED from this report: the same bridge. Violated: two routed ACKs for the two copies of one report, the tag takes the first, the app keeps the later note |
| `Probe_AppLinkTagFar`, `Probe_RoutedPathLive` | probes: the app holds a link while the tag is FAR; the tag holds ROUTED over a dead path |

The first two probes were invariants before F15. They stay violated: an ACK is one lossy packet
and a note says "transmitted", not "received". The next report's `link` bits end the disagreement,
which is what `LinkAgreesAtReport` states.

| cfg | System | Expected |
|---|---|---|
| `_ideal` | two bridges, reliable timely notes and claims, synchronous rounds, two reports | the six invariants and `SingleRoutedAck` hold (complete: 3.3 million states). The four probes violated |
| `_lossy` | two bridges, notes lost or late, claims lost, two reports | the six invariants hold (complete: 10.6 million states, the largest cfg). `SingleRoutedAck` violated (B19), with it `Probe_SameRoutedBridge`, `Probe_TagRoutedAppKnows` |
| `_lossy3` | three bridges, one report, claims lost | `RoutedAckBound` violated. The rest holds. Complete: 25 thousand |
| `_nobits` | `_ideal` with `LinkBits = FALSE` | `LinkAgreesAtReport` violated. `AppliedBound`, `NoStuckRouted`, `MustConfirms` hold. Complete: 2.5 million |
| `_live` | one bridge, two reports, `FairSpec` | `RoutedEnds` holds. Complete: 15 thousand |

Three reports with two bridges is past 12 million states; use `-simulate` for that.

## MailboxLock

One report; the phases `pre` (more than `anchor_lead_s` before it), `lead`, `post`. `kat[b][k]` is
the phase in which key k's anchor reached bridge b. The owner's key fits the genuine packet P, a
stranger's key fits only the variant Pe he re-sends with another `c`.

All three bridges apply the rule of PROTOCOL.md 4.2 now: every fitting key locks, a key locks only
when its anchor was known `anchor_lead_s` before the report (`lt2svc._lock`, `Bridge.lockReport`,
`lt_bridge_lock_report` since ZephCore patch 0085, F13). `NoLead` and `SingleLock` keep the
ZephCore node before that patch. `Restart(b)` is a node that keeps everything in RAM
(`RamBridges`): its anchors come again from the relays and count as known from the restart on, the
lock and what was heard are gone.

| Invariant | In words |
|---|---|
| `OwnerLocked` | the owner's key, known in time, locks at every bridge that heard the genuine report |
| `StrangerNeedsLead` | a stranger's key locks only when it was known `anchor_lead_s` before |
| `LockAgreement`, `NoDisjointLocks` | same anchors, same packets: same locks; two bridges that heard P never hold disjoint locks |
| `Probe_LateAnchorLocks` | probe: an owner's anchor that arrived within `anchor_lead_s` does not lock. Violated by design |

| cfg | System | Expected |
|---|---|---|
| `_python` | two Python or Android bridges | all four hold. Probe violated. Complete: 2 thousand states |
| `_zephcore` | two ZephCore nodes after patch 0085, two restarts | all four hold, across the restarts. Probe violated. Complete: 6 thousand |
| `_mixed` | a Python bridge and a ZephCore node, a restart, a stranger who knows x in advance | all four hold. Complete: 16 thousand |
| `_zephcore_old` | two ZephCore nodes before patch 0085 | all four violated |
| `_mixed_old` | a Python bridge next to such a node | all four violated |

`keys_per_y` is not modelled: filling the table needs a stranger who knows `x` in advance
(`EvilKnowsX`, a view share).

## Views that diverge

Each row is a pair of local states that TLC reaches together, and what brings them back.

| Tag | Bridge | App | Reconciled by | Probe or invariant |
|---|---|---|---|---|
| executed c, CMD_ACK pending or gone | sent, fallback armed or done | pending (the answer report did not reach it) | any later report: it shows c's pair (F2) | `PairConfirms`, `Probe_TagRanAppPending` |
| not executed | the winner's frame was refused, or it crashed | pending | the runner-up after 4 s (F8); else the next report | `NoOrphan`, `Live` |
| executed c after the app ended it | sent before the deletion arrived, or the deletion never came | cancelled / replaced / expired | the report shows c's pair: the app says it ran after all (F7) | `Probe_EndedNeverExecuted`, `EndedExecTold` |
| executed c | | c superseded (its answer never reached the relays, a newer command ran), queued again | the second run, under a new number | `Probe_SupersededButRan` |
| refuses X (older number) | X's entry outlived Y's execution | Y confirmed | nothing needed: the tag drops X (F1). A tag on 0.11.x runs X | `ExecIncreasing` |
| moved on to n+1 | fallback for n armed; the deletion arrives | confirmed, entries deleted | the deletion ends the fallback (F5) | `NoFallbackAfterDelete` |
| executed, answered | the group went out by a timed entry or before a restart | confirmed, deleting | the bridge waits 8 s and sees the deletion (F10) | `AnswerWaitHonoured` |
| waiting for the retry | winner in its answer wait, runner-up took over | pending | both transmit, the tag takes the first and treats the second as a repeat | `SingleTxPerReport` |
| anchor n by another controller's ACK, previous grid kept 3 slots | | shows the old grid | the note within the slot; else the next report's anchor_delta | `Sound` in `AnchorSchedule_2apps`, `_2apps_lossy` |
| anchor moved twice by floods | | shows the first flood's grid | the overdue rule, or the next report it sees | `Sound` in `_unscheduled` |
| no grid (rebooted) | | shows the old grid | the boot report or the overdue rule | exempt (`bootGap`) |
| old anchor (ACK lost) | ACK transmitted, note published | candidate n, schedule hidden | the next report's anchor_delta | `Probe_CandOnly` |
| FAR (ACK not received) | "ack sent" | NEAR or ROUTED | the next report's link bits (F15) | `Probe_AppLinkTagFar`, `LinkAgreesAtReport` |
| ROUTED through bridge 1 | both sent a routed ACK | ROUTED through bridge 2 | the next report | `Probe_SameRoutedBridge` |
| ROUTED | the path record expired, or the path is gone | ROUTED | the next report that has to arrive: one flood | `Probe_RoutedPathLive`, `RoutedEnds` |
| ROUTED | a direct bridge's near ACK was lost | NEAR | the next report | `Probe_TagRoutedAppKnows` |

## Where the model and PROTOCOL.md differ from the code

- PROTOCOL.md 4.3 describes the takeover and the answer wait separately and does not say that the
  runner-up's 4 s run out inside the winner's 8 s. The model follows the code: both send.
- PROTOCOL.md 2.6 says the previous grid lives 3 slots. The code keeps one previous grid, so a
  second anchor move within those slots drops the first grid early. The model follows the code.
- The model's bridge evidence for a done claim is its own radio only; the code also takes a
  verified 4243 from a relay, and (F11) refuses a report heard more than 15 s before the group's
  timed entries were made.

## Not modelled

- cmd_seq wrap-around, cmd_fp collisions, an app reinstall that restarts the numbering, and the
  random cmd_seq of the apps before 0.18.0 (`OldApp` picks numbers like the new apps).
- The size limits of the deletion memory (ZephCore ring of 16, the 48 h window) and of the done
  ring; several relays with different contents (one relay set).
- Several copies of one report (copy 10 after copy 0): a bridge hears a report once.
- Concurrent deliveries of several entries at one bridge (`cmd_busy` per entry).
- The scope ladder, the 24 h budgets and the phase watchdog (Lean, sections 1, 5 to 7).
- Counters past `MaxN`, wall-clock skew, approximate reports, relay authentication and
  subscription windows.
- Multi-grid timed sends, `fb = 0`, blind LOST entries, miss notes, targeting (`p`, `r`),
  airtime and hourly caps. A timed entry is one packet for "the slot after report n".
- ACK budgets, sibling ACK entries, 3-hop evidence-only ACKs, timed ACKs, the owner's node, two
  routed bridges in `p` (F15) beyond "the app names a routed bridge".
- A command that lands between a hello and its ACK in the same window (AnchorSchedule), the app's
  regrid after a confirmed SET_IDLE, TRACK and LOST (the tag is IDLE throughout), and the 5 minutes
  the Android app keeps an early note.
- `keys_per_y`, mailbox caps and eviction (Lean section 4).
