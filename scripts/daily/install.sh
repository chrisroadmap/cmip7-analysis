#!/bin/bash
# Install or update the daily refresh (see README, "Daily refresh"). macOS only.
#
# Copies the scripts in this folder to ~/cmip7-daily, where the job runs from, so that merging or
# switching branches never changes the installed job: rerun this to apply changes. On first use it
# also makes the job's own clone and venv. Needs git access over ssh, gh (logged in) and uv.
#
# Usage: scripts/daily/install.sh [--at HH:MM] [--no-schedule]
#   --at HH:MM      daily start time (default 07:00)
#   --no-schedule   copy the scripts and set up the clone, but leave the launchd schedule as it is
set -euo pipefail

cd "$(dirname "$0")"
AUTO="$HOME/cmip7-daily"
REMOTE=git@github.com:chrisroadmap/cmip7-analysis.git
BASE=chris
LABEL=com.chrisroadmap.cmip7-daily
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
AT=07:00 SCHEDULE=1
while [ $# -gt 0 ]; do
  case "$1" in
    --at) AT="${2:?--at needs HH:MM}"; shift ;;
    --no-schedule) SCHEDULE=0 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done
[[ $AT =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]] || { echo "not a time (HH:MM): $AT" >&2; exit 2; }

# Reloading the schedule would stop a run in progress
if [ -e "$AUTO/lock" ] && kill -0 "$(cat "$AUTO/lock")" 2>/dev/null; then
  echo "a daily run is in progress; try again when it has finished" >&2; exit 1
fi

mkdir -p "$AUTO/logs"
for f in daily_refresh.sh keep_downloads.py skip_bad.py; do
  cp "$f" "$AUTO/$f.new" && mv "$AUTO/$f.new" "$AUTO/$f"
done
echo "scripts copied to $AUTO"

if [ ! -d "$AUTO/repo" ]; then git clone -q -b "$BASE" "$REMOTE" "$AUTO/repo"; echo "cloned to $AUTO/repo"; fi
if [ ! -x "$AUTO/repo/.venv/bin/python" ]; then
  uv venv -q -p 3.14 "$AUTO/repo/.venv"
  uv pip install -q -p "$AUTO/repo/.venv/bin/python" -r "$AUTO/repo/requirements.txt"
  echo "venv created"
fi

[ $SCHEDULE -eq 1 ] || exit 0
mkdir -p "$(dirname "$PLIST")"
cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$AUTO/daily_refresh.sh</string></array>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>$((10#${AT%:*}))</integer><key>Minute</key><integer>$((10#${AT#*:}))</integer></dict>
  <key>StandardErrorPath</key><string>$AUTO/logs/launchd.err</string>
</dict>
</plist>
EOF
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
for _ in 1 2 3 4 5; do   # bootout can take a moment to complete
  if launchctl bootstrap "gui/$(id -u)" "$PLIST" 2>/dev/null; then echo "scheduled daily at $AT"; exit 0; fi
  sleep 1
done
echo "could not load $PLIST" >&2; exit 1
