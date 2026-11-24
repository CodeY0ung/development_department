"""기법 분해 버전별 성능 평가.

실행:
  python ablation/run_eval.py cls                 # 분류 전 버전
  python ablation/run_eval.py scoring             # 점수 전 버전
  python ablation/run_eval.py cls v1 v2           # 일부 버전만

결과: ablation/results/{task}_{version}.json, 이후 export_csv로 CSV 생성
"""
import json
import os
import statistics
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from common import parallel  # noqa: E402
from data import GOLD_CLS, GOLD_SCORE  # noqa: E402
from data_extract import GOLD_EXTRACT  # noqa: E402
import extract_ladder as EL  # noqa: E402
import cls_ladder as CL  # noqa: E402
import scoring_ladder as SL  # noqa: E402
import scoring_versions as S  # noqa: E402  (to_score, KEYS)

RUNS = 2
COST_RATIO = 5  # 비용지수 = 평균 입력토큰 + COST_RATIO * 평균 출력토큰 (출력 단가가 입력의 약 5배라는 가정)
RESULTS = os.path.join(HERE, "results")
os.makedirs(RESULTS, exist_ok=True)


def safe(fn, version, inquiry):
    try:
        return fn(version, inquiry)
    except Exception as e:  # 실패도 지표에 반영한다
        return {"pred": "ERR", "met": None, "in_tok": 0, "out_tok": 0, "latency": 0.0,
                "raw": "", "error": f"{type(e).__name__}: {e}"}


def cost_fields(rows):
    in_mean = statistics.mean(r["in_tok"] for r in rows)
    out_mean = statistics.mean(r["out_tok"] for r in rows)
    return {
        "in_tok": in_mean,
        "out_tok": out_mean,
        "cost_idx": in_mean + COST_RATIO * out_mean,
        "latency": statistics.mean(r["latency"] for r in rows),
    }


def run_grid(fn, version, items):
    tasks = [(run, idx) for run in range(RUNS) for idx in range(len(items))]
    outs = parallel(lambda t: safe(fn, version, items[t[1]][0]), tasks)
    rows = []
    for (run, idx), out in zip(tasks, outs):
        rows.append({"run": run, "idx": idx, "inquiry": items[idx][0], **out})
    return rows


# ---------------- 분류 지표 ----------------
CLS_CLASSES = ["기능 오류", "성능 저하", "UI/표시", "기타", ""]


def cls_metrics(rows):
    gold = {i: g for i, (_, g) in enumerate(GOLD_CLS)}
    n = len(rows)
    correct = [r["pred"] == gold[r["idx"]] for r in rows]
    non_empty = [r for r in rows if gold[r["idx"]] != ""]
    empty = [r for r in rows if gold[r["idx"]] == ""]

    f1s = []
    for c in CLS_CLASSES:
        tp = sum(1 for r in rows if r["pred"] == c and gold[r["idx"]] == c)
        fp = sum(1 for r in rows if r["pred"] == c and gold[r["idx"]] != c)
        fn = sum(1 for r in rows if r["pred"] != c and gold[r["idx"]] == c)
        p = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * p * rc / (p + rc) if p + rc else 0.0)

    by_idx = {}
    for r in rows:
        by_idx.setdefault(r["idx"], {})[r["run"]] = r["pred"]
    consistent = sum(1 for v in by_idx.values() if len(set(v.values())) == 1) / len(by_idx)

    return {
        "acc": sum(correct) / n,
        "acc_nonempty": sum(r["pred"] == gold[r["idx"]] for r in non_empty) / len(non_empty),
        "empty_recall": sum(r["pred"] == "" for r in empty) / len(empty),
        "false_empty": sum(r["pred"] == "" for r in non_empty) / len(non_empty),
        "macro_f1": sum(f1s) / len(f1s),
        "parse_fail": sum(r["pred"] in ("?", "ERR") for r in rows),
        "consistency": consistent,
        **cost_fields(rows),
    }


# ---------------- 점수 지표 ----------------
def qwk(gold, pred, k=3):
    """가중 카파 (이차 가중). pred가 유효 범위 밖인 항목은 호출 전에 제외한다."""
    O = [[0] * k for _ in range(k)]
    for g, p in zip(gold, pred):
        O[g][p] += 1
    n = len(gold)
    if n == 0:
        return 0.0
    row = [sum(O[i]) for i in range(k)]
    col = [sum(O[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = (i - j) ** 2 / (k - 1) ** 2
            num += w * O[i][j]
            den += w * row[i] * col[j] / n
    return 1 - num / den if den else 0.0


def score_metrics(rows):
    gold_score = {i: S.to_score(sum(c == "1" for c in bits)) for i, (_, bits) in enumerate(GOLD_SCORE)}
    gold_bits = {i: bits for i, (_, bits) in enumerate(GOLD_SCORE)}
    n = len(rows)
    valid = [r for r in rows if r["pred"] in (0, 1, 2)]
    exact = sum(r["pred"] == gold_score[r["idx"]] for r in rows)
    mae = statistics.mean(abs(r["pred"] - gold_score[r["idx"]]) for r in valid) if valid else float("nan")
    kappa = qwk([gold_score[r["idx"]] for r in valid], [r["pred"] for r in valid])

    item_acc = None
    if rows and rows[0].get("met") is not None:
        keys = list(S.KEYS)
        hits = total = 0
        for r in rows:
            if r["met"] is None:
                continue
            for k_i, key in enumerate(keys):
                total += 1
                hits += int(r["met"][key]) == int(gold_bits[r["idx"]][k_i])
        item_acc = hits / total if total else None

    by_idx = {}
    for r in rows:
        by_idx.setdefault(r["idx"], {})[r["run"]] = r["pred"]
    consistent = sum(1 for v in by_idx.values() if len(set(v.values())) == 1) / len(by_idx)

    return {
        "exact": exact / n,
        "mae": mae,
        "qwk": kappa,
        "item_acc": item_acc,
        "parse_fail": sum(r["pred"] not in (0, 1, 2) for r in rows),
        "consistency": consistent,
        **cost_fields(rows),
    }


# ---------------- 추출 지표 ----------------
EXTRACT_FIELDS = ["asset_id", "os", "symptom"]


def extract_metrics(rows):
    n = len(rows)

    def is_dict(r):
        return isinstance(r["pred"], dict)

    def hit(r, key):
        gold = GOLD_EXTRACT[r["idx"]]
        return is_dict(r) and r["pred"].get(key) == gold[1 + EXTRACT_FIELDS.index(key)]

    def macro_f1(key, classes):
        gi = 1 + EXTRACT_FIELDS.index(key)
        f1s = []
        for c in classes:
            pred_c = lambda r: is_dict(r) and r["pred"].get(key) == c  # noqa: E731
            tp = sum(1 for r in rows if pred_c(r) and GOLD_EXTRACT[r["idx"]][gi] == c)
            fp = sum(1 for r in rows if pred_c(r) and GOLD_EXTRACT[r["idx"]][gi] != c)
            fn = sum(1 for r in rows if not pred_c(r) and GOLD_EXTRACT[r["idx"]][gi] == c)
            p = tp / (tp + fp) if tp + fp else 0.0
            rc = tp / (tp + fn) if tp + fn else 0.0
            f1s.append(2 * p * rc / (p + rc) if p + rc else 0.0)
        return sum(f1s) / len(f1s)

    by_idx = {}
    for r in rows:
        key_tuple = tuple(sorted(r["pred"].items())) if is_dict(r) else ("ERR",)
        by_idx.setdefault(r["idx"], {})[r["run"]] = key_tuple
    consistent = sum(1 for v in by_idx.values() if len(set(v.values())) == 1) / len(by_idx)

    return {
        "acc_asset": sum(hit(r, "asset_id") for r in rows) / n,
        "acc_os": sum(hit(r, "os") for r in rows) / n,
        "acc_symptom": sum(hit(r, "symptom") for r in rows) / n,
        "acc_all": sum(all(hit(r, k) for k in EXTRACT_FIELDS) for r in rows) / n,
        "macro_f1_os": macro_f1("os", EL.OS_ENUM),
        "macro_f1_symptom": macro_f1("symptom", EL.SYMPTOM_ENUM),
        "parse_fail": sum(not is_dict(r) for r in rows),
        "consistency": consistent,
        **cost_fields(rows),
    }


def fmt(v, pct=False):
    if v is None:
        return "-"
    if isinstance(v, float) and v != v:
        return "nan"
    if pct:
        return f"{v:.1%}"
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def run_task(task, versions):
    if task == "cls":
        fn, items, versions_all = CL.predict, GOLD_CLS, list(CL.PROMPTS)
        metrics = cls_metrics
        header = ["버전", "정확도", "빈값제외", "빈값재현율", "빈값오탐", "Macro-F1", "파싱실패", "일관성",
                  "입력토큰", "출력토큰", "비용지수", "지연(s)"]
        def row(name, m):
            return [name, fmt(m["acc"], True), fmt(m["acc_nonempty"], True), fmt(m["empty_recall"], True),
                    fmt(m["false_empty"], True), fmt(m["macro_f1"], True), fmt(m["parse_fail"]),
                    fmt(m["consistency"], True), fmt(m["in_tok"]), fmt(m["out_tok"]),
                    fmt(m["cost_idx"]), fmt(m["latency"])]
    elif task == "extract":
        fn, items, versions_all = EL.predict, GOLD_EXTRACT, list(EL.PROMPTS)
        metrics = extract_metrics
        header = ["버전", "정확도(전체)", "asset", "os", "symptom", "os MacroF1", "symptom MacroF1",
                  "파싱실패", "일관성", "입력토큰", "출력토큰", "비용지수", "지연(s)"]
        def row(name, m):
            return [name, fmt(m["acc_all"], True), fmt(m["acc_asset"], True), fmt(m["acc_os"], True),
                    fmt(m["acc_symptom"], True), fmt(m["macro_f1_os"], True), fmt(m["macro_f1_symptom"], True),
                    fmt(m["parse_fail"]), fmt(m["consistency"], True), fmt(m["in_tok"]), fmt(m["out_tok"]),
                    fmt(m["cost_idx"]), fmt(m["latency"])]
    else:
        fn, items, versions_all = SL.predict, GOLD_SCORE, list(SL.PROMPTS)
        metrics = score_metrics
        header = ["버전", "완전일치", "MAE", "QWK", "항목정확도", "파싱실패", "일관성",
                  "입력토큰", "출력토큰", "비용지수", "지연(s)"]
        def row(name, m):
            return [name, fmt(m["exact"], True), fmt(m["mae"]), fmt(m["qwk"]), fmt(m["item_acc"], True),
                    fmt(m["parse_fail"]), fmt(m["consistency"], True), fmt(m["in_tok"]), fmt(m["out_tok"]),
                    fmt(m["cost_idx"]), fmt(m["latency"])]

    targets = versions or versions_all
    table = [header]
    for v in targets:
        rows = run_grid(fn, v, items)
        with open(os.path.join(RESULTS, f"{task}_{v}.json"), "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        table.append(row(v, metrics(rows)))
        print(f"[{task}] {v} 완료", flush=True)

    lines = [" | ".join(r) for r in table]
    sep = " | ".join("---" for _ in header)
    print("\n".join([lines[0], sep] + lines[1:]))


if __name__ == "__main__":
    task = sys.argv[1] if len(sys.argv) > 1 else "cls"
    size = {"cls": GOLD_CLS, "scoring": GOLD_SCORE, "extract": GOLD_EXTRACT}[task]
    print(f"테스트셋 {len(size)}개 × {RUNS}회", flush=True)
    run_task(task, sys.argv[2:])
    import export_csv  # 결과 JSON -> CSV, confusion matrix 자동 생성
    export_csv.export(task, show=False)
