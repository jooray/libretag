#!/bin/bash
G="$(cd "$(dirname "$0")" && pwd)/gen_cd.sh"
SAFE="ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete"
SAFEZ="ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete"
LIVE="NoOrphan GoodNoDeadlock"
IDEAL="Bridges={1, 2};Cmds={c1};MaxN=3;GoodFrom=5;RadioFails=FALSE;LossyNotes=FALSE;SyncRounds=TRUE;Fallbacks=FALSE"
OLDB="AnyTxSetsRefs=FALSE;DoneNeedsOwnSend=TRUE"
$G fixed "The fixed design: tag 0.12.0, app 0.18.0, one Python or Android bridge, two commands, one bridge restart, radio
refusals, fallback floods; channels good from report 3.
Expected: everything holds, AnswerWaitHonoured across the restart too (F10). The probe is violated: a deletion can
lose the race against the report, then the ended command runs and the app says so." \
 "MaxCrash=1;SYMMETRY=SymCmds" "$SAFE SingleTxPerReport AnswerWaitHonoured DoneAgreement GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G fixed_reboot "As _fixed with a tag reboot (the counter jumps) and no bridge restart.
Expected: everything holds; NoOrphan with the corrected bound (06-tlc.md)." \
 "MaxReboot=1;SYMMETRY=SymCmds" "$SAFE SingleTxPerReport AnswerWaitHonoured DoneAgreement GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G fixed_zephcore "The ZephCore node as it is now (patches 0087, 0089): no claim round, no note, RAM only, every command entry
checked with the relays, deletion ring, newest wins. One node, two commands, one restart.
Expected: NoCmdTxAfterDelete and NoFallbackAfterDelete hold (06-tlc.md: the restart forgot the deletion) and
AnswerWaitHonoured too (F10). RefMeansOnAir is violated (B8: an abandoned frame counts as sent; F12)." \
 "ZephCore={1};MaxCrash=1;SYMMETRY=SymCmds" "$SAFEZ SingleTxPerReport AnswerWaitHonoured GoodNoDeadlock" "RefMeansOnAir Probe_EndedNeverExecuted"
$G fixed_2apps "Two controllers (owner and control share, or phone and web app) on the fixed design, one bridge, three command
instances (two commands and one requeue). No radio refusals, fallbacks or ACKs (state space).
Expected: everything holds. (NoOrphan for two controllers is in _orphan_2apps: four reports are too few here.)" \
 "Apps={a1, a2};Cmds={c1, c2, c3};OrphanK=4;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;SYMMETRY=SymCmdsApps" "$SAFE GoodNoDeadlock" ""
$G probe_2apps "Two controllers and a ZephCore node (no durable uplink: a report it heard may never reach the relays), three
command instances, three reports, channels never good.
Expected: the probe is violated: an app calls a command superseded that the tag had executed, because the answer
report never reached the relays and a newer command ran. Only the probe is checked here." \
 "Apps={a1, a2};Cmds={c1, c2, c3};ZephCore={1};MaxN=3;GoodFrom=5;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;SYMMETRY=SymCmdsApps" "" "Probe_SupersededButRan"
$G orphan "No orphaned command: one Python or Android bridge, two commands, a restart, radio refusals and fallbacks during
report 1, channels good from report 2.
Expected: NoOrphan holds with OrphanK = 3 (a replaced command needs one report more than a single one)." \
 "MaxCrash=1;GoodFrom=2;OrphanK=3;SYMMETRY=SymCmds" "NoOrphan GoodNoDeadlock ExecIncreasing" ""
$G orphan_zephcore "As _orphan with a ZephCore node.
Expected: NoOrphan holds with OrphanK = 3." \
 "ZephCore={1};MaxCrash=1;GoodFrom=2;OrphanK=3;SYMMETRY=SymCmds" "NoOrphan GoodNoDeadlock ExecIncreasing" ""
$G orphan_2apps "Two controllers, two commands, one bridge, five reports, channels good from report 3.
Expected: NoOrphan holds with OrphanK = 3: both commands are settled (confirmed or superseded) within three good
reports." \
 "Apps={a1, a2};MaxN=5;OrphanK=3;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;Requeue=FALSE;SYMMETRY=SymCmdsApps" "NoOrphan GoodNoDeadlock ExecIncreasing" ""
$G fixed_2bridges "Two Python or Android bridges on the fixed design, one command, claims and notes may be lost, one restart.
Expected: the safety invariants hold, AnswerWaitHonoured and DoneAgreement too. SingleTxPerReport is violated: a lost
claim or note, a late entry that reaches the second bridge after the first sent, or the takeover during the
answer wait." \
 "Bridges={1, 2};Cmds={c1};LossyClaims=TRUE;MaxCrash=1;OrphanK=2" "$SAFE TxBound AnswerWaitHonoured DoneAgreement $LIVE" "SingleTxPerReport"
$G ideal_2bridges "Two Python or Android bridges with reliable claims and notes, ideal round timing (entries reach both before a
round ends), a radio that never refuses, no restart; packets on air and relay deliveries may still be lost.
Expected: SingleTxPrompt holds (one bridge sends at once). SingleTxPerReport is violated: when the entry for n + 1 is
the retry, the winner waits 8 s and the runner-up takes over after 5.5 s, so both send." \
 "$IDEAL" "$SAFE SingleTxPrompt TxBound AnswerWaitHonoured" "SingleTxPerReport"
$G ideal_mixed "As _ideal_2bridges with bridge 2 a ZephCore node as it is now (no claim, no note).
Expected: SingleTxPrompt is violated without any loss: both transmit for every report (B5; F12 would fix it)." \
 "$IDEAL;ZephCore={2}" "$SAFE TxBound" "SingleTxPrompt SingleTxPerReport"
$G ideal_mixed_f12 "As _ideal_mixed with F12 (not implemented): the ZephCore node claims, publishes the note and yields.
Expected: SingleTxPrompt and RefMeansOnAir hold." \
 "$IDEAL;ZephCore={2};ZcClaims=TRUE" "$SAFE SingleTxPrompt TxBound" "SingleTxPerReport"
$G 3bridges "Three bridges, reliable claims, ideal round timing, notes may be lost, the radio may refuse; two reports.
Expected: TxBound holds (winner and runner-up; third place never sends); SingleTxPerReport is violated." \
 "Bridges={1, 2, 3};Cmds={c1};MaxN=2;GoodFrom=4;SyncRounds=TRUE;Fallbacks=FALSE;AppAcks=FALSE" "TxBound ExecIncreasing RefMeansOnAir SentMeansOnAir" "SingleTxPerReport"
$G 3bridges_lossy "As _3bridges with lost claims.
Expected: TxBound is violated (three bridges each believe they won). Only that is checked here." \
 "Bridges={1, 2, 3};Cmds={c1};MaxN=2;GoodFrom=4;SyncRounds=TRUE;Fallbacks=FALSE;AppAcks=FALSE;LossyClaims=TRUE" "" "TxBound"
$G timed "Timed (slot) entries, two bridges, one command, the code as it is (F10, F11 in).
Expected: everything holds, AnswerWaitHonoured and DoneAgreement among it." \
 "Bridges={1, 2};Cmds={c1};Timed=TRUE;OrphanK=2;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE" "$SAFE AnswerWaitHonoured DoneAgreement $LIVE" ""
$G timed_old "Regression: as _timed on the bridges before commit ba2b2ec (no F10, no F11).
Expected: AnswerWaitHonoured is violated (B6: an own timed send set no cmd_refs) and DoneAgreement (B23: a done
claim needed an own send)." \
 "Bridges={1, 2};Cmds={c1};Timed=TRUE;OrphanK=2;RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;$OLDB" "$SAFE $LIVE" "AnswerWaitHonoured DoneAgreement"
$G restart_old "Regression: one bridge before commit ba2b2ec, one command, one restart.
Expected: AnswerWaitHonoured is violated (B25: cmd_refs are RAM and nothing waited after a start)." \
 "Cmds={c1};MaxCrash=1;OrphanK=2;$OLDB" "$SAFE $LIVE" "AnswerWaitHonoured"
$G console "The USB console command track on tag 0.12.0, one command, one bridge; channels never become good.
Expected: everything holds: the console leaves the pair and CMD_ACK alone." \
 "Cmds={c1};ConsoleTrack=TRUE;GoodFrom=6" "$SAFE AnswerWaitHonoured" ""
$G console_oldtag "Regression: the console command on a tag with firmware 0.11.x (it clears the remembered pair).
Expected: ExecIncreasing is violated: the command runs a second time from the next entry." \
 "Cmds={c1};ConsoleTrack=TRUE;OldTag=TRUE;GoodFrom=6" "ConfirmedWasExecuted PairConfirms" "ExecIncreasing"
$G oldtag "A tag on firmware 0.11.x (one remembered pair, any other pair runs) with the new apps and a new bridge: the tag
that cannot be updated. Two controllers, two commands.
Expected: the app side holds (confirmed means executed, pair confirms, ended commands told). ExecIncreasing and
SupersededNeverRuns are violated: the old tag runs an older number after a newer one." \
 "OldTag=TRUE;Apps={a1, a2};RadioFails=FALSE;Fallbacks=FALSE;AppAcks=FALSE;SYMMETRY=SymCmdsApps" "ConfirmedWasExecuted PairConfirms SupersededTold EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete" "ExecIncreasing SupersededNeverRuns"
$G oldtag_1app "A tag on firmware 0.11.x with one new app and one new bridge, two commands, one bridge restart.
Expected: ExecIncreasing is violated: the first command's deletion reaches the bridge late, the second command
runs, then the first. The app side holds." \
 "OldTag=TRUE;MaxCrash=1;SYMMETRY=SymCmds" "ConfirmedWasExecuted PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir RefMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete" "ExecIncreasing"
$G oldbridge "Regression: two bridges before Python 0.9.0 / Android 0.8.0 with the new tag and app, one command.
Expected: ExecIncreasing and the app side hold. RefMeansOnAir is violated (B4: the loser believes the winner sent),
NoFallbackAfterDelete too (B10)." \
 "Bridges={1, 2};OldBridge={1, 2};Cmds={c1};OrphanK=2;$OLDB" "ConfirmedWasExecuted ExecIncreasing PairConfirms EndedExecTold SentMeansOnAir NoCmdTxAfterDelete" "RefMeansOnAir NoFallbackAfterDelete"
$G oldzephcore "Regression: a ZephCore node before patch 0087 (no deletion memory, no deletion check, first seen) with the new
tag and app, two commands, one restart.
Expected: NoCmdTxAfterDelete is violated (B26) and ExecIncreasing still holds: the tag refuses the old command." \
 "ZephCore={1};OldBridge={1};MaxCrash=1;$OLDB;SYMMETRY=SymCmds" "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir" "NoCmdTxAfterDelete NoFallbackAfterDelete RefMeansOnAir"
$G oldapp "Regression: two controllers on apps before 0.18.0 / 0.7.0 (confirm needs CMD_ACK, a claim means sent, no
superseded) with the new tag and bridge. Their random cmd_seq is not modelled (they pick like the new apps).
Expected: ConfirmedWasExecuted and ExecIncreasing hold; SentMeansOnAir, SupersededTold and EndedExecTold are
violated. PairConfirms is not listed: the model's app reads every published report in order, so an old app
misses CMD_ACK only when the answer report never reached the relays." \
 "Apps={a1, a2};OldApp={a1, a2};RadioFails=FALSE;Fallbacks=FALSE;SYMMETRY=SymCmdsApps" "ConfirmedWasExecuted ExecIncreasing RefMeansOnAir NoCmdTxAfterDelete" "SentMeansOnAir SupersededTold EndedExecTold"
$G oldpwa "Regression: the web app up to 0.6.4 for replace (the old command's entries stay) with the new tag and bridge.
Expected: everything holds (the newest entry wins and the tag refuses the older number); the probe is violated." \
 "NoReplaceDelete={a1};SYMMETRY=SymCmds" "$SAFE GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G lostdel "The fixed design when a deletion never reaches the relays the bridge reads. One bridge, two commands, a restart.
Expected: the safety invariants hold, ExecIncreasing among them; the probe is violated (the ended command runs)." \
 "LossyDelPub=TRUE;MaxCrash=1;SYMMETRY=SymCmds" "$SAFE GoodNoDeadlock" "Probe_EndedNeverExecuted"
$G live "Liveness under weak fairness: a pending command is settled once channels are good. One bridge, one command.
Expected: holds. (No symmetry: TLC's symmetry reduction is unsound for temporal properties.)" \
 "Cmds={c1};MaxN=3;GoodFrom=2;OrphanK=2;MaxCrash=1;Fallbacks=FALSE;AppAcks=FALSE" "" "" "Live" FairSpec
$G stale "LARGE, simulation only (see README): a Python bridge and a ZephCore node, two controllers, three command
instances, a restart, a reboot, lost claims, notes and deletions.
Expected: nothing violated in simulation." \
 "Bridges={1, 2};ZephCore={2};Apps={a1, a2};Cmds={c1, c2, c3};MaxCrash=1;MaxReboot=1;LossyClaims=TRUE;LossyDelPub=TRUE;OrphanK=4" "ConfirmedWasExecuted ExecIncreasing PairConfirms SupersededTold SupersededNeverRuns EndedExecTold SentMeansOnAir NoCmdTxAfterDelete NoFallbackAfterDelete TxBound GoodNoDeadlock" ""
