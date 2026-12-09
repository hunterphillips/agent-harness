#!/usr/bin/env bash
# Require a pull request for every change to a repo's default branch, except
# from its admins. The factory's identities (claude[bot], github-actions[bot])
# are not admins, so an agent cannot push to the default branch; the owner's
# own pushes still go straight in. Idempotent: an existing ruleset of this name
# is updated in place.
#
# Usage: scripts/factory/protect-main.sh <owner/repo>
# GitHub offers rulesets on a private repo only with a paid plan; there the
# script prints a skip and exits 0, so enrollment carries on.
set -euo pipefail

repo="${1:?usage: protect-main.sh <owner/repo>}"
name="factory: changes to the default branch go through a pull request"

# RepositoryRole 5 is the admin role. Zero approvals keeps the factory's
# auto-merge working; the ruleset stops direct pushes, not merges.
body=$(jq -n --arg name "$name" '{
  name: $name,
  target: "branch",
  enforcement: "active",
  conditions: { ref_name: { include: ["~DEFAULT_BRANCH"], exclude: [] } },
  rules: [
    { type: "deletion" },
    { type: "pull_request", parameters: {
        required_approving_review_count: 0,
        dismiss_stale_reviews_on_push: false,
        require_code_owner_review: false,
        require_last_push_approval: false,
        required_review_thread_resolution: false } }
  ],
  bypass_actors: [ { actor_id: 5, actor_type: "RepositoryRole", bypass_mode: "always" } ]
}')

err=$(mktemp)
trap 'rm -f "$err"' EXIT
if ! existing=$(gh api "repos/$repo/rulesets" --jq ".[] | select(.name == \"$name\") | .id" 2> "$err"); then
  if grep -qi 'upgrade to github pro' "$err"; then
    echo "  $repo: rulesets need a paid plan on a private repo; default branch not protected"
    exit 0
  fi
  cat "$err" >&2
  exit 1
fi

if [ -n "$existing" ]; then
  gh api -X PUT "repos/$repo/rulesets/$existing" --input - <<< "$body" > /dev/null
  echo "  $repo: default-branch ruleset updated (id $existing)"
else
  id=$(gh api -X POST "repos/$repo/rulesets" --input - --jq .id <<< "$body")
  echo "  $repo: default-branch ruleset created (id $id)"
fi
