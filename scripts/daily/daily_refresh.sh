#!/bin/bash
# Daily CMIP7 refresh: run scripts/run_all.sh on a new branch in a dedicated clone and, if it
# succeeds and the results changed, push the branch and open a pull request into "chris".
# Never merges anything, and never touches the working checkout in ~/git.
#
# Usage: daily_refresh.sh [--dry-run] [run_all.sh options, e.g. --no-download]
#   --dry-run   do everything up to a local commit; no push and no pull request
#
# Layout: ~/cmip7-daily/repo = clone with its own .venv (reset at every run: do not edit in it)
#         ~/cmip7-daily/logs/<timestamp>.log = one log per run; history.tsv = one line per run
# Exit status: 0 = pull request opened or nothing new, 1 = failed
set -uo pipefail

AUTO="$HOME/cmip7-daily"
REPO="$AUTO/repo"
SLUG=chrisroadmap/cmip7-analysis   # explicit, because gh would otherwise pick the upstream repo
BASE=chris
PREFIX=daily
TRIES=6 WAIT=${CMIP7_DAILY_WAIT:-600}   # attempts, and seconds between them, when an ESGF index is down

# Everything is in main() so that bash has read the whole file before the run starts
main() {
  local DRY=0
  if [ "${1:-}" = "--dry-run" ]; then DRY=1; shift; fi
  export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
  export GIT_TERMINAL_PROMPT=0 GH_PROMPT_DISABLED=1
  export GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=30"

  local STAMP DATE LOG
  STAMP=$(date +%Y%m%d_%H%M%S); DATE=$(date +%F)
  LOG="$AUTO/logs/$STAMP.log"
  mkdir -p "$AUTO/logs"
  exec >>"$LOG" 2>&1
  echo "=== $(date '+%F %T') start (dry-run=$DRY, run_all options: $*)"

  finish() {   # finish <exit status> <message>
    echo "=== $(date '+%F %T') $2"
    printf '%s\t%s\n' "$STAMP" "$2" >>"$AUTO/logs/history.tsv"
    osascript -e 'on run argv' -e 'display notification (item 1 of argv) with title "CMIP7 daily refresh"' \
              -e 'end run' "$2" >/dev/null 2>&1
    exit "$1"
  }
  fail() { finish 1 "FAILED: $1 (log: $LOG)"; }

  # shlock replaces the lock if the process that held it is gone
  shlock -f "$AUTO/lock" -p $$ || fail "another run is in progress"
  trap 'rm -f "$AUTO/lock"' EXIT
  caffeinate -i -w $$ &   # no idle sleep during the run (closing the lid still sleeps)

  cd "$REPO" || fail "no clone at $REPO"

  # After waking from sleep the network can take a moment
  local ok=0 i
  for i in 1 2 3 4 5; do git fetch -q --prune origin && { ok=1; break; }; sleep 30; done
  [ $ok -eq 1 ] || fail "git fetch"

  # Start from "chris", plus the newest daily pull request that is still open, so that its data
  # are not downloaded again and "updates" means new since that pull request
  local OPEN OPEN_NUM="" OPEN_BR=""
  OPEN=$(gh pr list -R "$SLUG" --base "$BASE" --state open --limit 100 --json number,headRefName,isCrossRepository \
    -q "[.[] | select((.isCrossRepository | not) and (.headRefName | startswith(\"$PREFIX/\")))] | max_by(.number) // empty | \"\(.number) \(.headRefName)\"") \
    || fail "gh pr list"
  if [ -n "$OPEN" ]; then OPEN_NUM=${OPEN%% *}; OPEN_BR=${OPEN#* }; fi

  local BR="$PREFIX/$DATE"
  if git show-ref -q --verify "refs/remotes/origin/$BR"; then BR="$PREFIX/$STAMP"; fi
  # A stopped or failed run leaves its downloads in the clone; set them aside for this one
  .venv/bin/python -I "$AUTO/keep_downloads.py" save "$REPO" "$AUTO/keep" "origin/$BASE" || fail "keeping earlier downloads"
  .venv/bin/python -I "$AUTO/skip_bad.py" collect "$REPO" "$AUTO/known_bad.json" || fail "recording checksum failures"
  git reset -q --hard && git clean -fdq || fail "resetting the clone"
  git checkout -q --no-track -B "$BR" "origin/$BASE" || fail "creating branch $BR"
  if [ -n "$OPEN_BR" ]; then
    if git merge -q --no-edit "origin/$OPEN_BR"; then
      echo "building on open pull request $OPEN_NUM ($OPEN_BR)"
    else
      git merge --abort
      echo "open pull request $OPEN_NUM ($OPEN_BR) conflicts with $BASE; starting from $BASE alone"
      OPEN_NUM=""
    fi
  fi
  echo "branch $BR at $(git rev-parse --short HEAD)"

  uv pip install -q -p .venv/bin/python -r requirements.txt || fail "installing requirements.txt"

  # An ESGF index that does not answer leaves datasets out of the manifest, and run_all.sh only
  # warns about it. So query the indexes first, and start again if one drops out later on (files
  # that are already downloaded are skipped). Never publish results from an incomplete manifest.
  local OUT="$AUTO/logs/$STAMP.run_all.txt" PRE="$AUTO/logs/$STAMP.indexes.txt"
  local RC STEPS DOWNLOAD=1 GOOD=0 DOWN="failed to return a response"
  case " $* " in *" --no-download "*) DOWNLOAD=0 ;; esac
  for ((i = 1; i <= TRIES; i++)); do
    if [ $i -gt 1 ]; then echo "$(date '+%T') waiting $WAIT s before attempt $i of $TRIES"; sleep "$WAIT"; fi
    if [ $DOWNLOAD -eq 1 ]; then
      if ! { .venv/bin/python -I scripts/build_manifest.py && .venv/bin/python -I scripts/build_manifest_co2.py; } \
           >"$PRE" 2>&1 || grep -q "$DOWN" "$PRE"; then
        echo "$(date '+%T') ESGF indexes not all available:"; grep "$DOWN" "$PRE" || tail -3 "$PRE"
        continue
      fi
    fi
    [ ! -d "$AUTO/keep" ] || .venv/bin/python -I "$AUTO/keep_downloads.py" restore "$REPO" "$AUTO/keep" \
      || fail "restoring earlier downloads"
    # Files that keep failing their checksum are not downloaded again until ESGF lists a new checksum
    .venv/bin/python -I "$AUTO/skip_bad.py" apply "$REPO" "$AUTO/known_bad.json" "$AUTO/skip.json" \
      || fail "listing known-bad files"
    scripts/run_all.sh "$@" >"$OUT" 2>&1; RC=$?
    cat "$OUT"
    [ $RC -eq 0 ] || fail "run_all.sh exited with status $RC"
    STEPS=$(sed -n 's/^=== .* done; logs in \(logs\/run_all_[0-9_]*\)\..*/\1/p' "$OUT")
    [ -d "$STEPS" ] || fail "cannot find the run_all.sh step logs"
    # (test the output, not the status: grep's status is 2 if any of the files is missing)
    if [ -z "$(grep -ls "$DOWN" "$STEPS"/01_manifest.txt "$STEPS"/05f_manifest_co2.txt \
         "$STEPS"/06_acquire_prescribed_co2.txt)" ]; then GOOD=1; break; fi
    echo "$(date '+%T') an ESGF index stopped responding during the run"
  done
  [ $GOOD -eq 1 ] || fail "ESGF indexes were not all available in $TRIES attempts; downloads are kept for the next run"

  git checkout -q HEAD -- scripts/acquire_global_means.py || fail "restoring acquire_global_means.py"

  # inventory/ and the acquire logs change on every run; results change only with the data
  local CHANGED
  CHANGED=$(git status --porcelain -- derived outputs figures docs \
              ':!derived/acquire_log.csv' ':!derived/co2/acquire_log.csv') || fail "git status"
  if [ -z "$CHANGED" ]; then finish 0 "No updates"; fi

  git add -A && git commit -q -m "Daily refresh $DATE" || fail "git commit"
  git show --stat=120 --format='%h %s' HEAD | tail -1

  local BODY="$AUTO/logs/$STAMP.pr.md" WARN
  WARN=$(grep -E '^(WARNING|ACTION NEEDED)' "$OUT" | sort -u)
  {
    echo "Automated run of \`scripts/run_all.sh${*:+ $*}\` on $DATE."
    if [ -n "$OPEN_NUM" ]; then
      echo; echo "Includes the changes in #$OPEN_NUM, which was still open. Merging this one covers both."
    fi
    if [ -n "$WARN" ]; then echo; echo "**Warnings from the run**"; echo; echo '```'; echo "$WARN"; echo '```'; fi
    echo; echo "**Manifest**"; echo; echo '```'
    grep -hE '^[0-9]+ files;' "$STEPS"/01_manifest.txt "$STEPS"/05f_manifest_co2.txt 2>/dev/null
    head -60 "$STEPS"/02_status.txt 2>/dev/null   # lists any model/experiment with missing files
    echo '```'
    if [ "$(cat "$AUTO/skip.json")" != "[]" ]; then
      echo; echo "**Files skipped** (repeatedly failed their checksum; retried when ESGF lists a new one)"; echo; echo '```'
      .venv/bin/python -I -c 'import json, sys; print(*sorted(x[1] for x in json.load(open(sys.argv[1]))), sep="\n")' "$AUTO/skip.json"
      echo '```'
    fi
    echo; echo "**Changed result tables**"; echo; echo '```'
    git diff --stat=100 HEAD~1 HEAD -- 'outputs/*.csv' ':!outputs/cmip7_anomalies' | head -40
    echo '```'
    echo; echo "The numbers in README.md and METHODS.md are not updated by this run."
  } >"$BODY"
  cat "$BODY"

  if [ $DRY -eq 1 ]; then finish 0 "Dry run: committed $BR locally, nothing pushed"; fi

  git push -q origin "refs/heads/$BR:refs/heads/$BR" || fail "git push"
  local URL
  URL=$(gh pr create -R "$SLUG" --base "$BASE" --head "$BR" --title "Daily refresh $DATE" --body-file "$BODY") \
    || fail "$BR was pushed, but gh pr create failed"
  finish 0 "Pull request opened: $URL"
}

main "$@"
