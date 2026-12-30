#!/bin/bash
# Regression cases for runs.py: a /pilot run that stops anywhere is continued by any machine or session.
# Run on Linux: bash tests/runs-cases.sh. Each "machine" is its own clone and session id. Exit 1 on any failure.
HERE=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); n=0; f=0; trap 'rm -rf "$T"' EXIT
check() { n=$((n+1)); [ "$1" = "$2" ] || { f=$((f+1)); echo "FAIL want [$1] got [$2]: $3"; }; }
export GIT_CONFIG_GLOBAL="$T/gitconfig"
git config --global user.email t@example.com; git config --global user.name t; git config --global init.defaultBranch main
R=.claude/skills/pilot/scripts/runs.py
item() { printf '\n### %s\n- **Id:** %s\n- **Status:** %s\n' "$1" "$1" "$2"; }
git init -q --bare "$T/o"; git clone -q "$T/o" "$T/seed" 2>/dev/null; cd "$T/seed" || exit 1
mkdir -p .claude/skills/pilot/scripts .claude/graph docs; cp "$HERE/shared/runs.py" $R; cp "$HERE/shared/graph.py" .claude/graph/
printf '.claude/pilot/\n__pycache__/\n' > .gitignore; { echo '# Roadmap'; for i in a b c; do item $i open; done; } > docs/roadmap.md; echo 1 > app
git add -A; git commit -qm base; git push -q origin main 2>/dev/null
for m in one two three; do git clone -q "$T/o" "$T/$m"; done
on() { local m=$1; shift; (cd "$T/$m" && CLAUDE_CODE_SESSION_ID=$m "$@" 2>&1); }
run() { local m=$1; shift; on "$m" python3 $R "$@"; }
rc() { local m=$1; shift; run "$m" "$@" >/dev/null; echo $?; }
push() { on "$1" git push -q -u origin HEAD >/dev/null; echo $?; }
age() { # age <machine> <seconds> [until]: the record was last saved that long ago
  on "$1" python3 -c "import glob,json,sys,time; p=glob.glob('.claude/pilot/runs/*.json')[0]; r=json.load(open(p)); r['updated']=int(time.time())-int(sys.argv[1]); r.update({'until':int(time.time())-int(sys.argv[1])} if r['status']=='paused' else {}); json.dump(r,open(p,'w'))" "$2"
  on "$1" git commit -qam age; push "$1" >/dev/null; }

check 1 "$(run one list | grep -c 'no unfinished run')" "nothing yet"
check 1 "$(rc one start --goal g --items a)" "never on the default branch"
on one git checkout -q -b run/x; echo dirty > "$T/one/app"
check 0 "$(rc one start --goal 'do all; "quoted" --prod' --items a,b --answers ship=hold)" "starts on its own branch"
check ".claude/pilot/runs/run-x.json" "$(on one git show --name-only --format= HEAD)" "commits the record and nothing else"
check " M app" "$(on one git status --porcelain)" "the work in hand is untouched"
check 1 "$(rc one start --goal g --items a)" "one run per branch"
on one git commit -qam "feat: a"; run one save --item a --stage dev --next 'qa on a' >/dev/null; check 0 "$(push one)" "pushed"
check 1 "$(run one list | grep -c '^mine: run/x - do all; "quoted" --prod - 0/2 ended')" "its own session sees it as its own"
check 1 "$(run two list | grep -c '^held: run/x')" "a live run is held for everyone else"
check 1 "$(run two list | grep -c 'left: a (after dev), b')" "and shows the stage it reached"
check 1 "$(rc two take run/x)" "and cannot be taken"
git clone -q "$T/o" "$T/four"; check 0 "$(rc four take run/x --force)" "unless a person says that session is gone"

# A limit: paused until its reset, then free.
run one pause --until $(( $(date +%s) + 3000 )) --why '5-hour limit' >/dev/null; push one >/dev/null
check 1 "$(run two list | grep -c '^held: run/x.*paused until.*5-hour limit')" "a paused run waits for its own session first"
age one 3600; check 1 "$(run two list | grep -c '^free: run/x')" "past its wake-up it is free"
check 0 "$(rc two take run/x)" "another machine takes it"; check run/x "$(on two git branch --show-current)" "on the run's branch"
check "feat: a" "$(on two git log --format=%s --grep=feat -1)" "with its commits"
# Two take it at once: git lets one through.
run three take run/x >/dev/null; check 0 "$(push two)" "the first push wins"; check 1 "$(push three)" "the second is refused"
check 1 "$(run one save --item a --stage qa >/dev/null; push one)" "the old session's next push is refused"
on one git reset -q --hard origin/run/x; on one git fetch -q; on one git reset -q --hard origin/run/x
check 1 "$(rc one save --item a --stage qa)" "and once it has the new state, it is told to stop"
check 1 "$(rc one pause --until 9999999999 --why x)" "it cannot pause it"; check 1 "$(rc one close --force)" "nor close it"
on three git reset -q --hard '@{u}'

# Finished here, visible there before anything is merged.
{ echo '# Roadmap'; item a done; item b open; item c open; } > "$T/two/docs/roadmap.md"; on two git commit -qam "log a"
run two save --item a --stage done --add d >/dev/null; push two >/dev/null
check 1 "$(run one list | grep -c 'finished, not merged: a on run/x')" "an item finished on an unmerged branch is not done twice"
check 1 "$(run three list | grep -c 'left: b, d')" "added work is on the list"
check 1 "$(rc two close)" "a run with work left does not close"
run two save --item b --stage failed >/dev/null; run two save --drop d >/dev/null; check 0 "$(rc two close)" "ended items close it"; push two >/dev/null
check 0 "$(on two git ls-files .claude/pilot | grep -c .)" "a finished branch carries no record"
check 1 "$(run one list | grep -c 'no unfinished run')" "and nobody is offered it"
on two git checkout -q main; on two git merge -q --no-edit run/x; on two git push -q origin main 2>/dev/null
check 0 "$(run one list | grep -c 'not merged')" "merged work is just done"

# A session that died without a word, continued by one that may push only its own branch.
on one git checkout -q main; on one git pull -q; on one git checkout -q -b run/y; run one start --goal g2 --items b >/dev/null; push one >/dev/null
check 1 "$(run three list | grep -c '^held: run/y')" "silent for a minute is not gone"
age one 25000; on three git checkout -q main; on three git pull -q; on three git checkout -q -b claude/own
check 1 "$(rc three take run/y --onto main)" "only onto the branch in hand"
check 0 "$(rc three take run/y --onto claude/own)" "continued on its own branch"; check 0 "$(push three)" "which it can push"
check 1 "$(run two list | grep -c 'run - \|: claude/own')" "listed once, under the new branch"; check 0 "$(run two list | grep -c 'run/y')" "and not under the old one"
on three git commit -q --allow-empty -m wip; echo x >> "$T/three/app"; check 1 "$(rc three take run/y)" "never over uncommitted changes"
on two git remote set-url origin "$T/gone"; check 1 "$(run two list | grep -c 'could not fetch')" "offline says so"; check 1 "$(rc two take claude/own)" "and takes nothing"
git clone -q --single-branch "file://$T/o" "$T/cloud"; check 1 "$(run cloud list | grep -c 'claude/own')" "a clone of one branch still sees every run"

# The hooks around it.
block() { awk -v s="## § $1" 'index($0, s) == 1 {f=1} f && /^```bash/ {g=1; next} g && /^```/ {exit} g' "$HERE/shared/tpl-skill-guard.md" | sed 's/<PREFIX>/x/g'; }
W="$T/three"; mkdir -p "$W/.claude/hooks"; for h in close-out-gate.sh push-match.sh pilot-continue.sh scan-due.sh; do block $h > "$W/.claude/hooks/$h"; done
printf "GOVERNED_ROOTS='^app'\nDEPLOY_PATHS=''\n" > "$W/.claude/hooks/governed-paths.conf"
on three git checkout -q -- app; echo log > "$W/docs/project-log.md"; on three git add docs; on three git commit -qm log; echo 9 > "$W/app"; on three git commit -qam "feat: half a task"
gate() { local c; c=$(jq -n --arg c "$1" '{tool_input: {command: $c}}'); (cd "$W" && printf '%s' "$c" | CLAUDE_PROJECT_DIR="$W" bash .claude/hooks/close-out-gate.sh >/dev/null 2>&1; echo $?); }
check 0 "$(gate 'git push -u origin HEAD')" "a checkpoint of an open run is pushed without a log entry"
check 2 "$(gate 'git push origin HEAD:main')" "never to the default branch"
stop() { (cd "$W" && jq -n --argjson b "$1" '{session_id: "three", hook_event_name: "Stop", background_tasks: $b, session_crons: [{id: "x"}]}' | CLAUDE_PROJECT_DIR="$W" bash .claude/hooks/pilot-continue.sh | jq -r '.decision // "none"' 2>/dev/null | grep . || echo ends); }
mkdir -p "$W/.claude/pilot"; printf 'now\nthree\n' > "$W/.claude/pilot/running"
check block "$(stop '[]')" "an idle run goes on, though its standing wake-up is set"
check ends "$(stop '[{"type":"subagent"}]')" "an agent in flight will wake it"
run three pause --until $(( $(date +%s) + 600 )) --why '7-day limit' >/dev/null; check ends "$(stop '[]')" "a paused run may end its turn"
due() { (cd "$W" && CLAUDE_CODE_SESSION_ID=$1 CLAUDE_PROJECT_DIR="$W" bash .claude/hooks/scan-due.sh | jq -r .systemMessage 2>/dev/null | grep -c 'continued by typing /pilot'); }
check 1 "$(due three)" "its session is told of it at the start"; check 0 "$(due other)" "another is not, while it is held"
run three close --force >/dev/null; check 2 "$(gate 'git push')" "once closed, the close-out gate is back"

# One workflow on every machine: only the deploy skill and the scanner note say what a cloud session is.
check 0 "$(grep -ci 'in a cloud session\|CLAUDE_CODE_REMOTE' "$HERE/shared/tpl-commands.md")" "no command has a cloud version of a rule"
echo "$((n-f))/$n passed"
[ "$f" = 0 ]
