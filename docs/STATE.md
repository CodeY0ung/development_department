# STATE (overwrite at the end of every step; max 30 lines)

## Now
- New criteria are fixed (guides: results/vscode/design/classification_v2, symptom_v4, score_v2; "작은 경계" parts are drafts). UX decided: customer FAQ + inquiry form + my inquiries; team read-only board; FDE performance pages. UI not changed yet.
- Data in data/vscode/v2 (read its README): validation.jsonl 100 synthetic (no human check); test_draft.jsonl 100 real with DRAFT labels (63 have unsure; first 20 = blind20). Short: 기타 2, 판단 불가 5.
- Old 200-item golden set and v0-v6 (best v4 G3: classify .910, extract .855, score .850) are records only.
- Narrative doc https://claude.ai/artifact/4hK7xok7t3JAZ84LSYAeVj ; rules docs: classify .../KLhYHnBnUfK9EoQN3hdj7e, extract .../8hUCvPhmtUKgk5ERbrcULX, score .../RNaSi9yMZxb2rVJqiGoYCH

## Next
1. Build the Korean review quiz for test_draft (translate 100; hide draft/evidence/hint for blind20); owner reviews -> test.jsonl.
2. Meanwhile: new output schemas, per-label precision/recall, new v0 prompt, run v0 on validation (3 tasks).
3. Ask owner: tighten "기대 대 실제" (met in 94%+ of defects)? approve small-boundary drafts and guide gaps reported by labelers.
- Also pending: OS/area extraction options; context.clean must keep attachment markers; UI redesign; GitHub autofill SSL.

## Blocked
- Nothing.

## How to run
- Server: `DEV_LOGIN=1 python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`; client: `cd frontend && npx vite --host 127.0.0.1 --port 5173`.
- Old ladder: `python -m eval.ladder run <ver>` (old criteria). Tests: `python -m pytest tests -q`.
- Data: `python tools/data_build/v2/{validation_spec,collect_test,adjudicate_validation}.py`; check_validation.py and select_test.py take the agent output folder.
- PC setup: `.env` from `.env.example`, `docker compose up -d db`, `python -m alembic upgrade head`; register dev-{user,team,fde,admin}@example.com once. Node 22.11 is too old for Vite 8: `npm install --no-save --force @rolldown/binding-win32-x64-msvc@1.2.19`.
