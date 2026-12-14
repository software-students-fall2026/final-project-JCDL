#!/usr/bin/env bash
# Move an issue's card on the Blob God board (project 140).
# Usage: move.sh <issue-number> <backlog|ready|in-progress|in-review|done>
set -euo pipefail

REPO=software-students-fall2026/final-project-JCDL
PROJECT=PVT_kwDOE64P884BvaAL
STATUS=PVTSSF_lADOE64P884BvaALzhtaWD4

case "${2:-}" in
  backlog) OPTION=f75ad846 ;;
  ready) OPTION=61e4505c ;;
  in-progress) OPTION=47fc9ee4 ;;
  in-review) OPTION=df73e18b ;;
  done) OPTION=98236657 ;;
  *) echo "usage: $0 <issue> <backlog|ready|in-progress|in-review|done>" >&2; exit 1 ;;
esac

# item-add returns the existing card when the issue is already on the board.
ITEM=$(gh project item-add 140 --owner software-students-fall2026 \
  --url "https://github.com/$REPO/issues/$1" --format json -q .id)
gh project item-edit --project-id "$PROJECT" --id "$ITEM" \
  --field-id "$STATUS" --single-select-option-id "$OPTION" > /dev/null
echo "#$1 -> $2"
