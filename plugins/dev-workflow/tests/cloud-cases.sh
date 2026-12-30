#!/bin/bash
# Regression cases for cloud sessions: cloud-start.sh, and security-gate.sh's merge and default-branch questions.
# Run on Linux: bash tests/cloud-cases.sh. It tests the templates in shared/tpl-skill-guard.md, with a stub in
# place of scan.py. Exit 1 on any failure.
HERE=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); n=0; f=0
block() { awk -v s="## § $1" 'index($0, s) == 1 {f=1} f && /^```bash/ {g=1; next} g && /^```/ {exit} g' "$HERE/shared/tpl-skill-guard.md" | sed 's/<PREFIX>/x/g'; }
check() { n=$((n+1)); [ "$1" = "$2" ] || { f=$((f+1)); echo "FAIL want $1 got $2: $3"; }; }

git config --file "$T/gitconfig" user.email t@example.com; git config --file "$T/gitconfig" user.name t
git config --file "$T/gitconfig" init.defaultBranch main; export GIT_CONFIG_GLOBAL="$T/gitconfig"
git init -q "$T/origin"; cd "$T/origin" || exit 1
mkdir -p .claude/hooks .claude/skills/x-review/scripts
for h in cloud-start.sh security-gate.sh push-match.sh; do block "$h" > ".claude/hooks/$h"; done
printf "DEPENDENCY_MANIFESTS='^lock\$'\nCLOUD_SETUP=('echo run >> setup.log')\n" > .claude/hooks/governed-paths.conf
echo 'import os, sys; print("stub"); open(os.environ.get("STUB_LOG", os.devnull), "a").write(" ".join(sys.argv[1:]) + "\n"); sys.exit(int(os.environ.get("STUB_RC", "0")))' > .claude/skills/x-review/scripts/scan.py
echo 1 > lock; git add -A; git commit -qm one; git commit -q --allow-empty -m two
git clone -q --depth 1 "file://$T/origin" "$T/clone"; cd "$T/clone" || exit 1
git remote set-head origin -d; export CLAUDE_PROJECT_DIR="$T/clone"

# cloud-start.sh
start() { bash .claude/hooks/cloud-start.sh; }
runs() { cat setup.log 2>/dev/null | wc -l | tr -d ' '; }
out=$(env -u CLAUDE_CODE_REMOTE bash .claude/hooks/cloud-start.sh); check "" "$out" "silent outside a cloud session"
check 0 "$(runs)" "no setup outside a cloud session"
export CLAUDE_CODE_REMOTE=true
out=$(start); check 0 $? "exits 0"
check false "$(git rev-parse --is-shallow-repository)" "history fetched"
check origin/main "$(git symbolic-ref --short refs/remotes/origin/HEAD)" "origin/HEAD set"
check 1 "$(runs)" "setup ran"
check 0 "$(echo "$out" | grep -c 'setup is incomplete')" "nothing to report when every scanner is there"
check null "$(echo "$out" | jq -r .systemMessage)" "no warning when setup passed"
check 1 "$(STUB_RC=1 start | jq -r .systemMessage | grep -c 'scan.py tools')" "a missing scanner is named at the start"
start >/dev/null; check 1 "$(runs)" "setup not repeated when nothing changed"
echo 2 > lock; start >/dev/null; check 2 "$(runs)" "setup repeated when a manifest changed"
echo "CLOUD_SETUP=('echo \"broken\" >&2; exit 3')" >> .claude/hooks/governed-paths.conf
out=$(start); check 0 $? "a failed step still exits 0"
check 1 "$(echo "$out" | jq -r .systemMessage | grep -c '^broken$')" "a failed step is reported"
check no "$([ -f .git/cloud-start.done ] && echo yes || echo no)" "a failed setup is not marked done"
git checkout -q .

# security-gate.sh: ask (question to the user), hold (exit 2), pass
gate() {
  out=$(jq -n --arg c "$1" '{session_id: "s", tool_input: {command: $c}}' | bash .claude/hooks/security-gate.sh 2>/dev/null); rc=$?
  [ "$rc" = 2 ] && { echo hold; return; }
  [ "$(echo "$out" | jq -r '.hookSpecificOutput.permissionDecision // empty' 2>/dev/null)" = ask ] && echo ask || echo pass
}
export CLAUDE_CODE_SESSION_ATTENDED=1
git checkout -q -b claude/main
MERGES=('gh api -X PUT repos/o/r/pulls/1/merge' 'R=repos/o/r; gh api -X PUT $R/pulls/1/merge -f merge_method=merge' 'gh api --method=PUT "repos/o/r/pulls/1/merge"' $'gh api -X PUT \\\n  repos/o/r/pulls/1/merge' 'gh api repos/o/r/merges -f base=main -f head=x' 'gh api repos/o/r/actions/workflows/d.yml/dispatches -f ref=main' 'gh api repos/o/r/dispatches --input -' 'gh api -X PUT repos/o/r/pulls/1/ccr/auto_merge' 'gh api --method POST repos/o/r/actions/runs/5/rerun-failed-jobs' 'gh api -X POST repos/o/r/actions/runs/5/rerun' 'gh run rerun 5 --failed' 'gh pr merge 1' 'gh workflow run deploy.yml' 'git status && gh pr merge 1 --squash')
for c in "${MERGES[@]}"; do check ask "$(gate "$c")" "$c"; done
for c in 'git push origin main' 'git push origin HEAD:main' 'git push origin HEAD:refs/heads/main' 'git push origin +main' 'git push --all' 'git commit -m "x" && git push origin "main"' 'git push origin claude/main && gh pr merge 1' 'git checkout main && git merge claude/main && git push' 'git switch main; git push origin HEAD'; do check ask "$(gate "$c")" "$c"; done
for c in 'gh api repos/o/r/pulls/1/merge' 'gh api repos/o/r/pulls -f title=t -f head=claude/main -f base=main' 'gh pr view 1' 'gh run view 5' 'gh workflow list' 'gh api repos/o/r/actions/runs' 'git push' 'git push -u origin HEAD' 'git push origin claude/main' 'git push origin main:claude/x' 'git push origin claude/main && git diff main' 'git checkout main -- lock && git push' 'git checkout main && git push origin claude/main'; do check pass "$(gate "$c")" "$c"; done
check hold "$(STUB_RC=2 gate 'git push origin main')" "a failed scan holds a default-branch push instead of asking"
git checkout -q main
for c in 'git push' 'git push origin' 'git push origin HEAD'; do check ask "$(gate "$c")" "$c (on the default branch)"; done
check pass "$(gate 'git push origin claude/main')" "another branch pushed from the default one"
check hold "$(CLAUDE_CODE_SESSION_ATTENDED=0 gate 'gh pr merge 1')" "nobody attending"
unset CLAUDE_CODE_REMOTE
for c in "${MERGES[@]}" 'git push origin main'; do check pass "$(gate "$c")" "outside a cloud session: $c"; done
# A merge ships the branch, so it meets the same scan as a push to the default branch, on every machine.
for c in 'gh api -X PUT repos/o/r/pulls/1/merge -f sha=abc' 'gh pr merge 1 --squash' 'gh api repos/o/r/merges -f base=main -f head=x' 'gh api -X PUT repos/o/r/pulls/1/ccr/auto_merge'; do
  : > "$T/log"; check hold "$(STUB_RC=2 STUB_LOG="$T/log" gate "$c")" "a known critical holds: $c"
  check 'gate --deploys' "$(cat "$T/log")" "scanned as something that ships: $c"
done
check pass "$(STUB_RC=2 gate 'gh workflow run deploy.yml')" "a workflow start scans nothing"
check hold "$(CLAUDE_CODE_REMOTE=true STUB_RC=2 gate 'gh pr merge 1')" "a cloud session is not asked to accept a critical"
echo "$((n-f))/$n passed"
[ "$f" = 0 ]
