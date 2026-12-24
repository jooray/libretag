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

The default of every module is the design of `PROTOCOL.md` as of 2026-12-24: tag 0.12.0, and the apps
and bridges with the fixes of that day (trusted notes and hints, a report closed only by a send, the
newest command at the moment of the send, deletions that are kept until they got out). Older behaviour
stays selectable through constants, for regression and for the tag that cannot be updated in the field
(0.11.x). The names F1 to F15 and B1 to B26 are the findings of the review of 2026-12-18, TLA-n and
BR-n those of the review of 2026-12-24.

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

The `CommandDelivery` cfgs are written by `gen/gen_all.sh` (`gen/gen_cd.sh` holds the defaults): change them there.

Sizes: TLC does 1 to 4 million distinct states a minute on this machine when it is idle and a
hundredth of that under the heaviest load. A run that hits `TLC_TIMEOUT` is reported as
`incomplete`, which says nothing either way: run it again with more time. The two-bridge cfgs have one
command, because two bridges with two commands filled the disk at 24 million states;
`CommandDelivery_stale` is for simulation only.

## Latest results (2026-12-24)

`CommandDelivery` and `AckLink` were run again after the model changed; `AnchorSchedule` and `MailboxLock`
did not change and were last run on 2026-12-19, when everything came out as expected. The machine was
loaded, so many runs were cut. "Complete" below means that TLC visited every reachable state of the cfg.
A simulation follows random traces: it finds violations and proves nothing.

**Complete, everything held** (distinct states):

| cfg | States | What it answers |
|---|---|---|
| `CommandDelivery_ideal_2bridges` | 818 thousand | two bridges that trust each other never both send for a report, when no claim or note is lost |
| `CommandDelivery_ideal_announced`, `_ideal_mixed` | 720 and 927 thousand | bridges known only by announcement, and the mix in use: never two prompt sends |
| `CommandDelivery_hostile_claim` | 733 thousand | one stranger with false notes, forged reports and a valid claim cannot suppress a command. It contains every behaviour of `_hostile_note` |
| `CommandDelivery_replace` | 11.5 million | once a bridge knows the newer command it never sends the replaced one, before or after it, and a newer one gets its turn |
| `CommandDelivery_live` | 3 thousand | liveness |
| `CommandDelivery_restart_old`, `_oldbridge` | 51 and 665 thousand | the names expected to hold in these two regressions |
| `AckLink_live`, `_lossy3`, `_nobits`, `_ideal`, `_lossy` | 15 thousand, 25 thousand, 2.5, 3.3 and 10.6 million | the names expected to hold |

These answers are for small systems (one to four reports, one or two commands). The `_ideal` and `_hostile`
cfgs also assume that rounds, waits and the bridges' own notes keep their timing (`SyncRounds`).

**Simulation only, nothing violated:** `CommandDelivery_fixed` (76 thousand traces), `_fixed_reboot` (67),
`_fixed_zephcore` (54), `_fixed_2bridges` (35), `_fixed_2apps` (91), `_orphan` (25), `_orphan_zephcore` (33),
`_orphan_2apps` (20), `_timed` (42), `_lostdel` (32), `_stale` (75), `_hostile_note` (87). For the larger ones
that is a thin sample. The complete runs of 2026-12-19 were on the older model and do not count for this one.

**Cut after 4 to 15 minutes, nothing violated so far** (the names expected to hold): `CommandDelivery_3bridges`,
`_timed_old`, `_console`, `_console_oldtag`, `_oldtag_1app`, `_oldtag`, `_oldzephcore`, `_oldapp`, `_oldpwa`,
`_requeue` (its simulation with 464 thousand traces found nothing either).

**Expected violations:** every name after `\* EXPECT-FAIL` in the `CommandDelivery` and `AckLink` cfgs was
violated. The traces of `SingleTxPerReport` in `_ideal_announced` and `_ideal_mixed` were read: in
both the tag had run the command before the report for which both bridges send.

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
| Relays | `pubRep` (4243), `fake` (forged 4243), `entLo/entHi` per command (untimed 4244 entries cover these counters), `delRelay` (kind 5), `claims`, `notes` ("command sent", 24244 with `cmd`), `doneClaims` | |
| App | `pend[a]` = [c, qn (queuedAtN), sent, qt, rq (queued again once)], `lastN`, `conf`, `ended`, `told` (ended commands reported as carried out), `owed` (deletions that did not get out yet), `num[c]` (cmd_seq), `by[c]` | `QuietPlan.kt` decide, supersededAction; `LibreTagApp.kt`; `MailboxKeys` toDelete; `pwa/src/lib/cmdorder.js`, `app.js` (`_dels`) |
| Bridge | `bst[b][c]` none / stored / deleted / dropped, `bhi`, `order` (first seen, old bridges), `hd` (newest report heard live), `dn` (answered y:pk), `dl` = the deliveries under way, one per command (claim, runner, hold, won, wait), `ref` (cmd_refs, a set of reports), `sref` (send_refs), `tsent`, `fb` (armed fallback), `gdone`, `delSeen`, `loaded` (deletions read after a start) | `market.py` `cmd_round_step`; `lt2svc.py` `_deliver`, `_cmd_takeover`, `_on_cmd_note`, `_cmd_hint`, `_answer_heard`, `_replaced`, `_answer_wait`, `_late`, `_on_deletion`, `_on_done_claim`; `Bridge.kt` deliver, takeover, late, answerWait, `Mailbox` in `Lt2.kt`; `lt_bridge_core.c` `lt_bridge_cmd_round_step`, `BridgeMesh.cpp` cmdWait, cmdGo |
| Ghost | `execLog`, `execEnded`, `execSup`, `supd`, `txBy[n]`, `txNW[n]` (sends without the answer wait), `txCN`, `everDel`, `gsent`, `cmdTxAfterDel`, `fbAfterDel`, `noWait`, `oldSent`, `noTurn`, `started`, `requeued` | |
| Stranger | `Evil`: an announced key that publishes `notes`, `claims` (with `EvilClaims`) and `fake` | |

A command instance `c` stands for one (cmd_seq, cmd_fp) pair; `num[c]` is its cmd_seq, picked when
it is queued as one more than the newer of the tag's number in the app's newest report and the
app's own last number. All entries of one command are one unit at a bridge: they arrive together
and a deletion removes all that are unsent. All controllers hold the same command key.

### What the fixed design does (and the switch that turns it off)

| Rule | In the model | Old behaviour |
|---|---|---|
| F1: cmd_seq is a serial number. The tag runs a command only when its number is newer than the remembered one; the same pair is a repeat; an older or equal number with another pair is dropped. The console command leaves the pair alone | `TagRecvCmd` (`stale`), `TagConsole` | `OldTag = TRUE`: firmware 0.11.x, one remembered pair, any other pair runs, the console clears the pair |
| F2, D3: the app confirms when a report above queuedAtN shows its pair, CMD_ACK or not. A report with the same or a newer number and another pair ends the command as superseded; it is queued once more with the next number | `AppSeeReport` (`cf`, `sp`, `rq`), `Requeue` | `OldApp`: confirm needs CMD_ACK, nothing is superseded |
| A superseded command is queued again only when the app saw every report since it was queued (one of them would show its pair) | `SeenRule` | `SeenRule = FALSE` (before 5747ba0) |
| F3, F7: a replaced, cancelled or expired command's entries are deleted; a report that shows the pair of an ended command is reported as "it ran after all" | `AppQueue`, `AppEnd`, `told` | `NoReplaceDelete` (web app up to 0.6.4), `OldApp` (nothing told) |
| A deletion that could not get out is kept and sent again | `owed`, `AppRetryDel` | `ForgetDel` (web app up to 0.7.0, TLA-1) |
| F4, D6: a bridge remembers deletions and, after a start, checks the relays for a deletion before it claims (Python, Android: until the deletions of the last 48 h are loaded; ZephCore: every command entry at arrival) | `BridgeLoadDel`, `CheckArr`, `CheckStart`, `DelFound` | `OldBridge` |
| F5: a deletion, or a relay copy of the answer, ends an armed fallback | `BridgeRecvDel`, `BridgeRelayAnswer` (not ZephCore) | `OldBridge` |
| F6: of one key the entry with the newest created_at goes first, also for a late entry. Just before the send the bridge looks once more: a command with a newer one next to it, or whose report was answered meanwhile, is dropped | `Pick`, `BridgeRecvEntry`, `BridgeSend` (`skip`) | `OldBridge` (first seen), `FirstSeenLate` (Python up to 0.9.0, TLA-3), `StaleSend` (TLA-7) |
| F8: after its transmission a bridge publishes a "command sent" note that names the entry. The app shows "sent" from it. The runner-up of the claim round takes over 4 s after the round when no note came, or 4 s after the winner's answer wait when it knows a send of the group | `BridgeSend`, `BridgeTakeover`, `BridgeRecvNote`, `AppSeeSent` | `OldBridge` (the loser believes the winner sent), `OldApp` (a claim means sent), `EarlyTakeover` (before c16741e) |
| A note settles the report only from a trusted key (a configured peer or a key named in `p`), whenever it came. A note of a key that is only announced is a hint: it delays the winner 8 s and the runner-up 12 s, and only the tag's answer on the bridge's own radio, a deletion or a trusted note ends the delivery | `Trusting`, `Settles`, `Hints`, phase `hold` | `AnyNoteSettles` (BR-4); `RelayConfirms` (a relay's 4243 confirms a hint; a draft that was never released) |
| F9: a report counts as answered only after the radio took the frame, or on a trusted note. A refused frame, a lost round and a replaced command leave it open | `BridgeSend`, `dn` | `OldBridge`, `EarlyClose` (Android bridge up to 0.8.0, TLA-2), and ZephCore without `ZcClaims` (sent when queued) |
| F10: every known transmission of the group counts for the 8 s answer wait (own untimed, timed or fallback send, a rival's note of either form), and an entry made before a restart waits until a send is known | `AddRef`, `RestartRef`, `WonPh` | `AnyTxSetsRefs = FALSE` |
| F11: a done claim closes the group with own evidence of the report alone | `BridgeRecvDone` | `DoneNeedsOwnSend = TRUE` |
| F12: the ZephCore node claims, publishes the note and counts a frame as sent only on air | `ZcClaims = TRUE` | `ZcClaims = FALSE`: ZephCore before patch 0091 |

Other switches: `Bridges`, `Apps`, `Cmds`, `MaxN`, `Ahead`, `MaxCrash`, `MaxReboot`, `GoodFrom`
(channels are reliable and nothing restarts once the tag's counter reaches it), `OrphanK`,
`RadioFails`, `Fallbacks`, `AppAcks`, `ConsoleTrack`, `Timed`, `LossyClaims`, `LossyNotes`,
`LossyDelPub` (a deletion may not get out at once), `SecondCopy` (another copy of the report in the same
window), `Evil` and `EvilClaims` (strangers without and with a radio), `SyncRounds` (ideal timing: a
claim round ends after every bridge that heard the report has the entries, the runner-up's time is over
only after a winner that is going to send has sent, the time after a hint only after the tag took
that command, all of it fits into the listen
window, and a note that is not lost is read before the other bridge's wait is over).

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
| `AnsweredMeansOnAir` | F9: a report counts as answered at a bridge only when a command went on air for it. No refusal, rival or stranger closes it |
| `NewestGoesOut` | F6: a bridge never sends a command when it knows a newer one of the key for the same report, neither before that one nor after it |
| `NewerGetsItsTurn` | when a bridge drops a replaced command at the send, a newer one has or had a delivery of its own for that report |
| `EndedDeleted` | a command the app ended is deleted, or the app still knows that it has to delete it |
| `RequeuedNeverRan` | a command that is queued again never ran before |
| `NoCmdTxAfterDelete` | no command transmission by a bridge after the deletion reached it (subscription, start-up load or relay check) |
| `NoFallbackAfterDelete` | F5: no fallback flood after the deletion reached the bridge |
| `SingleTxPerReport` | one bridge transmits per report. Holds between bridges that trust each other; PROTOCOL.md 4.1 accepts a second transmission otherwise |
| `SingleTxPrompt` | the same, counting only sends that did not go through the answer wait |
| `TxBound` | at most two bridges transmit per report (winner and runner-up) |
| `AnswerWaitHonoured` | F10: a bridge that itself sent the group's command for another report waits `answer_wait_s` before it sends again |
| `DoneAgreement` | F11: a done claim closes the group at every bridge that heard the answer and holds the entries |
| `NoOrphan` | with good channels, a command queued `OrphanK` good reports before the end of the model is settled (confirmed, superseded or ended) in the final state; one report more when its entries did not cover the first good report |
| `GoodNoDeadlock` | sanity: the strengthened guards never stop the tag before its last report. A violation is a modelling error |
| `Live` (`FairSpec`) | `NoOrphan` as a leads-to under weak fairness |
| `Probe_EndedNeverExecuted` | probe: the tag never executes a command the app ended. Violated: the deletion races the report |
| `Probe_SupersededButRan` | probe: no command is called superseded although the tag had executed it. Violated with two controllers when the answer report never reached the relays; the command is then ended, and the owner is asked (before 5747ba0 it was queued and executed a second time) |
| `Probe_TagRanAppPending` | probe: the tag executed the pending command, the app is up to date and still waits |

### Configurations and expected outcome

"holds" in the last column means every invariant listed in the cfg before `\* EXPECT-FAIL`. Which runs
completed is in "Latest results" above.

| cfg | System | Expected |
|---|---|---|
| `_fixed` | one Python or Android bridge, two commands, a bridge restart, radio refusals, fallbacks, good from report 3 | holds, with `AnswerWaitHonoured` across the restart. `Probe_EndedNeverExecuted` violated |
| `_fixed_reboot` | the same with a tag reboot in place of the bridge restart | holds. Probe violated |
| `_fixed_zephcore` | the same with one ZephCore node | holds, `RefMeansOnAir` and `NoCmdTxAfterDelete` across the restart among it. Probe violated |
| `_fixed_2apps` | two controllers (owner and control share, or phone and web app), one bridge, three command instances (two commands and one queued again) | holds. `NoOrphan` is not in this cfg: four reports are too few for two controllers |
| `_probe_2apps` | two controllers and a ZephCore node (a report it heard may never reach the relays), three instances, three reports, channels never good | `Probe_SupersededButRan` violated (about 16 steps deep; only the probe is checked) |
| `_orphan` | one Python or Android bridge, two commands, a restart; losses only during report 1, good from report 2 | `NoOrphan` holds with `OrphanK = 3`, `ExecIncreasing` holds |
| `_orphan_zephcore` | the same with a ZephCore node | the same. |
| `_orphan_2apps` | two controllers, two commands, one bridge, five reports, good from report 3 | `NoOrphan` holds with `OrphanK = 3`, `ExecIncreasing` holds |
| `_fixed_2bridges` | two Python or Android bridges that are each other's peers, one command, claims and notes may be lost, a restart | holds, with `TxBound`, `AnswerWaitHonoured`, `DoneAgreement`. `SingleTxPerReport` violated (see "Findings") |
| `_ideal_2bridges` | two bridges that trust each other's notes (peers, or named in `p`), reliable claims and notes, ideal timing, no refusals, three reports | holds, `SingleTxPerReport` among it |
| `_ideal_announced` | the same, but the bridges know each other only by announcement | holds, with `SingleTxPrompt`. `SingleTxPerReport` violated: see "Findings" |
| `_ideal_mixed` | the mix in use: a Python or Android bridge, assumed to list the ZephCore node as a peer, and the ZephCore node, which has no peers; `p` is empty | as `_ideal_announced` |
| `_ideal_mixed_old` | the same with the ZephCore node before patch 0091 | `SingleTxPrompt` and `SingleTxPerReport` violated without any loss (B5) |
| `_ideal_early_takeover` | `_ideal_2bridges` with the takeover before c16741e and no look before the send | `SingleTxPerReport` violated |
| `_hostile_note` | two honest bridges known only by announcement and a stranger without a radio (false notes, forged 4243); channels are good | `NoOrphan` and `AnsweredMeansOnAir` hold: he cannot suppress a command. `SentMeansOnAir` and `RefMeansOnAir` violated: he can make the app say "sent" and cost a bridge an answer wait |
| `_hostile_claim` | the same, and the stranger wins the round with a valid proof and never sends | `NoOrphan` and `AnsweredMeansOnAir` hold: the runner-up sends |
| `_hostile_two` | one honest bridge and two such strangers | `NoOrphan` violated: the limit PROTOCOL.md 4.1 states |
| `_hostile_settles` | `_hostile_note` before the hint rule | `AnsweredMeansOnAir` and `NoOrphan` violated (BR-4) |
| `_hostile_relay` | `_hostile_note` with the draft in which a relay's 4243 confirmed a hint | `AnsweredMeansOnAir` violated |
| `_replace` | one bridge, two commands, late deletions, refusals, a second copy, a stranger's hints | `NewestGoesOut`, `NewerGetsItsTurn`, `AnsweredMeansOnAir`, `EndedDeleted` hold |
| `_replace_stalesend` | no look at the mailbox before the send | `NewestGoesOut` violated (TLA-7) |
| `_replace_firstseen` | the late path of the Python bridge up to 0.9.0, with the look before the send | `NewerGetsItsTurn` violated (TLA-3): the look alone is not enough |
| `_replace_earlyclose` | the Android bridge up to 0.8.0 | `AnsweredMeansOnAir` violated (TLA-2) |
| `_replace_forgetdel` | the web app up to 0.7.0 | `EndedDeleted` violated (TLA-1) |
| `_requeue` | `_probe_2apps` with a fourth instance for the command queued again; steered by `LostAnswer` too | `RequeuedNeverRan` holds: a report is missing, so nothing is queued again |
| `_requeue_old` | `_requeue` with the apps before 5747ba0 | `RequeuedNeverRan` violated |
| `_3bridges` | three bridges that trust each other, reliable claims, notes may be lost, two reports | `TxBound` holds. `SingleTxPerReport` violated |
| `_3bridges_lossy` | the same with lost claims | `TxBound` violated (only that is checked) |
| `_timed` | timed (slot) entries, two bridges, one command | holds, with `AnswerWaitHonoured` and `DoneAgreement` |
| `_timed_old` | the same on the bridges before F10 and F11 | `AnswerWaitHonoured` violated (B6), `DoneAgreement` violated (B23). The rest holds |
| `_restart_old` | one bridge before F10, one command, a restart | `AnswerWaitHonoured` violated (B25). The rest holds. |
| `_console` | the USB console `track` on tag 0.12.0, channels never good | holds. |
| `_console_oldtag` | the same on tag 0.11.x | `ExecIncreasing` violated: the command runs again from the next entry. `ConfirmedWasExecuted`, `PairConfirms` hold. |
| `_oldtag_1app` | tag 0.11.x with a new app and a new bridge, two commands, a bridge restart | `ExecIncreasing` violated (15 steps: the first command's deletion reaches the bridge late; the second command runs, then the first). The app side holds |
| `_oldtag` | tag 0.11.x, two controllers, two commands | `ExecIncreasing` and `SupersededNeverRuns` violated. `ConfirmedWasExecuted`, `PairConfirms`, `SupersededTold`, `EndedExecTold`, `SentMeansOnAir`, `RefMeansOnAir`, `NoCmdTxAfterDelete` hold |
| `_oldbridge` | two bridges before Python 0.9.0 / Android 0.8.0, new tag and app, one command | `RefMeansOnAir` violated (B4), `NoFallbackAfterDelete` violated (B10). `ExecIncreasing` and the app side hold. |
| `_oldzephcore` | a ZephCore node before patch 0087, new tag and app, two commands, a restart | `NoCmdTxAfterDelete` (B26), `NoFallbackAfterDelete`, `RefMeansOnAir` violated. `ExecIncreasing` holds: the tag refuses the old command |
| `_oldapp` | two controllers on apps before 0.18.0 / 0.7.0, new tag and bridge | `SentMeansOnAir`, `SupersededTold`, `EndedExecTold` violated. `ConfirmedWasExecuted`, `ExecIncreasing`, `RefMeansOnAir`, `NoCmdTxAfterDelete` hold. `PairConfirms` is not listed: the model's app reads every published report in order, so an old app misses CMD_ACK only when the answer report never reached the relays |
| `_oldpwa` | the web app up to 0.6.4 for replace, new tag and bridge | holds (the newest entry wins, the tag refuses the older number). Probe violated |
| `_lostdel` | a deletion gets out late or not before the end of the model, one bridge, two commands, a restart | holds, `ExecIncreasing` among it. Probe violated: the ended command runs and the app says so |
| `_live` | liveness, one bridge, one command | `Live` holds. No symmetry (unsound for temporal properties in TLC) |
| `_stale` | a Python bridge and a ZephCore node, two controllers, three instances, a restart, a reboot, lost claims, notes and deletions | too large for a complete run. Simulation: `./run.sh CommandDelivery_stale -simulate num=300000 -depth 80`; expected: nothing violated |

A violation of `ExecIncreasing` with `OldTag = FALSE` in any cfg would be a real finding: F1 is
meant to hold whatever the relays, bridges and apps do.

### Findings from writing and smoke-checking the model

- **Two bridges that know each other only by announcement** (`_ideal_announced`, `_ideal_mixed`). As
  long as the tag has not run the command, only one of them sends. After it ran, and until its
  deletion has reached the bridges (the phone is offline, or the relays are slow), the next report draws a send from the winner after its
  answer wait, and the tag does not answer a command it already acknowledged. So nothing confirms the
  hint, and the runner-up sends too. The tag takes both as repeats; the cost is airtime. Bridges of one
  operator should list each other in `peers`, and the entries can name them in `p`.
- **What a stranger can do with notes** (`_hostile_*`). The first draft of the hint rule accepted a 4243
  from a relay as the tag's answer. The `y` tags of the group's later entries are public, so a false note
  and a forged 4243 suppressed the command without a radio. A hint is now confirmed only by the bridge's
  own radio. Two strangers who hear the tag and take the first two places remain (`_hostile_two`).
- **A replaced command while it is under way** (`_replace*`). The newest-entry rule must be applied at
  the start of a delivery and again at the send, and there against the entries already sent as well:
  the replacement can overtake a command that a hint or the answer wait holds back.
- **Three commands of two controllers** (`_fixed_2apps`). When the newest command got its turn and its owner
  cancels it before the send, the one in the middle has no delivery for that copy of the report. The report
  stays open, so it goes at the next copy or report. A first version of `NewerGetsItsTurn` asked for more and
  was violated here.
- **A late entry at a second bridge.** With lost claims a late entry can go out from two bridges
  (`_fixed_2bridges`). `SyncRounds` rules this out for the ideal cfgs.
- **Superseded but executed.** With two controllers a command can be called superseded although
  the tag executed it, when its answer report never reached the relays and a newer command ran
  before the app saw any report (`Probe_SupersededButRan`). In the model only a ZephCore node can lose a
  report it heard (no durable uplink). Before 5747ba0 the app queued such a command again and the tag
  ran it twice (`_requeue_old`); now a missing report stops that.
- **`NoOrphan` needs room.** The invariant says nothing unless `GoodFrom + OrphanK <= MaxN + 1`.
  The cfgs keep to that: `OrphanK = 2` where there is one command (`_fixed_2bridges`, `_timed`,
  `_restart_old`, `_oldbridge`), 3 in `_orphan`, `_orphan_zephcore` and `_orphan_2apps`. Two was not
  enough with two commands while the model had one delivery per bridge; whether it is now was not tried.
- **Old tag, new apps.** F1 lives in the tag. With firmware 0.11.x an older command still runs
  after a newer one when its deletion is late; the apps then say so (`EndedExecTold` holds in
  `_oldtag`).
- The apps queue a command without having a report (`qn = 0`). The model allows it, as the code does.

### Open limits

Known, accepted or unproven; the model shows them or cannot show them.

- **A superseded Track or Lost may run twice (TLA-4, suspected, not modelled).** The rule "queue again
  only when every report was seen" relies on each executed command showing its pair in a report. Track or
  Lost that came as a flood is answered only after the GPS search (`look_now` in `main_tracker.cpp`). If a
  second controller's newer command reaches the tag at a listening slot during that search, no report ever
  shows the first pair, and the first app queues it again. The model's tag answers every command at once.
  Read from the code, not reproduced.
- **A forged 4243 ends an armed fallback flood** (`BridgeRelayAnswer`, Python and Android bridges). Only the
  public `y` is checked. The first send went out already, and the next report brings another one.
- **Two strangers with radios** can take the first two places of every round (`_hostile_two`). Entries
  that name their bridges in `p` are safe from it.
- **A false note** makes the app show "a bridge sent it", and the next report without an answer turns that
  into "not confirmed". At a bridge it delays the send by 8 s (winner) or 12 s (runner-up), or costs an
  answer wait at the next report (`_hostile_note`).
- **An ACK without `MORE`** from a controller that does not know about the command can end the tag's listen
  window before a held-back command goes out. The model's window waits for the bridges when channels are good.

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
| `_live_stuck` | the same with a deliberate fault, `StuckRouted`: the tag keeps a path that got no ACK | `RoutedEnds` violated: the property can fail. Until 2026-12-24 it could not, since it was satisfied as soon as the model ran out of reports |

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
| executed c | | c superseded (its answer never reached the relays, a newer command ran) | a report was missed, so the app does not queue it again and tells the owner | `Probe_SupersededButRan`, `RequeuedNeverRan` |
| refuses X (older number) | X's entry outlived Y's execution | Y confirmed | nothing needed: the tag drops X (F1). A tag on 0.11.x runs X | `ExecIncreasing` |
| moved on to n+1 | fallback for n armed; the deletion arrives | confirmed, entries deleted | the deletion ends the fallback (F5) | `NoFallbackAfterDelete` |
| executed, answered | the group went out by a timed entry or before a restart | confirmed, deleting | the bridge waits 8 s and sees the deletion (F10) | `AnswerWaitHonoured` |
| executed c, answered already | winner sent once more after its answer wait, its note is only a hint to the runner-up | offline, entries not deleted | both transmit, the tag treats them as repeats | `SingleTxPerReport` in `_ideal_announced` |
| waiting | c1 held back or in its round, c2 (its replacement) arrived, c1's deletion did not | c2 pending | the bridge drops c1 at the send, c2 has its own round | `NewestGoesOut`, `NewerGetsItsTurn` |
| anchor n by another controller's ACK, previous grid kept 3 slots | | shows the old grid | the note within the slot; else the next report's anchor_delta | `Sound` in `AnchorSchedule_2apps`, `_2apps_lossy` |
| anchor moved twice by floods | | shows the first flood's grid | the overdue rule, or the next report it sees | `Sound` in `_unscheduled` |
| no grid (rebooted) | | shows the old grid | the boot report or the overdue rule | exempt (`bootGap`) |
| old anchor (ACK lost) | ACK transmitted, note published | candidate n, schedule hidden | the next report's anchor_delta | `Probe_CandOnly` |
| FAR (ACK not received) | "ack sent" | NEAR or ROUTED | the next report's link bits (F15) | `Probe_AppLinkTagFar`, `LinkAgreesAtReport` |
| ROUTED through bridge 1 | both sent a routed ACK | ROUTED through bridge 2 | the next report | `Probe_SameRoutedBridge` |
| ROUTED | the path record expired, or the path is gone | ROUTED | the next report that has to arrive: one flood | `Probe_RoutedPathLive`, `RoutedEnds` |
| ROUTED | a direct bridge's near ACK was lost | NEAR | the next report | `Probe_TagRoutedAppKnows` |

## Where the model and PROTOCOL.md differ from the code

- A delivery for a report ends in the model when the bridge hears the next report. The code goes on with it
  and may send a frame the tag can no longer open.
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
- Which copies of a report a bridge hears. `SecondCopy` allows another copy in the same window, with the
  claims of the first round still counting; otherwise a bridge hears a report once.
- The seconds between the tag's frame and the moment a bridge hears it. The code ignores a hint that came
  before the hearing; the model ignores one that was published before the hearing.
- A deletion check that gets no answer (relays down or `CLOSED`), and the bounded note store (8 notes per
  entry): a stranger who fills it can hide a trusted note, which costs a second transmission.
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
