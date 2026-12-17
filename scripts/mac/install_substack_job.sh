#!/bin/bash
# One-time setup on the Mac. Run from the project folder:
#     bash scripts/mac/install_substack_job.sh
# Installs the Python library, checks the Substack login from this Mac, and
# schedules the job for Mon/Tue/Thu/Fri at 13:37 and 18:37 (a Mac that was
# asleep runs it when it wakes). Re-run any time to reinstall.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
LABEL="com.24econews.substack"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/24econews-substack.log"

PYTHON="$(command -v python3.11 || true)"
if [ -z "$PYTHON" ]; then echo "python3.11 not found — install it first."; exit 1; fi
echo "Using $PYTHON"

for key in SUBSTACK_COOKIES SUBSTACK_PUBLICATION_URL; do
  if ! grep -q "^$key=." "$REPO/.env"; then
    echo "Missing $key in $REPO/.env — add it (see the comment in this file), then re-run."
    exit 1
  fi
done

"$PYTHON" -m pip install --quiet --user "python-substack==0.11.0" "python-dotenv>=1.2.4"

echo "Checking the Substack login from this Mac…"
"$PYTHON" "$REPO/publishing/substack_poster.py" --check

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$REPO/scripts/mac/substack_job.sh</string></array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PYTHON</key><string>$PYTHON</string>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>
  <key>StartCalendarInterval</key>
  <array>
$(for d in 1 2 4 5; do for h in 13 18; do printf '    <dict><key>Weekday</key><integer>%s</integer><key>Hour</key><integer>%s</integer><key>Minute</key><integer>37</integer></dict>\n' "$d" "$h"; done; done)
  </array>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
PL

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Installed. Runs Mon/Tue/Thu/Fri at 13:37 and 18:37. Log: $LOG"
echo "To run it now:   launchctl kickstart gui/$(id -u)/$LABEL"
echo "To remove it:    launchctl bootout gui/$(id -u)/$LABEL && rm \"$PLIST\""
