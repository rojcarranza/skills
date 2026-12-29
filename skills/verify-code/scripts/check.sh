#!/bin/sh
# The check of the verify-code skill: runs the check of every rule in proofs/RULES.md, and passes a
# rule only when every part its tool needs is there and succeeds.
#
#   check.sh [rule]...   check every rule, or only the ones named
#   check.sh changed     name the rules whose covered files changed since they were last checked
#
# Run it from anywhere inside the project. What a rule needs, by its tool:
#   Lean   proofs/Rules/R1.lean with "theorem R1", and proofs/cases/R1.txt (one case a line),
#          R1.lean and R1.sh, which answer each case with one line
#   TLA+   proofs/tla/R2.cfg, R2.broken.cfg and the spec, and proofs/cases/R2.sh, which replays
#          the broken order on the shipped code
#   Run    proofs/cases/R3.sh, which drives the running app and saves what it saw under
#          $VERIFY_EVIDENCE, and proofs/run/health.sh; launch.sh and cleanup.sh where it starts
#   Test   proofs/cases/R4.sh, which runs a bounded check, a property test or a prover
#
# Needs Git, curl and, for TLA+, Java 11 or newer. Lean and the TLA+ tools are fetched once into
# VERIFY_TOOLS, by default ~/.cache/verify-code, and checked against the hashes below.
# It writes under proofs/ only what Lean's build and proofs/evidence/ hold, and never commits.
# Exit 0 means every rule asked for passed, 1 refused, 2 the check could not judge.
# For "changed", 1 means a listed rule was touched.
set -eu

ELAN_VERSION=4.5.0
# 1.8.0 is rebuilt in place upstream, so its hash changes; 1.7.4 stays as it is.
TLA_VERSION=1.7.4
TLA_SHA256=936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88
# What Lean's own library rests on. sorry and native_decide add others.
ALLOWED_AXIOMS="propext Classical.choice Quot.sound"

stop() { echo "check: $*" >&2; exit 2; }

top=$(git rev-parse --show-toplevel) || stop "this is not a Git repository"
cd "$top" || stop "cannot enter $top"
[ -f proofs/RULES.md ] || stop "proofs/RULES.md is missing, so there is no rule to check"
tools=${VERIFY_TOOLS:-${XDG_CACHE_HOME:-$HOME/.cache}/verify-code}
# Git Bash on Windows also takes a path such as C:\cache.
case "$tools" in /* | [A-Za-z]:*) ;; *) tools=$PWD/$tools ;; esac
# macOS's mktemp ignores TMPDIR unless it is given a path, and a sandbox may allow no other temporary folder.
work=$(mktemp -d "${TMPDIR:-/tmp}/check.XXXXXX") || stop "cannot make a temporary folder in ${TMPDIR:-/tmp}"
work=$(cd "$work" && pwd)
launched=""
# The app is stopped whatever ends the check, a failed step or an interrupt included.
stop_app() {
  [ -n "$launched" ] || return 0
  launched=""
  sh proofs/run/cleanup.sh >>"$log" 2>&1 </dev/null
}
trap 'stop_app || echo "check: proofs/run/cleanup.sh failed; see $log" >&2; rm -rf "$work"' EXIT
trap 'exit 2' HUP INT TERM

# Two checks may start at once on a new computer, so each fetches under a name of its own.
fetch() { # url sha256 file
  mkdir -p "$(dirname "$3")"
  curl -fsSL --retry 2 -o "$3.$$" "$1" || { why="could not download $1"; return 1; }
  # From standard input: for a file whose name holds a backslash, sha256sum puts one before the hash too.
  if command -v sha256sum >/dev/null; then sum=$(sha256sum <"$3.$$"); else sum=$(shasum -a 256 <"$3.$$"); fi
  [ "${sum%% *}" = "$2" ] || { rm -f "$3.$$"; why="$1 does not match its pinned hash"; return 1; }
  mv "$3.$$" "$3" || { why="could not write $3"; return 1; }
}

lean_ready=""
need_lean() {
  [ -z "$lean_ready" ] || return 0
  if ! command -v lake >/dev/null; then
    export ELAN_HOME="$tools/elan"
    PATH="$ELAN_HOME/bin:$PATH"
    if [ ! -x "$ELAN_HOME/bin/lake" ]; then
      case "$(uname -s)-$(uname -m)" in
        Linux-x86_64) build=x86_64-unknown-linux-gnu sum=797beeb1244d07a6887942f85b32b5c03339c5a69adbb24ffa6ca747eb6bd5e4 ;;
        Linux-aarch64) build=aarch64-unknown-linux-gnu sum=bcbd317af7c5b6a14c55cbaa601045f4bd2513ec36ae38cc0764bd894e270695 ;;
        Darwin-arm64) build=aarch64-apple-darwin sum=168e74a381e01c4d6d322f04dc72ab08fec416cbfb3aaa7805f209231f61acf6 ;;
        Darwin-x86_64) build=x86_64-apple-darwin sum=bc2d0b6e303237480fe03080469f758748775a3f84d84c979e6ecce0517f425e ;;
        *) why="no pinned Lean installer for this system; install elan and run the check again"; return 1 ;;
      esac
      fetch "https://github.com/leanprover/elan/releases/download/v$ELAN_VERSION/elan-$build.tar.gz" "$sum" "$work/elan.tar.gz" || return 1
      mkdir -p "$tools"
      { tar -xzf "$work/elan.tar.gz" -C "$work" &&
        ELAN_HOME="$ELAN_HOME.$$" "$work/elan-init" -y --no-modify-path --default-toolchain none; } >"$work/elan.log" 2>&1 ||
        { why="Lean's installer failed: $(tail -1 "$work/elan.log")"; return 1; }
      if [ -x "$ELAN_HOME/bin/lake" ]; then rm -rf "$ELAN_HOME.$$"
      else mv "$ELAN_HOME.$$" "$ELAN_HOME" || { why="could not write $ELAN_HOME"; return 1; }
      fi
    fi
  fi
  [ -f proofs/lean-toolchain ] || { why="proofs/lean-toolchain is missing, so no Lean version is pinned"; return 1; }
  (cd proofs && lake env true) >"$work/lake.log" 2>&1 || { why="Lean could not start: $(tail -1 "$work/lake.log")"; return 1; }
  # Reads the compiled proof as data. The project's own files are not run here, so nothing they
  # define can change what this prints.
  cat >"$work/Audit.lean" <<'LEAN'
import Lean
open Lean

partial def visit (env : Environment) (n : Name) : StateM (NameSet × Array Name) Unit := do
  if (← get).1.contains n then return
  modify fun (seen, found) => (seen.insert n, found)
  let some c := env.find? n | modify fun (seen, found) => (seen, found.push n)
  if c matches .axiomInfo _ then modify fun (seen, found) => (seen, found.push n)
  let mut used := c.type.getUsedConstants
  if let some v := c.value? (allowOpaque := true) then used := used ++ v.getUsedConstants
  if let .inductInfo i := c then used := used ++ i.ctors.toArray
  for m in used do visit env m

def main (args : List String) : IO UInt32 := do
  let rule := args[0]!.toName
  let allowed := args.tail.map String.toName
  let env ← importModules #[{ module := `Rules ++ rule }] {}
  let ours (n : Name) : Bool := match env.getModuleIdxFor? n with
    | some i => env.header.moduleNames[i.toNat]!.getRoot == `Rules
    | none => false
  -- Lean itself gives each type with two or more constructors a faster ctorIdx.
  let leansOwn (n other : Name) : Bool := (isCtorIdxCore? env n).isSome && other == n ++ `_impl
  let bad (why : String) : IO UInt32 := do IO.println s!"bad {why}"; return 1
  let some c := env.find? rule | bad s!"no theorem is named {rule}"
  unless c matches .thmInfo _ do return ← bad s!"{rule} is not a theorem"
  let (_, _, axioms) := (visit env rule).run ({}, #[])
  if axioms.contains ``sorryAx then return ← bad "the proof is unfinished (sorry)"
  let extra := axioms.filter (!allowed.contains ·)
  unless extra.isEmpty do return ← bad s!"it rests on {", ".intercalate (extra.toList.map toString)}, which nobody proved"
  unless c.type.getUsedConstants.any ours do
    return ← bad "its statement names none of the project's own definitions in proofs/Rules"
  for name in env.header.moduleNames, data in env.header.moduleData do
    if name.getRoot == `Rules then
      for n in data.constNames do
        if (Compiler.getImplementedBy? env n).any (!leansOwn n ·) || isExtern env n then
          return ← bad s!"{n} runs other code than the code that is proved"
  IO.println s!"ok {if axioms.isEmpty then "nothing" else ", ".intercalate (axioms.toList.map toString)}"
  return 0
LEAN
  lean_ready=yes
}

jar=""
need_tla() {
  [ -z "$jar" ] || return 0
  java -version >"$work/java.log" 2>&1 || { why="Java is missing; TLA+ needs Java 11 or newer"; return 1; }
  file=$tools/tla2tools-$TLA_VERSION.jar
  [ -f "$file" ] || fetch "https://github.com/tlaplus/tlaplus/releases/download/v$TLA_VERSION/tla2tools.jar" "$TLA_SHA256" "$file" || return 1
  # Each set of seen states in this TLC opens a port for TLC on other computers, which nothing here uses and
  # Claude Code's sandbox refuses on a Mac. This start of TLC gives it one that never opens. Java compiles it
  # on the way, which a Java without a compiler cannot, so there TLC starts as it is.
  cat >"$work/NoPort.java" <<'JAVA'
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.rmi.server.RMISocketFactory;
import java.util.concurrent.locks.LockSupport;

class NoPort {
  public static void main(String[] args) throws Exception {
    RMISocketFactory.setSocketFactory(new RMISocketFactory() {
      public Socket createSocket(String host, int port) throws IOException {
        throw new IOException("TLC runs on this computer alone");
      }
      public ServerSocket createServerSocket(int port) throws IOException {
        return new ServerSocket() {
          public Socket accept() { while (true) LockSupport.park(); }
        };
      }
    });
    tlc2.TLC.main(args);
  }
}
JAVA
  tlc=tlc2.TLC
  if java --list-modules 2>/dev/null | grep -q '^jdk\.compiler'; then tlc=$work/NoPort.java; fi
  jar=$file
}

# Each check sets said and succeeds, or sets why and fails. "set -e" is off inside them, since
# their caller asks how they ended, so a step that may fail says so itself.
lean_proof() {
  need_lean || return 1
  if ! (cd proofs && lake build "+Rules.$1") >"$work/build.log" 2>&1; then
    why="Lean refused it: $(grep -m1 'error:' "$work/build.log" || tail -1 "$work/build.log")"; return 1
  fi
  # shellcheck disable=SC2086 # one argument for each axiom
  verdict=$(cd proofs && lake env lean --run "$work/Audit.lean" "$1" $ALLOWED_AXIOMS 2>"$work/audit.log") && code=0 || code=$?
  case "$code $verdict" in
    "0 ok "*) said="proved for every input, resting on ${verdict#ok }" ;;
    "1 bad "*) why=${verdict#bad }; return 1 ;;
    *) why="the proof could not be read: $(tail -1 "$work/audit.log")"; return 1 ;;
  esac
  # Lean lets a file add a statement its kernel never saw, so the kernel reads the result again.
  (cd proofs && lake env leanchecker "Rules.$1") >"$work/kernel.log" 2>&1 || {
    why="Lean's kernel refused the compiled proof: $(tail -1 "$work/kernel.log")"; return 1; }
}

# The folder of the compiled proof, when it is not the project's own.
lean_lib=""
lean_cases() {
  for part in txt lean sh; do
    [ -f "proofs/cases/$1.$part" ] || { why="proofs/cases/$1.$part is missing, so nothing ties the proof to the shipped program"; return 1; }
  done
  grep -q "^import Rules\\.$1[[:space:]]*\$" "proofs/cases/$1.lean" || { why="proofs/cases/$1.lean does not import Rules.$1, so it runs other code than the proof"; return 1; }
  tr -d '\r' <"proofs/cases/$1.txt" | grep -v '^[[:space:]]*$' >"$work/cases" || { why="proofs/cases/$1.txt holds no case"; return 1; }
  (cd proofs && lake env ${lean_lib:+env "LEAN_PATH=$lean_lib"} lean --run "cases/$1.lean") <"$work/cases" >"$work/lean.raw" 2>"$work/lean.err" || {
    why="proofs/cases/$1.lean failed: $(cat "$work/lean.err" "$work/lean.raw" | head -1)"; return 1; }
  sh "proofs/cases/$1.sh" <"$work/cases" >"$work/program.raw" 2>"$work/program.err" || { why="proofs/cases/$1.sh failed: $(tail -1 "$work/program.err")"; return 1; }
  # Also ends the last line where a program did not.
  for side in lean program; do awk '{ gsub(/\r/, ""); print }' "$work/$side.raw" >"$work/$side.out"; done
  count=$(awk 'END { print NR }' "$work/cases")
  for side in lean program; do
    lines=$(awk 'END { print NR }' "$work/$side.out")
    [ "$lines" = "$count" ] || { why="$count cases went in and the $side side gave $lines answers"; return 1; }
  done
  [ "$(sort -u "$work/lean.out" | awk 'END { print NR }')" -gt 1 ] || { why="every case has the same answer, so the cases show nothing"; return 1; }
  cmp -s "$work/lean.out" "$work/program.out" && { said="$said; $count cases agree with the shipped program"; return 0; }
  why=$(awk -v lean="$work/lean.out" -v program="$work/program.out" '
    { getline a <lean; getline b <program
      if (a != b) { print "case \"" $0 "\": Lean says \"" a "\", the shipped program says \"" b "\""; exit } }' "$work/cases")
  return 1
}

# TLC unpacks its own modules into Java's temporary folder and deletes them when it ends, so runs
# that share the folder take them from each other.
run_tlc() { # config, log
  rm -rf "$work/tla"; mkdir "$work/tla"
  cp proofs/tla/*.tla "$work/tla/"; cp "proofs/tla/$1" "$work/tla/run.cfg"
  (cd "$work/tla" && java -XX:+UseParallelGC -Djava.io.tmpdir="$work" -cp "$jar" "$tlc" -workers auto -metadir "$work/tla/states" -config run.cfg "$spec") >"$2" 2>&1
}

tla_proof() {
  spec=$(sed -n 's/^\\\*[[:space:]]*Spec:[[:space:]]*\([A-Za-z0-9_]*\.tla\)[[:space:]]*$/\1/p' "proofs/tla/$1.cfg" | head -1)
  spec=${spec:-$1.tla}
  [ -f "proofs/tla/$spec" ] || { why="proofs/tla/$spec is missing"; return 1; }
  for config in "$1.cfg" "$1.broken.cfg"; do
    [ -f "proofs/tla/$config" ] || { why="proofs/tla/$config is missing, so nothing shows the check can fail"; return 1; }
    awk -v rule="$1" '
      { sub(/\\\*.*/, "") }
      /^[A-Z]/ { on = ($1 ~ /^(INVARIANTS?|PROPERTY|PROPERTIES)$/); $1 = on ? "" : $1 }
      on { for (i = 1; i <= NF; i++) if ($i == rule) found = 1 }
      END { exit !found }' "proofs/tla/$config" || { why="proofs/tla/$config does not check $1"; return 1; }
  done
  need_tla || return 1
  run_tlc "$1.cfg" "$work/good.log" && code=0 || code=$?
  states=$(sed -n 's/.* \([0-9][0-9]*\) distinct states found, 0 states left on queue.*/\1/p' "$work/good.log" | tail -1)
  if [ "$code" != 0 ] || ! grep -q 'Model checking completed. No error has been found' "$work/good.log" || [ -z "$states" ]; then
    if grep -q 'Listen failed on port' "$work/good.log"; then
      why="TLC could not start: it opens a local port, and this session's sandbox or system refuses that. The spec was not checked. Install a full JDK, version 11 or newer, with which this check needs no port. Or, in Claude Code's sandbox, the owner can set sandbox.network.allowLocalBinding to true in their settings"
    else why="TLC refused it: $(grep -m1 '^Error' "$work/good.log" || tail -1 "$work/good.log")"
    fi
    return 1
  fi
  [ "$states" -gt 1 ] || { why="the spec has one state, so nothing ever happens in it"; return 1; }
  run_tlc "$1.broken.cfg" "$work/broken.log" || true
  grep -qE "^Error: (Invariant|Action property|Temporal property) $1 is violated|^Error: Temporal properties were violated" "$work/broken.log" || {
    why="the broken setup did not break $1, so the check may be unable to fail: $(grep -m1 -E '^Error|No error' "$work/broken.log" || tail -1 "$work/broken.log")"; return 1; }
  said="no order of events breaks it, in all $states states of the spec, and the broken setup fails"
}

tla_replay() {
  [ -f "proofs/cases/$1.sh" ] || { why="proofs/cases/$1.sh is missing, so nothing replays the broken order on the shipped code"; return 1; }
  sh "proofs/cases/$1.sh" >"$work/replay.log" 2>&1 || { why="the shipped code failed the replay: $(tail -1 "$work/replay.log")"; return 1; }
  said="$said; the shipped code passes the replay"
}

# The rule in its formal words, for a reader to hold beside the plain ones.
formal() {
  if [ "$2" = Lean ]; then
    awk -v rule="$1" '$1 == "theorem" && ($2 == rule || $2 == rule ":") { on = 1 }
      on { at = index($0, ":= by"); if (!at && /:=[ \t]*$/) at = index($0, ":="); if (at) { print substr($0, 1, at - 1); exit } print }' "proofs/Rules/$1.lean"
  else
    cat proofs/tla/*.tla | awk -v rule="$1" '$1 == rule && $2 == "==" { on = 1 } on && /^[ \t]*$/ { exit } on'
  fi 2>/dev/null | tr -d '\r'
}

# Prints one line a rule: its number, tool, plain words, covered files and checked commit.
# A row it cannot read stops the check, so that no rule is left out without a word.
read_rules() {
  awk '
    function trim(text) { gsub(/^[ \t]+|[ \t]+$/, "", text); return text }
    function bad(why) { print "check: proofs/RULES.md line " NR ": " why >"/dev/stderr"; failed = 1; exit 2 }
    { sub(/\r$/, "") }
    # GitHub draws each line under a row as one more row, up to an empty line or the start of another block.
    # Further down, a line that names a rule before a | is a row somebody meant to add.
    !/^[ \t]*\|/ {
      closed = index($0, "-->")
      comment = /^[ \t]*<!--/ && closed && substr($0, closed + 3) ~ /^[ \t]*$/
      text = /^[ \t]*$/ || /^[ \t]*(#+[ \t]|>|-->|<[^|]*$|[-+*][ \t]|[0-9]+[.)][ \t]|```|~~~|[-_*][-_* \t]*$)/
      if (!comment && (rows && !text || /^[^A-Za-z0-9]*R[0-9]+[^A-Za-z0-9|]*\|/))
        bad("a row starts with |, and an empty line ends the table")
      rows = 0; next
    }
    {
      rows = 1; line = trim($0)
      if (line ~ /^[-|: \t]+$/) next
      if (split(line, cell, "|") != 7 || trim(cell[7]) != "") bad("a row has five cells, between | characters")
      for (i = 2; i <= 6; i++) cell[i] = trim(cell[i])
      if (!header) {
        if (cell[2] != "Rule" || cell[3] != "In plain words" || cell[4] != "Tool" || cell[5] != "Covers" || cell[6] != "Checked")
          bad("the table starts with: | Rule | In plain words | Tool | Covers | Checked |")
        header = 1; next
      }
      if (cell[2] !~ /^R[0-9]+$/) bad("a rule is named R1, R2 and so on, not \"" cell[2] "\"")
      if (seen[cell[2]]++) bad(cell[2] " is listed twice")
      if (cell[3] == "") bad(cell[2] " has no plain words")
      if (cell[4] != "Lean" && cell[4] != "TLA+" && cell[4] != "Run" && cell[4] != "Test") bad(cell[2] " needs the tool Lean, TLA+, Run or Test")
      if (cell[5] == "") bad(cell[2] " names no file it covers")
      if (cell[6] != "-" && (cell[6] !~ /^[0-9a-f]+$/ || length(cell[6]) < 7)) bad(cell[2] ": Checked is a commit of 7 or more characters, or -")
      printf "%s\t%s\t%s\t%s\t%s\n", cell[2], cell[4], cell[3], cell[5], cell[6]
      count++
    }
    END { if (failed) exit 2; if (!count) { print "check: proofs/RULES.md lists no rule" >"/dev/stderr"; exit 2 } }
  ' proofs/RULES.md
}

# Prints the covered files of one rule that differ from the commit it was checked at.
touched() { # covers, commit
  (
    set -f
    IFS=,
    for path in $1; do
      path=$(printf '%s' "$path" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
      [ -n "$path" ] || continue
      tracked=$(git ls-files --with-tree="$2" -- "$path") || exit 2
      new=$(git ls-files --others --exclude-standard -- "$path") || exit 2
      [ -n "$tracked$new" ] || { echo "check: $path is covered by a rule and matches no file" >&2; exit 2; }
      git diff --no-ext-diff --no-renames --name-only "$2" -- "$path" || exit 2
      [ -z "$new" ] || printf '%s\n' "$new"
    done
  )
}

changed() {
  found=0; lost=0
  while IFS='	' read -r rule tool words covers checked <&3; do
    if [ "$checked" = - ]; then echo "$rule was never checked: $words"; found=1; continue; fi
    git rev-parse -q --verify "$checked^{commit}" >/dev/null ||
      { echo "check: $rule was checked at $checked, which this repository does not have" >&2; lost=1; continue; }
    files=$(touched "$covers" "$checked") || { echo "check: $rule could not be compared" >&2; lost=1; continue; }
    [ -z "$files" ] || { echo "$rule changed since $checked: $(printf '%s\n' "$files" | sort -u | tr '\n' ' ')"; found=1; }
  done 3<"$work/rules"
  [ "$lost" = 0 ] || exit 2
  [ "$found" = 1 ] || echo "ok: no covered file changed since its rule was checked."
  exit "$found"
}

# Launch, health check, use, evidence; stop_app is the cleanup.
app_run() {
  [ -f "proofs/cases/$1.sh" ] || { why="proofs/cases/$1.sh is missing, so nothing drives the app"; return 1; }
  [ -f proofs/run/health.sh ] || { why="proofs/run/health.sh is missing, so nothing shows the app is worth driving"; return 1; }
  if [ -f proofs/run/launch.sh ] && [ ! -f proofs/run/cleanup.sh ]; then
    why="proofs/run/cleanup.sh is missing, so nothing stops what launch.sh starts"; return 1
  fi
  export VERIFY_EVIDENCE="$top/proofs/evidence/$1"
  rm -rf "$VERIFY_EVIDENCE"; mkdir -p "$VERIFY_EVIDENCE" || { why="could not write $VERIFY_EVIDENCE"; return 1; }
  if [ -f proofs/run/launch.sh ]; then
    launched=yes
    sh proofs/run/launch.sh >>"$log" 2>&1 </dev/null || { why="proofs/run/launch.sh failed: $(tail -1 "$log")"; return 1; }
  fi
  sh proofs/run/health.sh >>"$log" 2>&1 </dev/null || { why="the health check failed, so the app was not driven: $(tail -1 "$log")"; return 1; }
  sh "proofs/cases/$1.sh" >>"$log" 2>&1 </dev/null || { why="the run of the app failed: $(tail -1 "$log")"; return 1; }
  [ -n "$(find "$VERIFY_EVIDENCE" -type f -size +0)" ] || { why="the run left no evidence in proofs/evidence/$1"; return 1; }
  said="the run of the app passed, with what it saw in proofs/evidence/$1; one run proves nothing"
}

own_test() {
  [ -f "proofs/cases/$1.sh" ] || { why="proofs/cases/$1.sh is missing, so nothing checks the rule"; return 1; }
  sh "proofs/cases/$1.sh" >>"$log" 2>&1 </dev/null || { why="proofs/cases/$1.sh failed: $(tail -1 "$log")"; return 1; }
  said="its test passed, which proves nothing beyond the cases it ran"
}

read_rules >"$work/rules" || exit 2
[ "${1:-}" != changed ] || changed
for rule in "$@"; do
  cut -f 1 "$work/rules" | grep -qxF -- "$rule" || stop "proofs/RULES.md lists no rule $rule"
done

refused=""; checked_any=""
for file in proofs/Rules/R[0-9]*.lean proofs/tla/R[0-9]*.cfg proofs/cases/R[0-9]*.sh; do
  [ -f "$file" ] || continue
  rule=${file##*/}; rule=${rule%%.*}
  cut -f 1 "$work/rules" | grep -qxF -- "$rule" || { echo "Refused: $file checks $rule, which proofs/RULES.md does not list."; refused=yes; }
done

# The check clears what an earlier run left in proofs/evidence, which through a link would delete files that are not
# the check's. A linked evidence folder goes itself. A linked proofs folder cannot go, since it holds the proofs.
case "$(cd proofs && pwd -P)/" in
  "$(pwd -P)"/*) ;;
  *) stop "proofs leads out of the project, and the check clears no evidence there. Put the proofs in the project" ;;
esac
if [ -L proofs/evidence ]; then
  rm -f proofs/evidence || stop "cannot remove the link proofs/evidence"
  echo "proofs/evidence was a link. The check removed the link and left what it led to as it was."
fi
mkdir -p proofs/evidence
summary=${GITHUB_STEP_SUMMARY:-proofs/evidence/summary.md}
# Removed first, as each log is below: emptying a link would empty the file it leads to.
[ -n "${GITHUB_STEP_SUMMARY:-}" ] || { rm -f "$summary"; : >"$summary"; }
printf '## Rules\n\nNo tool can tell whether a rule says what you meant. Hold the plain words beside the formal ones.\n' >>"$summary"
while IFS='	' read -r rule tool words covers checked <&3; do
  if [ $# -gt 0 ]; then case " $* " in *" $rule "*) ;; *) continue ;; esac; fi
  checked_any=yes
  log=proofs/evidence/$rule.log
  rm -f "$log"; : >"$log"
  # Only a check that succeeded makes a rule ok. A step that failed without a word does not.
  why=""; said=""; result=REFUSED
  # A rule moved to a weaker tool would leave its proof unread.
  if [ "$tool" != Lean ] && [ -f "proofs/Rules/$rule.lean" ]; then
    why="proofs/Rules/$rule.lean is there, and RULES.md gives $rule the tool $tool"
  elif [ "$tool" != TLA+ ] && [ -f "proofs/tla/$rule.cfg" ]; then
    why="proofs/tla/$rule.cfg is there, and RULES.md gives $rule the tool $tool"
  else
    case $tool in
      Lean)
        if [ ! -f "proofs/Rules/$rule.lean" ]; then why="proofs/Rules/$rule.lean is missing, so there is no proof"
        elif lean_proof "$rule" && lean_cases "$rule"; then result=ok; fi ;;
      TLA+)
        if [ ! -f "proofs/tla/$rule.cfg" ]; then why="proofs/tla/$rule.cfg is missing, so there is no spec to check"
        elif tla_proof "$rule" && tla_replay "$rule"; then result=ok; fi ;;
      Run)
        if app_run "$rule"; then result=ok; fi
        stop_app || { result=REFUSED; why="${why:+$why; }proofs/run/cleanup.sh failed, so the app may still run"; } ;;
      Test) if own_test "$rule"; then result=ok; fi ;;
    esac
  fi
  if [ "$result" = REFUSED ]; then said=${why:-"the check stopped before it showed anything"}; refused=yes; fi
  printf '%-8s %-4s %-4s  %s\n' "$result" "$rule" "$tool" "$said"
  {
    printf '\n### %s: %s\n\n%s, %s: %s\n' "$rule" "$words" "$result" "$tool" "$said"
    # Tildes, since a rule may hold backquotes.
    case $tool in Lean | TLA+) printf '\n~~~~\n%s\n~~~~\n' "$(formal "$rule" "$tool")" ;; esac
  } >>"$summary"
done 3<"$work/rules"

[ -n "$checked_any" ] || stop "no rule was checked"
if [ -n "$refused" ]; then echo "Refused: a rule did not pass its check."; exit 1; fi
echo "ok: every rule asked for passed its check."
