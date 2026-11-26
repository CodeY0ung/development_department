# SPEC

## Goal
A VS Code maintainer-team issue triage assistant (see `PLAN.md` for the concept), built to find, per task, the prompt-engineering combination that performs best on real data, and to finish the project with performance pushed to its maximum.

Tasks: classification (5 labels), information-completeness scoring (0-2), extraction (os, symptom), known-issue linking (function calling), reply drafting (Korean output, English input).

## Requirements
1. **Model and calls**: only `claude-haiku-5-5`, only via `llm_config.get_client()` (headless `claude -p`, no API key). Model id and call settings live in `llm_config.py` only.
2. **Prompt layout**: every LLM call separates the system prompt from the user prompt. Main call parameters (max tokens, temperature if supported, stop conditions, timeout) are set explicitly per task in one config place, not scattered.
3. **Prompt-engineering techniques are kept as they are**: markdown template (M), few-shot (F), decomposition (D), prompt chaining (P), CoT (C), rubric (R), refuse-on-insufficient-info (A). Implementation: `vscode/combo_v1.py`.
4. **Structured output**: every task returns JSON constrained by a JSON Schema (classification included). No regex parsing of free text.
5. **Function calling**: read-only tools `search_known_issues`, `get_issue`, `request_missing_info`, at most 3 calls per issue. Requires a multi-turn check of `llm_config.py` first.
6. **Context engineering**: select which parts of the issue and which tool results enter the prompt, decide where they are placed, and manage state across calls and chained steps.
7. **Prefix-cache-aware layout**: stable content (role, rubric, few-shot, schema) first, variable content (issue text, tool results) last, so the cacheable prefix stays identical across calls.
8. **Multi-task composition**: classify, score, extract and link can be combined into one pipeline; compare running them as separate calls versus chained or merged calls.
9. **Harness around the work**: CLAUDE.md + docs/SPEC.md, STATE.md, HISTORY.md for state; hooks, skills and subagents added where they remove repeated manual work.
10. **Evaluation drives improvement, and comes last**: build all features first, then evaluate with the golden-set rules in `NOTES.md` (3-4), improve by metrics and confusion matrices, and stop when a new version is not distinguishable from the previous one.
11. **Evidence rule**: a case that claims to follow a document (paper, official docs) must come from a full-text read of that document, with the read range, unread parts and interpretation recorded per document in `eval/candidates.py`. A document that could not be read gets no case. Never present a preprint as peer reviewed.

## Definition of done
- All requirements above implemented and used by the service.
- Per-task best combination selected from the full 2^7 grid and compared with externally recommended combinations (arXiv, GitHub).
- Final golden-set evaluation reported with confidence intervals (synthetic included / real only).
- Bugzilla records preserved in the `archive/bugzilla` branch and worktree; main is fully VS Code based.
