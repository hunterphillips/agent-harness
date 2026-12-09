#!/usr/bin/env bash
# After the attempts and the review: leave the issue in exactly one visible
# state. Merged (owner work, clean review, green checks), split (parts waiting,
# parent on wait), or handed to a human with one mention naming the reason.
# Never leaves in-progress on an open issue.
# Env: N REPO OWNER BRANCH RUN_URL GH_TOKEN.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"

attempts=$(state_get ATTEMPTS); attempts=${attempts:-0}
allowed=$(state_get MERGE_ALLOWED)
base=$(state_get BASE_BRANCH); base=${base:-$(default_branch)}
max=${MAX_ATTEMPTS:-4}
stop_stray_agents

if [ "$(issue_state "$N")" != OPEN ]; then
  log "issue #$N is closed; nothing to finish"; exit 0
fi

# Work the agent committed but did not push (a cut-off attempt) still reaches
# the branch. gate.sh made the same push before judging the head (and turns
# its lack of CI into a heal round), so this one only matters off the merge path.
if [ "$(git rev-parse --abbrev-ref HEAD)" = "$BRANCH" ]; then
  remote_head=$(remote_head_of "$BRANCH")
  if [ "$(git rev-parse HEAD)" != "$remote_head" ]; then
    if git push -q "$(remote_with_token)" "HEAD:refs/heads/$BRANCH"; then
      log "pushed leftover commits"
      dismiss_held_runs "$(git rev-parse HEAD)"
      # shellcheck disable=SC2034  # read by lib.sh hand_off
      HANDOFF_NOTE="The run also pushed commits the attempt left unpushed, with the workflow token, which starts no checks; push a commit to run them."
    fi
  fi
fi

pr=$(pr_for_branch "$BRANCH")
ahead=$(gh api "repos/$REPO/compare/$base...$BRANCH" --jq .ahead_by 2> /dev/null || echo 0)
if [ -z "$pr" ] && [ "${ahead:-0}" -gt 0 ]; then
  pr=$(gh pr create --repo "$REPO" --draft --base "$base" --head "$BRANCH" \
    --title "$(issue_title "$N")" \
    --body "Closes #$N. Opened by the factory after the run ended; see the issue for its state. Run: $RUN_URL" | grep -o '[0-9]*$')
  log "opened draft PR #$pr"
fi

if [ -f "$FACTORY_DIR/split" ]; then
  parts=$(tr '\n' ' ' < "$FACTORY_DIR/split" | sed 's/ *$//' | sed 's/\([0-9][0-9]*\)/#\1/g')
  if [ "$allowed" != true ]; then
    hand_off "$N" "the work is too large for one run and auto-merge is not allowed for this issue, so it was not split (proposed parts: $parts)" "$pr"
    exit 0
  fi
  set_status "$N" wait
  comment "$N" "Split into parts, in order: $parts. Each part runs on its own and merges on its own; this issue closes when the last one merges."
  exit 0
fi

if [ -f "$FACTORY_DIR/handoff" ]; then
  hand_off "$N" "$(head -c 600 "$FACTORY_DIR/handoff")" "$pr"
  exit 0
fi

if [ ! -f "$FACTORY_DIR/done" ]; then
  if [ "$attempts" -ge "$max" ]; then why="all $max attempts ran out without finishing"
  elif [ "$attempts" -eq 0 ]; then why="no attempt ran"
  else why="attempt $attempts ended without adding any commits"; fi
  hand_off "$N" "$why" "$pr"
  exit 0
fi

# The agent says it finished. gate.sh judged the branch (review verdict, heal
# rounds, checks); act on what it recorded.
[ -n "$pr" ] || { hand_off "$N" "the run reported done but opened no pull request"; exit 0; }

gate=$(state_get GATE); detail=$(state_get GATE_DETAIL)
case "$gate" in
  clean) ;;
  "") hand_off "$N" "the merge-gate review produced no verdict" "$pr"; exit 0 ;;
  *) hand_off "$N" "$detail" "$pr"; exit 0 ;;
esac
if [ "$allowed" != true ]; then
  hand_off "$N" "auto-merge is not allowed for this issue, so PR #$pr awaits your review" "$pr"
  exit 0
fi

# Merge only the commit the review and the checks judged: GitHub refuses the
# merge when the PR head has moved since.
reviewed=$(state_get GATE_HEAD)
gh pr ready "$pr" --repo "$REPO" > /dev/null
if ! gh pr merge "$pr" --repo "$REPO" --squash --delete-branch --match-head-commit "$reviewed" > /dev/null; then
  now=$(gh pr view "$pr" --repo "$REPO" --json headRefOid --jq .headRefOid 2> /dev/null || true)
  if [ -n "$now" ] && [ "$now" != "$reviewed" ]; then
    hand_off "$N" "the branch moved after the review (reviewed ${reviewed:0:7}, PR head ${now:0:7}), so the merge of PR #$pr was refused" "$pr"
  else
    hand_off "$N" "the merge of PR #$pr was refused" "$pr"
  fi
  exit 0
fi
set_status "$N" none
sleep 5
# No "merged" comment: the merge and the close already notify the author.
[ "$(issue_state "$N")" = OPEN ] && gh issue close "$N" --repo "$REPO" > /dev/null
log "merged PR #$pr for #$N"
