"""평가셋 중간 측정. 합계만 출력하고 저장한다(owner, 2026-11-27).

실행: python -m eval.test_once build        (검수 결과로 정답 파일을 만든다. 호출 없음)
      python -m eval.test_once run t1       (CURRENT 조합으로 한 번 실행)
      python -m eval.test_once report t1    (저장된 응답으로 합계를 다시 계산)

평가셋을 계속 평가셋으로 쓰려고 글 번호, 글 내용, 모델의 답, 오답 목록은 출력하지도 요약에 담지도 않는다.
test_runs/ 의 응답 파일에는 평가 글을 옮긴 근거가 들어 있으므로 프롬프트를 고치는 동안 열지 않는다.
정답: 소유자 검수(분류 v3, 증상 v5, 점수 v3 지침). 지금 프롬프트는 분류 v5, 점수 v5를 따르므로 지침이 바뀐 판정은 참고값이다.
"""
import collections
import datetime
import json
import subprocess
import sys

import llm_config
from eval import rules_eval as E
from service import triage_rules as T

GOLD = "test_v3review"  # 원본 초안과 검수 파일은 고치지 않는다. 지침 변경을 반영한 정답은 새 파일로 만든다.
OUT = E.OUT / "test_runs"


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip()]


def build():
    draft = {r["id"]: r for r in load(E.DATA / "test_draft_v3.jsonl")}
    review = {r["id"]: r for r in load(E.DATA / "test_review.jsonl")}
    assert set(draft) == set(review) and len(review) == 100 and all(r["reviewed"] for r in review.values())
    rows = []
    for i in sorted(review, key=lambda i: review[i]["order"]):
        d, a = draft[i], review[i]
        kind = a["type"]
        names = list(T.ITEM_NAMES[T.SCORE_TASK[kind]].values()) if kind in T.SCORE_TASK else []
        assert kind in E.TYPES and set(a["items"]) == set(names) and all(isinstance(v, bool) for v in a["items"].values())
        assert bool(a["symptoms"]) == (kind == "결함") and set(a["symptoms"]) <= set(E.SYMPTOMS) and set(a["tags"]) <= set(E.TAGS)
        items = {n: a["items"][n] for n in names}
        rows.append({"id": i, "title": d["title"], "body": d["body"],
                     "labels": {"type": kind, "tags": a["tags"], "symptoms": a["symptoms"], "items": items},
                     "score": T.compute_score(kind, items), "difficulty": "미지정", "synthetic": False, "blind": a["blind"],
                     "labeler": "owner", "guides": "classification_v3, symptom_v5, score_v3"})
    path = E.DATA / f"{GOLD}.jsonl"
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    assert not path.exists() or path.read_text(encoding="utf-8") == text, "이미 있는 정답 파일과 내용이 다르다"
    path.write_text(text, encoding="utf-8")
    print(path.name, len(rows), "건 | 유형:", dict(collections.Counter(r["labels"]["type"] for r in rows)))


def run(name):
    gold = E.load_gold(GOLD)
    folder = OUT / name
    meta_path = folder / "run.json"
    folder.mkdir(parents=True, exist_ok=True)
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        assert meta["prompts"] == T.CURRENT, "이 실행은 다른 조합으로 기록됐다"
    else:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=E.ROOT).stdout.strip()
        meta = {"run": name, "date": datetime.datetime.now().isoformat(timespec="seconds"), "gold_version": GOLD,
                "model": llm_config.MODEL, "workers": E.WORKERS, "git_head": head, "prompts": dict(T.CURRENT),
                "note": "평가셋 중간 측정 1회. 합계만 확인"}
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    client = llm_config.get_client()
    where = f"test_runs/{name}/responses"
    for task in T.TASKS:
        items = gold if task == "classify" else E.targets(task, gold, E.load_store("classify", meta["prompts"], where))
        E.run_task(task, meta["prompts"], items, client, where)


def report(name):
    meta = json.loads((OUT / name / "run.json").read_text(encoding="utf-8"))
    gold = E.load_gold(meta["gold_version"])
    stores = E.stores_of(meta["prompts"], f"test_runs/{name}/responses")
    metrics = E.metrics_of(gold, stores)
    del metrics["errors"]  # 글별 오답은 남기지 않는다
    summary = {**meta, **metrics}
    (OUT / name / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "build":
        build()
    elif mode in ("run", "report") and len(sys.argv) == 3:
        if mode == "run":
            run(sys.argv[2])
        s = report(sys.argv[2])
        E.show(s)
        print(json.dumps({k: s[k] for k in ("classify", "symptom", "score_defect", "score_feature", "flow")}, ensure_ascii=False))
        print("오류 호출:", {t: v["errors"] for t, v in s["cost_speed"]["per_task"].items()},
              "| 호출 수:", {t: v["n"] for t, v in s["cost_speed"]["per_task"].items()})
    else:
        sys.exit("사용법: python -m eval.test_once build | run t1 | report t1")
