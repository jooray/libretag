#!/bin/bash
# writes every CommandDelivery_*.cfg (gen_cd.sh holds the defaults)
G="$(cd "$(dirname "$0")" && pwd)/gen_cd.sh"
$G fixed "The fixed design: tag 0.12.0, app 0.18.0, one Python or Android bridge, two commands, one bridge restart, radio
refusals, fallback floods; channels good from report 3.
Expected: everything holds, AnswerWaitHonoured across the restart too (F10). The probe is violated: a deletion can
lose the race against the report, then the ended command runs and the app says so." \
 "MaxCrash=1;SYMMETRY=SymCmds" \
 "AnsweredMeansOnAir NewestGoesOut NewerGetsItsTurn EndedDeleted ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete SingleTxPerReport AnswerWaitHonoured DoneAgreement GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G fixed_reboot "As _fixed with a tag reboot (the counter jumps) and no bridge restart.
Expected: everything holds; the probe is violated as in _fixed." \
 "MaxReboot=1;SYMMETRY=SymCmds" \
 "AnsweredMeansOnAir NewestGoesOut NewerGetsItsTurn EndedDeleted ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete SingleTxPerReport AnswerWaitHonoured DoneAgreement GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G fixed_zephcore "As _fixed with one ZephCore node (patch 0091 and later): RAM only, claim round, \"command sent\" note, a frame
counts as sent only on air.
Expected: as _fixed.
Expected: everything before EXPECT-FAIL holds, NoCmdTxAfterDelete across the restart among it." \
 "MaxCrash=1;ZephCore={1};SYMMETRY=SymCmds" \
 "AnsweredMeansOnAir NewestGoesOut NewerGetsItsTurn EndedDeleted ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete SingleTxPerReport AnswerWaitHonoured GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G fixed_2apps "Two controllers (owner and control share, or phone and web app) on the fixed design, one bridge, three command
instances (two commands and one requeue). No radio refusals, fallbacks or ACKs (state space).
Expected: everything holds. (NoOrphan for two controllers is in _orphan_2apps: four reports are too few here.)" \
 "Apps={a1, a2};Cmds={c1, c2, c3};OrphanK=4;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;SYMMETRY=SymCmdsApps" \
 "AnsweredMeansOnAir NewestGoesOut NewerGetsItsTurn EndedDeleted RequeuedNeverRan ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete GoodNoDeadlock" ""
$G probe_2apps "Two controllers and a ZephCore node (no durable uplink: a report it heard may never reach the relays), three
command instances, three reports, channels never good. The search is steered by LostAnswer.
Expected: the probe is violated: an app calls a command superseded that the tag had executed, because the answer
report never reached the relays and a newer command ran. Only the probe is checked here." \
 "Apps={a1, a2};Cmds={c1, c2, c3};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;ZephCore={1};SYMMETRY=SymCmdsApps;CONSTRAINT=LostAnswer" \
 "" "Probe_SupersededButRan"
$G requeue "As _probe_2apps with a fourth instance, for the command that is queued again.
Expected: RequeuedNeverRan holds: a report is missing, so the app does not queue the command again." \
 "Apps={a1, a2};Cmds={c1, c2, c3, c4};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;ZephCore={1};SYMMETRY=SymCmdsApps;CONSTRAINT=LostAnswer" \
 "RequeuedNeverRan ExecIncreasing" ""
$G requeue_old "As _requeue with the apps before 5747ba0: a superseded command is queued again although a report is missing.
Expected: RequeuedNeverRan violated: the command had run, its answer never reached the relays." \
 "Apps={a1, a2};Cmds={c1, c2, c3, c4};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;ZephCore={1};SeenRule=FALSE;SYMMETRY=SymCmdsApps;CONSTRAINT=LostAnswer" \
 "" "RequeuedNeverRan"
$G orphan "No orphaned command: one Python or Android bridge, two commands, a restart, radio refusals and fallbacks during
report 1, channels good from report 2.
Expected: NoOrphan holds with OrphanK = 3 (a replaced command needs one report more than a single one)." \
 "MaxCrash=1;GoodFrom=2;SYMMETRY=SymCmds" \
 "NoOrphan GoodNoDeadlock ExecIncreasing" ""
$G orphan_zephcore "As _orphan with a ZephCore node.
Expected: NoOrphan holds with OrphanK = 3." \
 "MaxCrash=1;GoodFrom=2;ZephCore={1};SYMMETRY=SymCmds" \
 "NoOrphan GoodNoDeadlock ExecIncreasing" ""
$G orphan_2apps "Two controllers, two commands, one bridge, five reports, channels good from report 3.
Expected: NoOrphan holds with OrphanK = 3: both commands are settled (confirmed or superseded) within three good
reports." \
 "Apps={a1, a2};MaxN=5;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;Requeue=FALSE;SYMMETRY=SymCmdsApps" \
 "NoOrphan GoodNoDeadlock ExecIncreasing" ""
$G fixed_2bridges "Two Python or Android bridges on the fixed design, one command, claims and notes may be lost, one restart.
Expected: the safety invariants hold, AnswerWaitHonoured and DoneAgreement too. SingleTxPerReport is violated: a lost
claim or note, a late entry that reaches the second bridge after the first sent, or the takeover during the
answer wait." \
 "Bridges={1, 2};Cmds={c1};MaxCrash=1;OrphanK=2;Trusting={1, 2};LossyClaims=TRUE" \
 "AnsweredMeansOnAir EndedDeleted ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete TxBound AnswerWaitHonoured DoneAgreement NoOrphan GoodNoDeadlock" "SingleTxPerReport"
$G ideal_2bridges "Two bridges that trust each other's notes (configured peers, or both named in the entries), reliable claims and
notes, ideal round timing, no radio refusals.
Expected: everything holds, SingleTxPerReport among it: no command goes out twice for one report." \
 "Bridges={1, 2};Cmds={c1};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;Trusting={1, 2};LossyNotes=FALSE;SyncRounds=TRUE" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete AnsweredMeansOnAir EndedDeleted TxBound AnswerWaitHonoured SingleTxPrompt SingleTxPerReport" ""
$G ideal_announced "As _ideal_2bridges, but the bridges know each other only by their announcements: a note is a hint.
Expected: no command goes out twice as long as the tag has not run it (SingleTxPrompt). SingleTxPerReport is violated:
when the tag ran the command and the app has not deleted the entries, the next entry draws a second send." \
 "Bridges={1, 2};Cmds={c1};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;LossyNotes=FALSE;SyncRounds=TRUE" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete AnsweredMeansOnAir EndedDeleted TxBound AnswerWaitHonoured SingleTxPrompt" "SingleTxPerReport"
$G ideal_mixed "The deployed mix: bridge 1 a Python or Android bridge that lists the ZephCore node as a peer, bridge 2 a ZephCore node
(patch 0091 and later), which has no peers; the entries name no bridge.
Expected: as _ideal_announced, since bridge 2 takes bridge 1's note as a hint." \
 "Bridges={1, 2};Cmds={c1};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;ZephCore={2};Trusting={1};LossyNotes=FALSE;SyncRounds=TRUE" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete AnsweredMeansOnAir EndedDeleted TxBound AnswerWaitHonoured SingleTxPrompt" "SingleTxPerReport"
$G ideal_mixed_old "As _ideal_mixed with the ZephCore node before patch 0091 (no claim round, no note).
Expected: SingleTxPrompt is violated without any loss: both transmit for every report (B5)." \
 "Bridges={1, 2};Cmds={c1};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;ZephCore={2};Trusting={1};ZcClaims=FALSE;LossyNotes=FALSE;SyncRounds=TRUE" \
 "" "SingleTxPrompt SingleTxPerReport"
$G ideal_early_takeover "As _ideal_2bridges with the runner-up before c16741e, which did not wait for the winner's answer wait, and
without the look before the send, which came later: with it the winner sees the runner-up's note and stays silent.
Expected: SingleTxPerReport is violated." \
 "Bridges={1, 2};Cmds={c1};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;Trusting={1, 2};StaleSend=TRUE;EarlyTakeover=TRUE;LossyNotes=FALSE;SyncRounds=TRUE" \
 "" "SingleTxPerReport"
$G hostile_note "Two honest bridges that know each other only by announcement and a stranger without a radio: an announced key,
\"command sent\" notes that are not true, forged kind 4243. Channels are good, so only the stranger can do harm.
Expected: he cannot suppress a command (NoOrphan, AnsweredMeansOnAir). He can make the app show \"sent\" and make a
bridge believe in a send of the group, which costs an answer wait: these two are violated." \
 "Bridges={1, 2};Evil={0};Cmds={c1};MaxN=2;OrphanK=2;GoodFrom=1;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;LossyNotes=FALSE;SyncRounds=TRUE" \
 "ExecIncreasing ConfirmedWasExecuted PairConfirms NoCmdTxAfterDelete EndedDeleted AnsweredMeansOnAir NoOrphan TxBound" "SentMeansOnAir RefMeansOnAir"
$G hostile_claim "As _hostile_note, and the stranger hears the tag: he also wins the claim round with a valid proof and never sends.
Expected: the honest runner-up still sends (NoOrphan, AnsweredMeansOnAir)." \
 "Bridges={1, 2};Evil={0};EvilClaims=TRUE;Cmds={c1};MaxN=2;OrphanK=2;GoodFrom=1;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;LossyNotes=FALSE;SyncRounds=TRUE" \
 "ExecIncreasing ConfirmedWasExecuted PairConfirms NoCmdTxAfterDelete EndedDeleted AnsweredMeansOnAir NoOrphan TxBound" ""
$G hostile_two "One honest bridge and two strangers' keys that both hear the tag and take the first two places.
Expected: NoOrphan is violated, the limit PROTOCOL.md 4.1 states (naming bridges in \`p' prevents it)." \
 "Bridges={2};Evil={0, 1};EvilClaims=TRUE;Cmds={c1};MaxN=2;OrphanK=2;GoodFrom=1;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;LossyNotes=FALSE;SyncRounds=TRUE" \
 "" "NoOrphan"
$G hostile_settles "As _hostile_note on the bridges before the hint rule: a note of any announced key settles the report.
Expected: the stranger suppresses the command (BR-4): AnsweredMeansOnAir and NoOrphan violated." \
 "Bridges={1, 2};Evil={0};Cmds={c1};MaxN=2;OrphanK=2;GoodFrom=1;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;AnyNoteSettles=TRUE;LossyNotes=FALSE;SyncRounds=TRUE" \
 "" "AnsweredMeansOnAir NoOrphan"
$G hostile_relay "As _hostile_note with the first draft of the hint rule, where a kind 4243 from a relay confirmed a hint (never released).
Expected: a hint and a forged 4243 suppress the command: AnsweredMeansOnAir violated." \
 "Bridges={1, 2};Evil={0};Cmds={c1};MaxN=2;OrphanK=2;GoodFrom=1;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;RelayConfirms=TRUE;LossyNotes=FALSE;SyncRounds=TRUE" \
 "" "AnsweredMeansOnAir"
$G replace "A replaced command: one bridge, two commands, deletions that get out late, radio refusals, a second copy of the report, a
stranger whose hints hold a command back. The owner replaces a command at any moment of its delivery.
Expected: everything holds: the older command never goes out once the bridge knows the newer one, and the newer one
gets its turn." \
 "Evil={0};MaxN=2;GoodFrom=4;Fallbacks=FALSE;AppAcks=FALSE;SecondCopy=TRUE;LossyDelPub=TRUE" \
 "NewestGoesOut NewerGetsItsTurn AnsweredMeansOnAir EndedDeleted ExecIncreasing NoCmdTxAfterDelete" ""
$G replace_stalesend "As _replace, a bridge without the look at the mailbox before the send.
Expected: NewestGoesOut violated (TLA-7)." \
 "Evil={0};MaxN=2;GoodFrom=4;Fallbacks=FALSE;AppAcks=FALSE;StaleSend=TRUE;SecondCopy=TRUE;LossyDelPub=TRUE" \
 "" "NewestGoesOut"
$G replace_firstseen "As _replace, the late path of the Python bridge up to 0.9.0: a late entry starts the entry seen first. The look before
the send is on, to see that it alone is not enough.
Expected: NewerGetsItsTurn violated (TLA-3): the old command is dropped and the newer one was never started." \
 "Evil={0};MaxN=2;GoodFrom=4;Fallbacks=FALSE;AppAcks=FALSE;FirstSeenLate={1};SecondCopy=TRUE;LossyDelPub=TRUE" \
 "" "NewerGetsItsTurn"
$G replace_earlyclose "As _replace, the Android bridge up to 0.8.0: a delivery that starts closes the report for the key.
Expected: AnsweredMeansOnAir violated (TLA-2): a refused or replaced command leaves the report closed." \
 "Evil={0};MaxN=2;GoodFrom=4;Fallbacks=FALSE;AppAcks=FALSE;EarlyClose={1};StaleSend=TRUE;SecondCopy=TRUE;LossyDelPub=TRUE" \
 "" "AnsweredMeansOnAir"
$G replace_forgetdel "As _replace with the web app up to 0.7.0: a deletion that did not get out is forgotten.
Expected: EndedDeleted violated (TLA-1)." \
 "Evil={0};MaxN=2;GoodFrom=4;Fallbacks=FALSE;AppAcks=FALSE;SecondCopy=TRUE;ForgetDel=TRUE;LossyDelPub=TRUE" \
 "" "EndedDeleted"
$G 3bridges "Three bridges, reliable claims, ideal round timing, notes may be lost, the radio may refuse; two reports.
Expected: TxBound holds (winner and runner-up; third place never sends); SingleTxPerReport is violated." \
 "Bridges={1, 2, 3};Cmds={c1};MaxN=2;GoodFrom=4;Fallbacks=FALSE;AppAcks=FALSE;Trusting={1, 2, 3};SyncRounds=TRUE" \
 "TxBound ExecIncreasing RefMeansOnAir SentMeansOnAir" "SingleTxPerReport"
$G 3bridges_lossy "As _3bridges with lost claims.
Expected: TxBound is violated (three bridges each believe they won). Only that is checked here." \
 "Bridges={1, 2, 3};Cmds={c1};MaxN=2;GoodFrom=4;Fallbacks=FALSE;AppAcks=FALSE;Trusting={1, 2, 3};LossyClaims=TRUE;SyncRounds=TRUE" \
 "" "TxBound"
$G timed "Timed (slot) entries, two bridges, one command, the code as it is (F10, F11 in).
Expected: everything holds, AnswerWaitHonoured and DoneAgreement among it." \
 "Bridges={1, 2};Cmds={c1};OrphanK=2;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;Trusting={1, 2};Timed=TRUE" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete AnswerWaitHonoured DoneAgreement NoOrphan GoodNoDeadlock" ""
$G timed_old "Regression: as _timed on the bridges before commit ba2b2ec (no F10, no F11).
Expected: AnswerWaitHonoured is violated (B6: an own timed send set no cmd_refs) and DoneAgreement (B23: a done
claim needed an own send)." \
 "Bridges={1, 2};Cmds={c1};OrphanK=2;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;Trusting={1, 2};AnyTxSetsRefs=FALSE;DoneNeedsOwnSend=TRUE;Timed=TRUE" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete NoOrphan GoodNoDeadlock" "AnswerWaitHonoured DoneAgreement"
$G restart_old "Regression: one bridge before commit ba2b2ec, one command, one restart.
Expected: AnswerWaitHonoured is violated (B25: cmd_refs are RAM and nothing waited after a start)." \
 "Cmds={c1};MaxCrash=1;OrphanK=2;AnyTxSetsRefs=FALSE;DoneNeedsOwnSend=TRUE" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete NoOrphan GoodNoDeadlock" "AnswerWaitHonoured"
$G console "The USB console command track on tag 0.12.0, one command, one bridge; channels never become good.
Expected: everything holds: the console leaves the pair and CMD_ACK alone." \
 "Cmds={c1};GoodFrom=6;ConsoleTrack=TRUE" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete AnswerWaitHonoured" ""
$G console_oldtag "Regression: the console command on a tag with firmware 0.11.x (it clears the remembered pair).
Expected: ExecIncreasing is violated: the command runs a second time from the next entry." \
 "Cmds={c1};GoodFrom=6;OldTag=TRUE;ConsoleTrack=TRUE" \
 "ConfirmedWasExecuted PairConfirms" "ExecIncreasing"
$G oldtag "A tag on firmware 0.11.x (one remembered pair, any other pair runs) with the new apps and a new bridge: the tag
that cannot be updated. Two controllers, two commands.
Expected: the app side holds (confirmed means executed, pair confirms, ended commands told). ExecIncreasing and
SupersededNeverRuns are violated: the old tag runs an older number after a newer one." \
 "Apps={a1, a2};RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;OldTag=TRUE;SYMMETRY=SymCmdsApps" \
 "ConfirmedWasExecuted PairConfirms SupersededTold EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete" "ExecIncreasing SupersededNeverRuns"
$G oldtag_1app "A tag on firmware 0.11.x with one new app and one new bridge, two commands, one bridge restart.
Expected: ExecIncreasing is violated: the first command's deletion reaches the bridge late, the second command
runs, then the first. The app side holds." \
 "MaxCrash=1;OldTag=TRUE;SYMMETRY=SymCmds" \
 "ConfirmedWasExecuted PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete" "ExecIncreasing"
$G oldbridge "Regression: two bridges before Python 0.9.0 / Android 0.8.0 with the new tag and app, one command.
Expected: ExecIncreasing and the app side hold. RefMeansOnAir is violated (B4: the loser believes the winner sent),
NoFallbackAfterDelete too (B10)." \
 "Bridges={1, 2};Cmds={c1};OrphanK=2;OldBridge={1, 2};StaleSend=TRUE;AnyTxSetsRefs=FALSE;DoneNeedsOwnSend=TRUE" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms EndedExecTold SentMeansOnAir NoCmdTxAfterDelete" "RefMeansOnAir NoFallbackAfterDelete"
$G oldzephcore "Regression: a ZephCore node before patch 0087 (no deletion memory, no deletion check, first seen) with the new
tag and app, two commands, one restart.
Expected: NoCmdTxAfterDelete is violated (B26) and ExecIncreasing still holds: the tag refuses the old command." \
 "MaxCrash=1;ZephCore={1};OldBridge={1};ZcClaims=FALSE;StaleSend=TRUE;AnyTxSetsRefs=FALSE;DoneNeedsOwnSend=TRUE;SYMMETRY=SymCmds" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir" "NoCmdTxAfterDelete NoFallbackAfterDelete RefMeansOnAir"
$G oldapp "Regression: two controllers on apps before 0.18.0 / 0.7.0 (confirm needs CMD_ACK, a claim means sent, no
superseded) with the new tag and bridge. Their random cmd_seq is not modelled (they pick like the new apps).
Expected: ConfirmedWasExecuted and ExecIncreasing hold; SentMeansOnAir, SupersededTold and EndedExecTold are
violated. PairConfirms is not listed: the model's app reads every published report in order, so an old app
misses CMD_ACK only when the answer report never reached the relays." \
 "Apps={a1, a2};RadioFails=FALSE;Fallbacks=FALSE;OldApp={a1, a2};SYMMETRY=SymCmdsApps" \
 "ConfirmedWasExecuted ExecIncreasing RefMeansOnAir NoCmdTxAfterDelete" "SentMeansOnAir SupersededTold EndedExecTold"
$G oldpwa "Regression: the web app up to 0.6.4 for replace (the old command's entries stay) with the new tag and bridge.
Expected: everything holds (the newest entry wins and the tag refuses the older number); the probe is violated." \
 "NoReplaceDelete={a1};SYMMETRY=SymCmds" \
 "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G lostdel "The fixed design when a deletion never reaches the relays the bridge reads. One bridge, two commands, a restart.
Expected: the safety invariants hold, ExecIncreasing among them; the probe is violated (the ended command runs)." \
 "MaxCrash=1;LossyDelPub=TRUE;SYMMETRY=SymCmds" \
 "AnsweredMeansOnAir NewestGoesOut NewerGetsItsTurn EndedDeleted ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G live "Liveness under weak fairness: a pending command is settled once channels are good. One bridge, one command.
Expected: holds. (No symmetry: TLC's symmetry reduction is unsound for temporal properties.)" \
 "Cmds={c1};MaxN=3;MaxCrash=1;OrphanK=2;GoodFrom=2;Fallbacks=FALSE;AppAcks=FALSE" \
 "" "" "Live" FairSpec
$G stale "LARGE, simulation only (see README): a Python bridge and a ZephCore node, two controllers, three command
instances, a restart, a reboot, lost claims, notes and deletions.
Expected: nothing violated in simulation." \
 "Bridges={1, 2};Apps={a1, a2};Cmds={c1, c2, c3};MaxCrash=1;MaxReboot=1;OrphanK=4;ZephCore={2};Trusting={1};LossyClaims=TRUE;LossyDelPub=TRUE" \
 "AnsweredMeansOnAir NewestGoesOut NewerGetsItsTurn EndedDeleted ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete TxBound GoodNoDeadlock" ""
