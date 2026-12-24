#!/bin/bash
# gen_cd.sh <name> "<comment>" "<overrides: K=V;K=V>" "<hold invs>" "<fail invs>" [props] [spec]
# writes CommandDelivery_<name>.cfg from the defaults below
cd "$(dirname "$0")/.." || exit 1
name=$1; comment=$2; over=$3; holds=$4; fails=$5; props=${6:-}; spec=${7:-Spec}
keys="Bridges Evil EvilClaims Apps Cmds MaxN Ahead MaxCrash MaxReboot OrphanK GoodFrom RadioFails Fallbacks AppAcks OldTag ConsoleTrack ZephCore Trusting OldBridge ZcClaims EarlyClose FirstSeenLate StaleSend EarlyTakeover AnyNoteSettles RelayConfirms SecondCopy AnyTxSetsRefs DoneNeedsOwnSend LossyClaims LossyNotes SyncRounds Timed OldApp NoReplaceDelete ForgetDel SeenRule Requeue LossyDelPub"
def() { case $1 in
 Bridges) echo "{1}";; Evil) echo "{}";; EvilClaims) echo FALSE;; Apps) echo "{a1}";; Cmds) echo "{c1, c2}";;
 MaxN) echo 4;; Ahead) echo 2;; MaxCrash) echo 0;; MaxReboot) echo 0;; OrphanK) echo 3;; GoodFrom) echo 3;;
 RadioFails) echo TRUE;; Fallbacks) echo TRUE;; AppAcks) echo TRUE;; OldTag) echo FALSE;;
 ConsoleTrack) echo FALSE;; ZephCore) echo "{}";; Trusting) echo "{}";; OldBridge) echo "{}";;
 ZcClaims) echo TRUE;; EarlyClose) echo "{}";; FirstSeenLate) echo "{}";; StaleSend) echo FALSE;;
 EarlyTakeover) echo FALSE;; AnyNoteSettles) echo FALSE;; RelayConfirms) echo FALSE;; SecondCopy) echo FALSE;;
 AnyTxSetsRefs) echo TRUE;; DoneNeedsOwnSend) echo FALSE;; LossyClaims) echo FALSE;; LossyNotes) echo TRUE;;
 SyncRounds) echo FALSE;; Timed) echo FALSE;; OldApp) echo "{}";; NoReplaceDelete) echo "{}";;
 ForgetDel) echo FALSE;; SeenRule) echo TRUE;; Requeue) echo TRUE;; LossyDelPub) echo FALSE;;
 esac; }
f=CommandDelivery_$name.cfg
{
  echo "$comment" | sed 's/^/\\* /'
  echo "SPECIFICATION $spec"
  echo "CONSTANTS"
  echo "    None = None"
  echo "    Console = Console"
  for k in $keys; do
    v=$(echo "$over" | tr ';' '\n' | sed -n "s/^ *$k *= *//p" | tail -1)
    [ -n "$v" ] || v=$(def $k)
    echo "    $k = $v"
  done
  sym=$(echo "$over" | tr ';' '\n' | sed -n "s/^ *SYMMETRY *= *//p" | tail -1)
  [ -n "$sym" ] && echo "SYMMETRY $sym"
  con=$(echo "$over" | tr ';' '\n' | sed -n "s/^ *CONSTRAINT *= *//p" | tail -1)
  [ -n "$con" ] && echo "CONSTRAINT $con"
  echo "INVARIANTS"
  echo "    TypeOK"
  for i in $holds; do echo "    $i"; done
  if [ -n "$fails" ]; then echo "\\* EXPECT-FAIL"; for i in $fails; do echo "    $i"; done; fi
  if [ -n "$props" ]; then echo "PROPERTIES"; for i in $props; do echo "    $i"; done; fi
} > $f
echo wrote $f
