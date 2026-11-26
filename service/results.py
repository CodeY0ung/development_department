"""평가 결과 화면용 데이터. 문서별 추천 조합 비교(results/vscode/lit)를 읽어 JSON으로 만든다.

GET /results      결과 화면 (service/static/results.html): 전체 비교 탭 + 문서별 탭
GET /api/results  문서 목록, 과제별 케이스(지표, 신뢰구간, 비용, 사용한 기법, 참고한 문서·내용), 케이스별 혼동 행렬

신뢰구간과 기준선 대비 차이는 sources_comparison.csv에서, 나머지 지표와 혼동 행렬은 저장된 응답(task_조합ID.json)에서 다시 계산한다.
"""
import csv
import json
from functools import lru_cache
from pathlib import Path

from eval import data as D
from eval import metrics as M
from eval.candidates import RECIPES, RECOMMENDED_NOT_USED, SOURCES
from llm_config import MODEL

ROOT = Path(__file__).resolve().parent.parent
LIT = ROOT / "results" / "vscode" / "lit"
SOURCES_CSV = LIT / "csv" / "sources_comparison.csv"

TASK_TITLES = {"classify": "분류", "score": "점수", "extract": "추출"}
TASK_HELP = {
    "classify": "이슈 하나를 5개 라벨 중 하나로 분류. 정답은 이슈에 붙은 라벨.",
    "score": "정보 완성도 0~2점. 정답은 직접 라벨링한 체크리스트 충족 개수(3개 이상 2점, 2개 1점).",
    "extract": "OS와 증상 두 값이 모두 맞아야 정답. 정답은 직접 라벨링한 값.",
}
# 과제별로 화면에 보여 줄 지표: (키, 이름, 형식)
METRIC_COLS = {
    "classify": [("acc", "정확도", "f"), ("macro_f1", "macro-F1", "f"), ("abstain_rate", "빈값 비율", "f"), ("parse_fail", "파싱 실패", "i")],
    "score": [("exact", "완전일치", "f"), ("qwk", "QWK", "f"), ("mae", "MAE", "f"), ("item_acc", "항목 정확도", "f"), ("parse_fail", "파싱 실패", "i")],
    "extract": [("acc_os_and_symptom", "OS+증상", "f"), ("acc_os", "OS", "f"), ("acc_symptom", "증상", "f"), ("macro_f1_symptom", "증상 macro-F1", "f"), ("parse_fail", "파싱 실패", "i")],
}
FACTOR_LABELS = {"R": "기준표", "F": "예시", "D": "분해", "P": "2호출", "C": "CoT", "A": "정보 부족 규칙"}
OS_LABELS = ["Windows", "macOS", "Linux", "Android", "iOS", "기타", "없음"]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


VARIANT_LABELS = {
    "shots5": "예시 5개(라벨당 1개)", "shots7": "예시 7개", "shots10": "예시 10개(라벨당 2개, 섞음)",
    "retr3": "유사 예시 3개 검색", "norule": "우선순위 규칙 제거", "ev": "항목별 증거 인용",
}


def _technique_labels(factors: dict, variant: str | None = None) -> list[str]:
    out = [FACTOR_LABELS[k] for k in ("R", "F", "D", "P", "C", "A") if factors.get(k)]
    out = [x for x in out if not (variant and x == "예시" and any(v in variant for v in ("shots", "retr")))]
    for v in (variant or "").split("+"):
        if v in VARIANT_LABELS:
            out.append(VARIANT_LABELS[v])
    if factors.get("M") == 2:
        out.append("XML 태그")
    return out or ["기법 없음"]


@lru_cache(maxsize=1)
def _items():
    return D.load_items()


def _rows(task: str, cid: str) -> list[dict]:
    path = LIT / f"{task}_{cid}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    return sorted(rows, key=lambda r: r["idx"])


def _matrix(name: str, labels: list[str], extras: list[str], pairs: list[tuple[str, str]]) -> dict:
    cols = labels + extras
    counts = [[0] * len(cols) for _ in labels]
    for g, p in pairs:
        if g in labels:
            counts[labels.index(g)][cols.index(p) if p in cols else len(cols) - 1] += 1
    return {"name": name, "rows": labels, "cols": cols, "counts": counts}


def _confusions(task: str, rows: list[dict], metas: list[dict]) -> list[dict]:
    if task == "classify":
        pairs = [(m["cls"], r["pred"] if r["pred"] in D.LABELS else ("빈값" if r["pred"] == "" else "실패")) for r, m in zip(rows, metas)]
        return [_matrix("라벨", D.LABELS, ["빈값", "실패"], pairs)]
    if task == "score":
        pairs = [(str(M.gold_score(m)), str(r["pred"]) if r["pred"] in (0, 1, 2) else "실패") for r, m in zip(rows, metas)]
        return [_matrix("점수", ["0", "1", "2"], ["실패"], pairs)]
    pred = [r["pred"] if isinstance(r["pred"], dict) else {} for r in rows]
    sym = [(m["symptom"], p.get("symptom", "실패")) for p, m in zip(pred, metas)]
    ops = [(m["os"], p.get("os", "실패")) for p, m in zip(pred, metas)]
    return [_matrix("증상", M.SYMPTOMS, ["실패"], sym), _matrix("OS", OS_LABELS, ["실패"], ops)]


def _case(task: str, r: dict) -> dict:
    src = r["source"]
    recipe = RECIPES[src][task]
    factors = recipe["factors"]
    variant = recipe.get("variant")
    rows = _rows(task, r["config_id"])
    metas = [_items()[x["idx"]][1] for x in rows]
    full = M.METRICS[task](rows, metas)
    real_rows = [x for x, m in zip(rows, metas) if not m["synthetic"]]
    real = M.METRICS[task](real_rows, [m for m in metas if not m["synthetic"]])
    keys = [k for k, _, _ in METRIC_COLS[task]]
    return {
        "task": task, "source": src, "source_title": SOURCES[src]["name"], "source_kind": SOURCES[src]["kind"],
        "source_short": SOURCES[src]["short"], "source_url": SOURCES[src]["url"], "source_read": SOURCES[src]["read"], "config_id": r["config_id"], "note": recipe["note"],
        "techniques": _technique_labels(factors, variant), "factors": factors, "variant": variant,
        "n": int(r["n"]), "acc": _num(r["item_acc"]), "acc_lo": _num(r["item_acc_ci_lo"]), "acc_hi": _num(r["item_acc_ci_hi"]),
        "primary_name": r["primary_metric"], "primary_all": _num(r["primary_all"]), "primary_real": _num(r["primary_real_only"]),
        "metrics": {k: full.get(k) for k in keys}, "metrics_real": {k: real.get(k) for k in keys},
        "diff": _num(r["diff_vs_lean"]), "diff_lo": _num(r["diff_vs_lean_ci_lo"]), "diff_hi": _num(r["diff_vs_lean_ci_hi"]),
        "cost": _num(r["cost_idx"]), "perf": M.cost_of(rows), "calls": _num(r["calls"]), "errors": int(float(r["errors"])),
        "is_lean": src == "control", "confusions": _confusions(task, rows, metas),
    }


def _classify_analysis() -> dict:
    """분류 케이스 7개의 판정을 이슈 단위로 겹쳐 본다: 모든 케이스가 맞힌 이슈, 모두 틀린 이슈, 케이스마다 갈린 이슈."""
    from eval.candidates import recipe_cases
    from service import prompts as P
    items = _items()
    per_case = {}
    for src, c in recipe_cases("classify"):
        cid = P.make_spec("classify", c["factors"], variant=c.get("variant")).cid
        per_case[src] = {r["idx"]: r["pred"] for r in _rows("classify", cid)}
    gold = {i: items[i][1]["cls"] for i in range(len(items))}
    ok = lambda s, i: per_case[s][i] == gold[i]  # noqa: E731
    all_right = [i for i in gold if all(ok(s, i) for s in per_case)]
    all_wrong = [i for i in gold if not any(ok(s, i) for s in per_case)]
    lean = "control"
    versus = [{"source": s, "lean_only": sum(ok(lean, i) and not ok(s, i) for i in gold),
               "case_only": sum(ok(s, i) and not ok(lean, i) for i in gold)} for s in per_case if s != lean]
    examples = []
    for i in all_wrong:
        m = items[i][1]
        examples.append({"title": items[i][0].splitlines()[0][:110], "gold": gold[i], "lean_pred": per_case[lean][i] or "빈값",
                         "url": None if m["synthetic"] else f"https://github.com/microsoft/vscode/issues/{m['id']}"})
    return {"n": len(gold), "n_cases": len(per_case), "all_right": len(all_right), "all_wrong": len(all_wrong),
            "disagree": len(gold) - len(all_right) - len(all_wrong), "versus_lean": versus, "all_wrong_items": examples}


def build() -> dict:
    if not SOURCES_CSV.exists():
        return {"tasks": [], "sources": [], "error": "평가 결과가 없습니다. python -m eval.runner sources 를 먼저 실행하세요."}
    rows = list(csv.DictReader(open(SOURCES_CSV, encoding="utf-8-sig")))
    tasks = []
    for task, title in TASK_TITLES.items():
        cases = [_case(task, r) for r in rows if r["task"] == task]
        tasks.append({"id": task, "title": title, "help": TASK_HELP[task],
                      "metric_cols": [{"key": k, "name": n, "fmt": f} for k, n, f in METRIC_COLS[task]], "cases": cases})
    sources = []
    for src, info in SOURCES.items():
        covered = [t for t in TASK_TITLES if t in RECIPES.get(src, {})]
        sources.append({"id": src, "title": info["name"], "short": info["short"], "kind": info["kind"], "url": info["url"],
                        "links": info["links"], "read": info["read"], "trust": info["trust"], "found": info["found"],
                        "mapped": info["mapped"], "not_replicated": info["not_replicated"], "tasks": covered, "lean": src == "control"})
    return {"tasks": tasks, "sources": sources, "not_used": RECOMMENDED_NOT_USED, "classify_analysis": _classify_analysis(),
            "n_items": rows[0]["n"], "n_cases": len(rows),
            "n_sources": len({r["source"] for r in rows} - {"control"}), "model": MODEL}
