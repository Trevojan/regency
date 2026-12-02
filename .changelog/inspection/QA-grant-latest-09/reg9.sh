#!/bin/bash
# reg9.sh <export name>: QA-05 hz ko ex sib stack cdl; QA-06 n11 n14 (fx6) and gc (gc6, delete ** as sid delete); QA-07 git-lines-a (fx7, six grants)
C=$1; Q=/tmp/claude-0/-home-user-regency/dc20ab22-eaa8-5c2e-958b-8e9e75950e62/scratchpad/qa9; I=/home/user/regency/.changelog/inspection; P=$I/QA-grant-latest-05; S=$Q/$C/scripts; O=$Q/reg-$C; rm -rf $O; mkdir -p $O/tmp
export TMPDIR=$O/tmp HOME=$O/home PYTHONDONTWRITEBYTECODE=1; mkdir -p $HOME
unset CLAUDE_PROJECT_DIR CLAUDE_PLUGIN_DATA REGENCY_JD REGENCY_HOOK_STATE REGENCY_JUDGE_HOME
for k in $(env | grep -oE '^GIT_CONFIG_[A-Z0-9_]+'); do unset $k; done; unset CLAUDE_CODE_SESSION_ID CLAUDECODE
for p in hz ko ex; do python3 -I $P/$p.py $S > $O/$p.txt 2>&1; done
bash $P/sib-fixture.sh $O/sibfx >/dev/null 2>&1; python3 -I $P/sib.py $S $O/sibfx > $O/sib.txt 2>&1; python3 -I $P/stack.py $S $O/sibfx > $O/stack.txt 2>&1
bash $P/cdl-fixture.sh $O/cdlfx >/dev/null 2>&1; python3 -I $P/cdl.py $S $O/cdlfx > $O/cdl.txt 2>&1
# QA-06
R6=$(python3 -I $I/QA-grant-latest-06/fx6.py $S $O/f6 delete discard history layout)
for k in delete discard history layout; do for f in n11 n14; do REGENCY_HOOK_STATE=$O/f6/state REGENCY_JUDGE_HOME=$O/f6/home python3 -I $I/QA-grant-latest-06/lines.py $S $R6 $k $I/QA-grant-latest-06/$f-lines.txt >> $O/$f.txt 2>&1; done; done
bash $I/QA-grant-latest-06/gc6.sh $O/gc >/dev/null 2>&1
REGENCY_HOOK_STATE=$O/gc/state REGENCY_JUDGE_HOME=$O/gc/home python3 -I -c "import sys; sys.path.insert(0,'$S'); import judge; from pathlib import Path; judge.record({'session_id':'delete'}, Path('$O/gc/proj'), 'delete ** -- whole repo', 'Regent: message')"
REGENCY_HOOK_STATE=$O/gc/state REGENCY_JUDGE_HOME=$O/gc/home python3 -I $I/QA-grant-latest-06/lines.py $S $O/gc/proj delete $I/QA-grant-latest-06/gc-lines.txt > $O/gc.txt 2>&1
# QA-07
R7=$(python3 -I $I/QA-grant-latest-07/fx7.py $S $O/f7)
for k in a e d l r c; do REGENCY_HOOK_STATE=$O/f7/state REGENCY_JUDGE_HOME=$O/f7/home python3 -I $I/QA-grant-latest-06/lines.py $S $R7 $k $I/QA-grant-latest-07/git-lines-a.txt >> $O/gita.txt 2>&1; done
for p in hz ko ex sib stack cdl n11 n14 gc gita; do sed -i -E "s#$O/[a-z]*/?tmp[A-Za-z0-9_]*#<T>#g; s#$O/(sibfx|cdlfx|f6|f7|gc)#<F>#g; s#$Q/$C#<X>#g" $O/$p.txt; done
