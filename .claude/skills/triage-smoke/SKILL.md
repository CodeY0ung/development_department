---
name: triage-smoke
description: Quick end-to-end check that the triage service (classify, score, extract, tool-calling link and answer) still works after a code change. Use after editing service/ or llm_config.py.
---

# Triage smoke test

> **OLD criteria only (200-item golden set and the old service pipeline, which the service still uses; `service/triage_rules.py` is not wired in yet).** For the criteria in force since 2026-11-27 see `docs/STATE.md`, `data/vscode/v2/README.md` and the run-eval skill's "New criteria" section.

Cheap check (about 10 LLM calls). Not an evaluation; do not report accuracy from it.

1. Wiring of the evaluation harness (2 combinations x 4 issues per task):
   `EVAL_WORKERS=8 PYTHONIOENCODING=utf-8 python -m eval.runner smoke`
   Expect `errors: 0` on every line. Output goes to `results/vscode/_smoke`; delete that folder afterwards.
2. Full pipeline on one golden issue (separate mode with tool-calling answer):
   ```
   PYTHONIOENCODING=utf-8 python -c "
   import json,sys; sys.path.insert(0,'.')
   from service import pipeline
   g=[json.loads(l) for l in open('data/vscode/golden_g1.jsonl',encoding='utf-8')][10]
   st=pipeline.run_pipeline(g['summary']+'\n'+g['body'],'separate',link=True)
   print(st.classify,st.score,st.extract,st.stats,st.trace); print(st.answer)"
   ```
   Check: cited issue numbers appear in the trace's tool results, the answer is Korean, no invented versions or dates.
3. Prefix cache: `python -m eval.runner cache_probe` should show `cache_read_tok` greater than 0 from the second call on.
4. If a step fails, fix the cause; do not skip hooks or loosen the schema to make it pass.
