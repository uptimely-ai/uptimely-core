#!/usr/bin/env bash
(
  set -e

  base=$(git symbolic-ref refs/remotes/origin/HEAD)
  current=$(git branch --show-current)
  git rev-parse --verify "$base^{commit}" >/dev/null

  merged=$(gh api --paginate 'repos/{owner}/{repo}/pulls?state=closed&per_page=100' --jq '
    .[] | select(.merged_at != null and .head.repo.full_name == .base.repo.full_name)
    | "\(.head.ref) \(.head.sha)"
  ')
  branches=$(git for-each-ref --format='%(refname:strip=2) %(objectname)' refs/heads)
  status=0

  while read -r branch tip; do
    case "$branch" in
      ""|"$current"|"${base#refs/remotes/origin/}"|main|master) continue ;;
    esac

    if git merge-base --is-ancestor "$tip" "$base" \
      || grep -Fxq -- "$branch $tip" <<< "$merged"; then
      git branch -D -- "$branch" || status=1
    fi
  done <<< "$branches"

  exit "$status"
)
