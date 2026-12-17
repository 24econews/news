#!/bin/bash
# Posts the short version of new opinion columns to Substack.
# Run by launchd on Olivier's Mac (see install_substack_job.sh), because
# Substack's Cloudflare protection blocks GitHub's servers.
# Safe to run any time: columns already posted are skipped.
set -uo pipefail

PYTHON="${PYTHON:-python3.11}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO" || exit 1
echo "=== $(date '+%Y-%m-%d %H:%M') Substack job ==="

# Get the latest columns. --ff-only never merges or overwrites local work.
git pull --ff-only origin main || echo "git pull failed — posting from the local copy"

"$PYTHON" publishing/substack_poster.py --catch-up 2
status=$?

# Record what was posted so neither this Mac nor a re-run posts it twice.
if [ -n "$(git status --porcelain digests/substack)" ]; then
  git add digests/substack
  git -c user.name="24EcoNews" -c user.email="contact-the-team@24econews.com" \
    commit -q -m "Substack: posted opinion teaser $(date -u +%F)" -- digests/substack
  git push -q origin HEAD:main || { git pull --rebase -q origin main && git push -q origin HEAD:main; }
fi
exit $status
