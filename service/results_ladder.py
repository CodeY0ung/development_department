"""버전 비교 화면 데이터(v0 대 v1). 저장된 응답만 읽고 모델은 호출하지 않는다.

GET /results/ladder      화면 (service/static/results_ladder.html)
GET /api/results/ladder  eval/ladder.py가 만든 요약 + 과제별 혼동 행렬, 시스템 프롬프트, 고친 문항·새 오답
"""
import json

from eval import data as D
from eval import ladder as L
from eval import metrics as M
from llm_config import MODEL
from service import chain
from service import prompts as P
from service.results_v0 import LABELS, OSES, SYMPTOMS, TITLES, _gold, _matrix, _pred

# 버전마다 변경 설명과 "새 버전"의 시스템 프롬프트를 정한다. 새 버전을 추가하면 여기에도 넣는다.
VERSIONS = {
    "v1": {"change": "과제 간 프롬프트 체이닝만 추가 (분류 → 추출 → 점수)", "parent": "v0", "spec": lambda task: chain.spec_v1(task)},
    "guide": {"change": "실습 가이드 조합: 분류 F(예시 3)·A·C·M, 추출 F(추론 예시)·A·C·M + 분류 결과 체이닝, 점수 R·F·A·C·M + 추출 결과 체이닝",
              "parent": "v1", "spec": lambda task: chain.spec_guide(task)},
    "v2": {"change": "실습 문서 기준 강화: guide에서 분류 빈값 규칙을 강하게(근거 없으면 빈값), 추출 추론을 3단계(OS 단서, 증상 단서, 결론)로",
           "parent": "guide", "spec": lambda task: chain.spec_v2(task)},
    "v3": {"change": "v2에서 분류 빈값 규칙만 guide의 완화된 규칙으로 되돌림 (추출·점수는 v2와 같음)",
           "parent": "v2", "spec": lambda task: chain.spec_v3(task)},
    "v4": {"change": "v3에서 추출에만 항목 정의(OS·증상 루브릭)를 더함 (분류·점수는 v3와 같음)", "parent": "v3", "spec": lambda task: chain.spec_v4(task)},
    "v5": {"change": "v4에서 점수만 항목 5개의 판정으로 바꾸고 점수는 코드가 계산 (분류·추출은 v4와 같음)", "parent": "v4", "spec": lambda task: chain.spec_v5(task)},
    "v6": {"change": "v5에서 점수의 steps 기준에 두 단계 이상이라는 조건 한 문장을 더함 (라벨링 가이드에 있던 조건)", "parent": "v5", "spec": lambda task: chain.spec_v6(task)},
    "v3repeat": {"change": "v3를 바꾸지 않고 다시 실행 (실행 간 변동 측정)", "parent": "v3", "spec": lambda task: chain.spec_v3(task)},
}
BASELINE = {"v0": {"change": "기법을 모두 끈 기본 프롬프트 (기준선)", "parent": None}}
DEFAULT = "v1"


def changes() -> dict:
    """버전마다 바뀐 내용: 설명과, 부모 버전과 비교한 과제별 프롬프트 차이(unified diff)."""
    import difflib
    out = []
    for ver, info in {**BASELINE, **VERSIONS}.items():
        parent = info.get("parent")
        diffs = {}
        if parent:
            for task in chain.STAGES:
                before = chain.SPECS[parent](task).system.splitlines()
                after = chain.SPECS[ver](task).system.splitlines()
                text = "\n".join(difflib.unified_diff(before, after, f"{parent}/{task}", f"{ver}/{task}", lineterm="", n=2))
                diffs[task] = text or "(변경 없음)"
        out.append({"version": ver, "parent": parent, "change": info["change"],
                    "evaluated": (L.OUT / f"{ver}_summary.json").exists(), "diffs": diffs})
    return {"items": out}


def versions() -> list[dict]:
    """화면에서 고를 수 있는 버전 목록. 요약 파일이 있는 버전만 보인다."""
    out = []
    for ver, info in VERSIONS.items():
        path = L.OUT / f"{ver}_summary.json"
        if path.exists():
            out.append({"version": ver, "change": info["change"], "updated": path.stat().st_mtime})
    return out


def _matrices(task, rows, metas):
    if task == "classify":
        return [_matrix("분류 라벨", LABELS, [(m["cls"], _pred(task, r)) for r, m in zip(rows, metas)])]
    if task == "score":
        return [_matrix("점수 (0~2)", ["0", "1", "2"], [(_gold(task, m), _pred(task, r)) for r, m in zip(rows, metas)])]
    return [_matrix(name, labels, [(m[k], _pred(task, r, k)) for r, m in zip(rows, metas)])
            for name, labels, k in (("증상", SYMPTOMS, "symptom"), ("OS", OSES, "os"))]


def _text(task, pred):
    return f"{pred['os']} / {pred['symptom']}" if task == "extract" else ("빈값" if pred == "" else str(pred))


def build(version: str = DEFAULT) -> dict:
    if version not in VERSIONS:
        return {"error": f"알 수 없는 버전입니다: {version}"}
    vinfo = VERSIONS[version]
    path = L.OUT / f"{version}_summary.json"
    if not path.exists():
        return {"error": f'결과가 없습니다. python -m eval.ladder run {version} --note "..." 를 먼저 실행하세요.'}
    summary = json.loads(path.read_text(encoding="utf-8"))
    items = D.load_items()
    metas = [m for _, m in items]
    repeat_path = L.OUT / "v0repeat_summary.json"  # 변경 없이 v0를 다시 실행한 결과(반복 실행 변동)
    repeat = json.loads(repeat_path.read_text(encoding="utf-8")) if repeat_path.exists() else None
    tasks = []
    for task in chain.STAGES:
        old, new = L.v0_rows(task), L.load_rows(task, version)
        info = summary["tasks"][task]

        def examples(idxs, task=task, old=old, new=new):
            out = []
            for i in idxs:
                gold = f"{metas[i]['os']} / {metas[i]['symptom']}" if task == "extract" else _gold(task, metas[i])
                out.append({"idx": i, "title": items[i][0].split("\n", 1)[0][:120], "synthetic": bool(metas[i]["synthetic"]),
                            "gold": gold, "v0": _text(task, old[i]["pred"]), "new": _text(task, new[i]["pred"]),
                            "upstream": None if task == "classify" else _text(chain.UPSTREAM[task], new[i]["upstream"])})
            return out

        rep = None
        if repeat:
            again = L.load_rows(task, "v0repeat")
            r = repeat["tasks"][task]
            rep = {"value": r["new"][r["primary"]], "diff": r["diff"], "diff_ci": r["diff_ci"],
                   "changed_pred": sum(old[i]["pred"] != again[i]["pred"] for i in range(len(items)))}
        tasks.append({"id": task, "title": TITLES[task], "repeat": rep, **info,
                      "fixed": examples(info["fixed"]), "broken": examples(info["broken"]),
                      "matrices_v0": _matrices(task, old, metas), "matrices_new": _matrices(task, new, metas),
                      "system_v0": P.make_spec(task, P.factor_dict()).system, "system_new": vinfo["spec"](task).system})
    return {"model": MODEL, "n": len(items), "version": version, "gold_version": summary.get("gold_version", "g1"), "change": vinfo["change"], "tasks": tasks,
            "speed_cap_p95_sec": M.SPEED_CAP_P95_SEC, "speed_cap_met": summary["speed_cap_met"],
            "flow_v0": summary["flow_v0_parallel_estimate"], "flow_new": summary["flow_new"]}
