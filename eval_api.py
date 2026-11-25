"""실데이터 평가 결과를 화면에 내려주는 API. 데이터는 ablation/results/real_full/csv 의 CSV에서 읽는다.

GET /results              평가 결과 화면 (results.html)
GET /api/eval/{task}      과제(cls|scoring|extract)별 요약·요인 효과·최종 후보·지표 설명
"""
import csv
import json
import math
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parent
CSV_DIR = ROOT / "ablation" / "results" / "real_full" / "csv"
sys.path.insert(0, str(ROOT / "ablation"))
import version_names as V  # noqa: E402

router = APIRouter()

# 지표 정의: (키, 화면 이름, 형식, 높을수록 좋은가, 설명)
TASK_META = {
    "cls": {
        "title": "분류",
        "primary": "exact_set_acc",
        "factors": [("R", "루브릭"), ("E", "빈값 규칙"), ("F", "Few-shot"), ("M", "마크다운"), ("C", "CoT")],
        "metrics": [
            ("exact_set_acc", "집합 정확도", "pct", True, "모델이 낸 라벨 집합이 정답 집합과 정확히 같은 비율. 기권(빈 집합)도 정답이 판정 불가일 때만 맞다."),
            ("micro_f1", "micro-F1", "pct", True, "모든 라벨의 맞춤·틀림을 합쳐 계산한 F1. 건수가 많은 라벨의 영향이 크다."),
            ("macro_f1", "macro-F1", "pct", True, "라벨별 F1의 단순 평균. 건수가 적은 라벨도 똑같이 반영한다."),
            ("abstain_recall(빈값)", "빈값 재현율", "pct", True, "정답이 판정 불가인 건 중 모델이 기권한 비율. 해당 건수가 적어 신뢰도가 낮다."),
            ("false_abstain(과잉기권)", "과잉 기권률", "pct", False, "정답이 라벨인데 모델이 기권한 비율. 낮을수록 좋다."),
            ("parse_fail", "파싱 실패", "int", False, "응답에서 라벨을 읽지 못한 건수."),
        ],
    },
    "scoring": {
        "title": "점수",
        "primary": "qwk",
        "factors": [("CL", "체크리스트"), ("SEC", "인젝션 방어"), ("FEW", "Few-shot"), ("EVID", "근거 인용"), ("MD", "마크다운")],
        "metrics": [
            ("qwk", "QWK", "dec", True, "점수 순서(0<1<2)를 반영한 일치도. 멀리 틀릴수록 크게 감점한다. 1에 가까울수록 좋다."),
            ("exact", "완전일치", "pct", True, "모델 점수가 정답 점수와 같은 비율."),
            ("mae", "MAE", "dec", False, "점수 차이의 평균 절대값. 낮을수록 좋다."),
            ("item_acc(5항목)", "항목 정확도", "pct", True, "체크리스트 5개 항목의 충족 판정이 정답과 일치한 비율."),
            ("parse_fail", "파싱 실패", "int", False, "점수를 얻지 못한 건수."),
        ],
    },
    "extract": {
        "title": "추출",
        "primary": "acc_os_and_symptom",
        "factors": [("R", "루브릭"), ("A", "없음 규칙"), ("F", "Few-shot"), ("EV", "근거 인용"), ("C", "추론 단계"), ("M", "마크다운")],
        "metrics": [
            ("acc_os_and_symptom", "동시 정확도", "pct", True, "os와 증상이 둘 다 맞은 비율. 이 과제의 대표 지표."),
            ("acc_os", "os 정확도", "pct", True, "os 필드가 정답과 일치한 비율."),
            ("acc_symptom", "증상 정확도", "pct", True, "증상 필드가 정답과 일치한 비율."),
            ("macro_f1_symptom", "증상 macro-F1", "pct", True, "증상 클래스별 F1의 평균. 건수가 적은 클래스도 똑같이 반영한다."),
            ("parse_fail", "파싱 실패", "int", False, "추출 결과를 얻지 못한 건수."),
        ],
    },
}
COST_METRICS = [
    ("cost_idx", "비용지수", "int", False, "평균 입력 토큰 + 5 × 평균 출력 토큰. 출력 단가가 입력의 약 5배라는 가정이다."),
    ("in_tok", "입력 토큰", "int", False, "호출당 평균 입력 토큰."),
    ("out_tok", "출력 토큰", "int", False, "호출당 평균 출력 토큰."),
    ("latency", "지연(초)", "dec", False, "호출당 평균 응답 시간."),
]


def _num(v):
    """CSV 문자열을 숫자로. 비었거나 NaN이면 None."""
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except ValueError:
        return v
    return None if math.isnan(x) else x


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{k: _num(v) for k, v in row.items()} for row in csv.DictReader(f)]


@router.get("/results")
def results_page() -> FileResponse:
    return FileResponse(ROOT / "results.html")


@router.get("/dataset")
def dataset_page() -> FileResponse:
    path = ROOT / "ablation" / "data_raw" / "dataset_ko.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="python ablation/build_dataset_viewer.py 를 먼저 실행하세요.")
    return FileResponse(path)


@router.get("/api/eval/{task}/prompt")
def eval_prompt(task: str, config: str) -> dict:
    """조합 하나의 시스템 프롬프트, 사용자 메시지 형식, 도구 스키마. 현재 코드가 만드는 프롬프트 그대로다."""
    if task not in TASK_META:
        raise HTTPException(status_code=404, detail=f"unknown task: {task}")
    import grid
    cfg = {c.cid: c for c in grid.configs(task)}.get(config)
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"unknown config: {config}")
    if task == "cls":
        user = "{문의 원문}"
        output = ("CoT 조합: 마지막 줄 '최종 라벨: ...'을 읽는다." if cfg.factors["C"] != "none"
                  else "응답에서 굵게 표시된 라벨을 읽는다(**빈값**이면 기권).")
    elif task == "scoring":
        wrap = bool(cfg.factors.get("SEC")) and cfg.factors.get("CL") == 1
        user = "<inquiry>\n{문의 원문}\n</inquiry>" if wrap else "{문의 원문}"
        output = ("체크리스트 조합: submit_score 도구를 강제 호출하고, 점수는 코드가 충족 개수로 계산한다."
                  if cfg.factors.get("CL") == 1 else "기준선: 응답 텍스트에서 0~2점 숫자를 읽는다.")
    else:
        user = "{문의 원문}"
        output = "submit_extract 도구를 강제 호출한다."
    return {
        "task": task, "config_id": cfg.cid, "version_id": V.version_id(task, cfg.cid),
        "version_name": V.version_name(task, cfg.cid),
        "combo_label": V.combo_label(task, {k: str(v) for k, v in cfg.factors.items()}),
        "system": cfg.system, "chars": len(cfg.system), "user_format": user, "output_note": output,
        "tool": cfg.tool,
    }


@router.get("/api/eval/{task}/confusion")
def eval_confusion(task: str, config: str, subset: str = "holdout") -> dict:
    """조합 하나의 혼동 행렬·클래스별 지표·오답 사례. subset: holdout | screen | all"""
    if task not in TASK_META:
        raise HTTPException(status_code=404, detail=f"unknown task: {task}")
    if subset not in ("holdout", "screen", "all"):
        raise HTTPException(status_code=400, detail="subset must be holdout|screen|all")
    import confusion_tools as C
    return C.build(task, config, subset)


@router.get("/api/eval/{task}")
def eval_data(task: str) -> dict:
    if task not in TASK_META:
        raise HTTPException(status_code=404, detail=f"unknown task: {task}")
    summary = _read(CSV_DIR / f"{task}_screen_summary.csv")
    effects = _read(CSV_DIR / f"{task}_screen_factor_effects.csv")
    finalists = [r for r in _read(CSV_DIR / "finalists_screen_vs_holdout.csv") if r.get("task") == task]
    # 버전 이름과 조합 설명이 CSV에 없으면 여기서 채운다
    keys = [k for k, _ in TASK_META[task]["factors"]]
    for r in summary:
        cid = r["config_id"]
        if not r.get("version_name") and r.get("version_name") != "":
            r["version_name"] = V.version_name(task, cid)
        r["version_id"] = V.version_id(task, cid)
        r["combo_label"] = V.combo_label(task, V.factors_from_cid(task, cid))  # 조합 ID에서 복원 (CSV 숫자 열은 쓰지 않음)
    for r in finalists:
        cid = r["config_id"]
        r["version_id"] = V.version_id(task, cid)
        r["version_name"] = V.version_name(task, cid)
        r["combo_label"] = V.combo_label(task, V.factors_from_cid(task, cid))
    meta = TASK_META[task]
    return {
        "task": task,
        "title": meta["title"],
        "primary": meta["primary"],
        "factors": meta["factors"],
        "metrics": [dict(zip(("key", "label", "fmt", "higher_better", "desc"), m)) for m in meta["metrics"]],
        "cost_metrics": [dict(zip(("key", "label", "fmt", "higher_better", "desc"), m)) for m in COST_METRICS],
        "summary": summary,
        "effects": effects,
        "finalists": finalists,
        "ready": bool(summary),
        "finalists_ready": bool(finalists),
    }


# ------------------------------------------------------------------ 프롬프트 버전별 성능 (ablation/prompt_versions)

VERS_DIR = ROOT / "ablation" / "prompt_versions"
VERS_SEL = {"cls": "R1E0F1M0Cnone", "scoring": "CL1SEC1FEW0EVID0M0", "extract": "R1A1F0EV0C0M0"}
VERS_METRICS = {
    "cls": [("exact_set_acc", "집합 정확도", "pct"), ("macro_f1", "macro-F1", "pct"), ("cost_idx", "비용지수", "int")],
    "scoring": [("qwk", "QWK", "dec"), ("exact", "완전일치", "pct"), ("item_acc(5항목)", "항목 정확도", "pct"), ("cost_idx", "비용지수", "int")],
    "extract": [("acc_os_and_symptom", "동시 정확도", "pct"), ("acc_os", "OS 정확도", "pct"), ("acc_symptom", "증상 정확도", "pct"),
                ("macro_f1_symptom", "증상 macro-F1", "pct"), ("cost_idx", "비용지수", "int")],
}
VERS_TITLE = {"cls": "분류", "scoring": "점수", "extract": "추출"}


GOLDEN_PATH = ROOT / "ablation" / "prompt_opt" / "data" / "golden_sets.json"
GOLDEN = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))["sets"] if GOLDEN_PATH.exists() else []


@router.get("/api/versions")
def versions_api() -> dict:
    """프롬프트 조각 버전별 성능 변화. 원본은 prompt_versions/{과제}/{버전}/ 스냅샷과 log.jsonl이다."""
    import difflib
    log_path = VERS_DIR / "log.jsonl"
    log = [json.loads(l) for l in open(log_path, encoding="utf-8")] if log_path.exists() else []
    out = {}
    for task in ("cls", "scoring", "extract"):
        tdir = VERS_DIR / task
        if not tdir.exists():
            continue
        mans = {}
        for d in sorted(p for p in tdir.iterdir() if p.is_dir()):
            mp = d / "manifest.json"
            if mp.exists():
                mans[d.name] = json.loads(mp.read_text(encoding="utf-8"))

        def piece(ver, name):
            f = tdir / ver / f"{name}.txt"
            return f.read_text(encoding="utf-8") if f.exists() else ""

        versions = []
        for ver, man in sorted(mans.items(), key=lambda kv: int(kv[0][1:])):
            dev, test, notes = {}, {}, []
            for rec in log:
                if rec["과제"] != task or rec["버전"] != ver:
                    continue
                if rec["이벤트"] == "dev_result" and isinstance(rec.get("DEV결과"), dict):
                    dev.update(rec["DEV결과"])
                elif rec["이벤트"] == "test_result" and isinstance(rec.get("TEST결과"), dict):
                    test.update(rec["TEST결과"])
                if rec.get("비고"):
                    notes.append(f"{rec['시각']} {rec['이벤트']}: {rec['비고']}")
            parent = man.get("parent")
            pieces, diffs = {}, {}
            for name in man["sha256"]:
                pieces[name] = piece(ver, name)
            for name in (man["changed"] if parent else []):
                diffs[name] = list(difflib.unified_diff(piece(parent, name).splitlines(), piece(ver, name).splitlines(),
                                                        lineterm="", n=1))[2:]
            golden = None
            for g in GOLDEN:
                if g["task"] == task and test.get("split") in g["splits"]:
                    golden = g
            versions.append({"version": ver, "golden": golden, "parent": parent, "round": man.get("round"), "created": man.get("created"),
                             "changed": man.get("changed", []), "reason": man.get("reason", ""), "dev": dev, "test": test,
                             "notes": notes, "pieces": pieces, "diffs": diffs})
        gl = next((v["golden"] for v in versions if v["golden"]), None)
        for v in versions:  # 원래 버전(v1)은 같은 골든셋에서 기준선으로 함께 측정된다
            if v["version"] == "v1" and gl and not v["golden"]:
                v["golden"] = gl
        out[task] = {"title": VERS_TITLE[task], "selected": VERS_SEL[task], "primary": VERS_METRICS[task][0][0],
                     "metrics": [dict(zip(("key", "label", "fmt"), m)) for m in VERS_METRICS[task]], "versions": versions}
    return out


@router.get("/api/versions/analysis")
def versions_analysis() -> dict:
    """버전별 혼동 행렬·클래스별 지표·종합 지표 (ablation/prompt_opt/build_version_analysis.py가 만든 파일)."""
    p = VERS_DIR / "analysis.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
