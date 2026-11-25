#!/bin/bash
# 최종 시험(TEST) 한 번 측정: 개선 전(base)과 개선 후(v2)를 후보 5개로
cd /c/Users/hi/Desktop/dev/development_department
export EVAL_WORKERS=24 PYTHONIOENCODING=utf-8
for t in "cls_round.py base test" "cls_round.py v2 test" "opt_round.py scoring base test" "opt_round.py scoring v2 test" "opt_round.py extract base test" "opt_round.py extract v2 test"; do
  echo "=== $t $(date +%H:%M:%S)"
  python -u ablation/prompt_opt/$t
done
echo "=== 전체 완료 $(date +%H:%M:%S)"
