#!/bin/bash
# Run TLC on one configuration and compare the outcome with what the cfg expects.
#
#   ./run.sh <cfg without .cfg> [mode] [extra TLC arguments]
#
# Modes (TLC itself stops at the first violated invariant, so a single run hides the others):
#   (none)          one run with every invariant and property the cfg expects to hold, then one run
#                   for each invariant the cfg expects to be violated (those stop at the violation)
#   -each           one run per invariant and property, each alone (with TypeOK)
#   -only A[,B...]  one run with just these
#   -all            one run with everything the cfg lists
#
# In a cfg, the names after a line "\* EXPECT-FAIL" (inside INVARIANTS or PROPERTIES) are the ones
# expected to be violated. Every run prints one line:
#   RESULT <cfg> <names> expect=<holds|fails> got=<holds|VIOLATED name|incomplete ...> ok|UNEXPECTED
# and the exit status is 0 only when every run came out as expected. The full TLC output of each run,
# with the counterexample, is kept in $TLC_OUT (default ./out).
#
#   ./run.sh CommandDelivery_fixed
#   ./run.sh CommandDelivery_fixed -only ExecIncreasing
#   ./run.sh CommandDelivery_stale -simulate num=200000 -depth 60
#
# Environment: JAVA, TLC_HEAP (4g), TLC_WORKERS (auto), TLC_META (where TLC keeps its state files;
# a temporary directory, removed after each run), TLC_OUT (./out), TLC_TIMEOUT (seconds per run,
# 0 = none), TLC_MIN_FREE_GB (4: a run is stopped when the disk of TLC_META has less free).
# The module is the part of the cfg name before the first underscore.
set -u
cd "$(dirname "$0")" || exit 2
JAVA=${JAVA:-/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home/bin/java}
[ -x "$JAVA" ] || JAVA=java
[ $# -ge 1 ] || { sed -n '2,24p' "$0"; exit 2; }
cfg=${1%.cfg}; shift
[ -f "$cfg.cfg" ] || { echo "no such cfg: $cfg.cfg" >&2; exit 2; }
mod=${cfg%%_*}
mode=split; only=""
case "${1:-}" in
    -each) mode=each; shift ;;
    -all)  mode=all; shift ;;
    -only) mode=only; only=${2:?-only needs a name}; shift 2 ;;
esac
out=${TLC_OUT:-out}; mkdir -p "$out"
if [ -n "${TLC_META:-}" ]; then mkdir -p "$TLC_META"; tmp=$(mktemp -d "$TLC_META/tlc.XXXXXX")
else tmp=$(mktemp -d "${TMPDIR:-/tmp}/libretag-tlc.XXXXXX"); fi
jpid=""
trap '[ -n "$jpid" ] && kill "$jpid" 2>/dev/null; rm -rf "$tmp"' EXIT
trap 'exit 130' INT TERM

# "<I|P> <hold|fail> <name>" for every invariant and property of the cfg
names=$(awk '
    /^INVARIANTS?[ \t]*$/ {sec = "I"; ex = "hold"; next}
    /^PROPERT(Y|IES)[ \t]*$/ {sec = "P"; ex = "hold"; next}
    /^[A-Z_]+[ \t]*$/ {sec = ""; next}
    sec != "" && /EXPECT-FAIL/ {ex = "fail"; next}
    sec != "" && /^[ \t]+[A-Za-z]/ {print sec, ex, $1}' "$cfg.cfg")
header=$(awk '/^(INVARIANTS?|PROPERT(Y|IES))[ \t]*$/ {exit} {print}' "$cfg.cfg")
kind_of() { echo "$names" | awk -v n="$1" '$3 == n {print $1; exit}'; }
exp_of()  { echo "$names" | awk -v n="$1" '$3 == n {print $2; exit}'; }

free_gb() { df -g "$tmp" | awk 'NR == 2 {print $4}'; }

bad=0
# run_one <label> <expect: hold|fail|mixed> <name>... : one TLC run with these names (plus TypeOK)
run_one() {
    local label=$1 expect=$2; shift 2
    local c="$tmp/run.cfg" log="$out/$cfg-$label.log" inv="" prop="" n k
    for n in "$@"; do
        k=$(kind_of "$n")
        [ -n "$k" ] || { echo "RESULT $cfg $n: not in $cfg.cfg" ; bad=1; return; }
        if [ "$k" = P ]; then prop="$prop $n"; else inv="$inv $n"; fi
    done
    { echo "$header"; echo INVARIANTS
      [ -n "$(kind_of TypeOK)" ] && echo "    TypeOK"
      for n in $inv; do [ "$n" = TypeOK ] || echo "    $n"; done
      if [ -n "$prop" ]; then echo PROPERTIES; for n in $prop; do echo "    $n"; done; fi
    } > "$c"
    if [ "$(free_gb)" -lt "${TLC_MIN_FREE_GB:-4}" ]; then
        echo "RESULT $cfg $* expect=$expect got=not-run (under ${TLC_MIN_FREE_GB:-4} GB free) UNEXPECTED"; bad=1; return
    fi
    local t0=$SECONDS why=""
    "$JAVA" -XX:+UseParallelGC -Xmx"${TLC_HEAP:-4g}" -cp tools/tla2tools.jar tlc2.TLC -deadlock -noGenerateSpecTE \
        -workers "${TLC_WORKERS:-auto}" -metadir "$tmp/meta" -config "$c" ${extra[@]+"${extra[@]}"} "$mod.tla" > "$log" 2>&1 &
    jpid=$!
    while kill -0 "$jpid" 2>/dev/null; do
        sleep 2
        if [ "${TLC_TIMEOUT:-0}" -gt 0 ] && [ $((SECONDS - t0)) -ge "${TLC_TIMEOUT:-0}" ]; then why="timeout ${TLC_TIMEOUT}s"; kill "$jpid" 2>/dev/null; break; fi
        if [ "$(free_gb)" -lt "${TLC_MIN_FREE_GB:-4}" ]; then why="disk under ${TLC_MIN_FREE_GB:-4} GB"; kill "$jpid" 2>/dev/null; break; fi
    done
    wait "$jpid" 2>/dev/null; jpid=""
    rm -rf "$tmp/meta"
    local got stats viol verdict
    stats=$(grep -E 'distinct states found' "$log" | tail -1 | sed -E 's/^([0-9]+) states generated, ([0-9]+) distinct states found.*/distinct=\2/')
    [ -n "$stats" ] || stats=$(grep -E '^Progress: [0-9]+ states checked' "$log" | tail -1 | sed -E 's/^Progress: ([0-9]+) states checked, ([0-9]+) traces.*/checked=\1 traces=\2/')
    [ -n "$stats" ] || stats=$(grep -E '^Progress' "$log" | tail -1 | sed -E 's/.* ([0-9,]+) distinct states found.*/distinct>=\1/')
    viol=$(grep -E '^Error: Invariant .* is violated|^Error: Temporal propert(y .* was|ies were) violated|^Error: Action property .* is violated' "$log" | head -1)
    if [ -n "$viol" ]; then
        n=$(echo "$viol" | sed -E 's/^Error: Invariant (.*) is violated.*/\1/; s/^Error: Temporal property (.*) was violated.*/\1/; s/^Error: Temporal properties were violated.*/a temporal property/')
        got="VIOLATED $n"
    elif grep -q 'Model checking completed. No error has been found' "$log"; then got="holds"
    elif [ -n "$why" ] && [ "$sim" = 1 ] && [ "${why%% *}" = timeout ]; then got="no violation (simulation, stopped by the timeout, not a proof)"
    elif [ -n "$why" ]; then got="incomplete ($why, nothing violated so far)"
    elif grep -qE '^Error:|Exception' "$log"; then got="error ($(grep -E '^Error:' "$log" | head -1 | cut -c1-90))"
    elif grep -q 'The number of states generated' "$log" || grep -q 'Finished in' "$log"; then got="no violation (simulation, not a proof)"
    else got="incomplete (TLC stopped)"; fi
    case "$expect:$got" in
        hold:holds|fail:VIOLATED*) verdict=ok ;;
        hold:no\ violation*) verdict="ok (simulation)" ;;
        mixed:*) verdict="" ;;
        *) verdict=UNEXPECTED; bad=1 ;;
    esac
    echo "RESULT $cfg $* expect=$( [ "$expect" = hold ] && echo holds || { [ "$expect" = fail ] && echo fails || echo mixed; } ) got=$got $stats time=$((SECONDS - t0))s $verdict  [$log]"
}

extra=("$@")
sim=0; for x in ${extra[@]+"${extra[@]}"}; do [ "$x" = -simulate ] && sim=1; done
case $mode in
    split)
        holds=$(echo "$names" | awk '$2 == "hold" && $3 != "TypeOK" {print $3}')
        fails=$(echo "$names" | awk '$2 == "fail" {print $3}')
        # shellcheck disable=SC2086
        if [ -n "$holds" ]; then run_one holds hold $holds; elif [ -z "$fails" ]; then run_one holds hold TypeOK; fi
        for n in $fails; do run_one "$n" fail "$n"; done ;;
    each)
        for n in $(echo "$names" | awk '$3 != "TypeOK" {print $3}'); do run_one "$n" "$(exp_of "$n")" "$n"; done ;;
    only)
        # shellcheck disable=SC2086
        set -- ${only//,/ }
        e=""; for n in "$@"; do x=$(exp_of "$n"); [ -z "$e" ] && e=$x; [ "$e" = "$x" ] || e=mixed; done
        run_one "only-$1$( [ $# -gt 1 ] && echo "+$(($# - 1))" )" "${e:-hold}" "$@" ;;
    all)
        # shellcheck disable=SC2046
        run_one all mixed $(echo "$names" | awk '$3 != "TypeOK" {print $3}') ;;
esac
exit $bad
