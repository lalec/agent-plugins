#!/bin/bash
# Runs `scan.py ship-check` on this commit, judged by the default branch's rules, scripts and decisions, so a
# pull request cannot weaken the check it has to pass. Called by action.yml; fails on anything but a clean answer.
# Exit 2: a known critical, or something could not be checked. Exit 3: this change itself cleared a critical, and
# a person who agrees merges it over the red check.
set -euo pipefail
REVIEW=.claude/skills/<PREFIX>-review
DEFAULT_BRANCH=${DEFAULT_BRANCH:-$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')}
RULES=origin/${DEFAULT_BRANCH:-main}
WORK=$(mktemp -d); TREE=$WORK/tree
trap 'git worktree remove --force "$TREE" 2>/dev/null || true; rm -rf "$WORK"' EXIT

# The scanner, pinned and checked against the hash written here. Bump it together with shared/cloud-setup.sh.
if [ -z "${SHIP_CHECK_NO_INSTALL:-}" ]; then
  [ "$(uname -sm)" = "Linux x86_64" ] || { echo "ship-check: no pinned scanner for $(uname -sm), so nothing was checked" >&2; exit 2; }
  mkdir "$WORK/bin"
  curl -fsSL --retry 3 --max-time 120 -o "$WORK/bin/osv-scanner" https://github.com/google/osv-scanner/releases/download/v2.7.1/osv-scanner_linux_amd64
  echo "fb7dab19a8bd9bbe5c3189f09d4b7ee1820c9553a23bac202648a56efd2f6ee8  $WORK/bin/osv-scanner" | sha256sum --check --status
  chmod +x "$WORK/bin/osv-scanner"; export PATH="$WORK/bin:$PATH"
fi

DEPTH=(); [ "$(git rev-parse --is-shallow-repository)" = "true" ] && DEPTH=(--depth=1)   # never cut a full clone short
git fetch --quiet --no-tags ${DEPTH[@]+"${DEPTH[@]}"} origin "+refs/heads/${RULES#origin/}:refs/remotes/$RULES" ||
  git rev-parse --quiet --verify "refs/remotes/$RULES" >/dev/null || { echo "ship-check: cannot read $RULES" >&2; exit 2; }
git worktree add --quiet --detach "$TREE" HEAD
cd "$TREE"
if git grep -q 'def cmd_ship_check' "$RULES" -- "$REVIEW/scripts/scan.py" 2>/dev/null; then
  git checkout --quiet "$RULES" -- "$REVIEW" .claude/graph .claude/hooks/governed-paths.conf
else
  echo "note: $RULES has no ship check yet, so this change is judged by its own copy"
fi

RC=0
python3 "$REVIEW/scripts/scan.py" ship-check --rules "$RULES" ${IMAGE:+--image "$IMAGE"} > "$WORK/report" 2>&1 || RC=$?
cat "$WORK/report"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then { echo '### Ship check'; echo '```'; cat "$WORK/report"; echo '```'; } >> "$GITHUB_STEP_SUMMARY"; fi
case $RC in
  0) ;;
  3) echo "::error::This change itself clears a critical vulnerability. If you agree with the reason in vex.yaml, merge it yourself; the deploy then accepts it." ;;
  *) echo "::error::Nothing goes live: a known critical vulnerability, or a part that could not be checked. See the list above." ;;
esac
exit "$RC"
