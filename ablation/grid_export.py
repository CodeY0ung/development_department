"""기법 조합 결과 -> CSV 내보내기 + confusion matrix + 요인 효과 + 파레토 분석.

실행: python ablation/grid_export.py [cls|scoring|extract]  (생략 시 전부)

출력 (ablation/results/grid/csv/):
  {task}_summary.csv          조합별 지표 (요인 값 + 지표 + 비용)
  {task}_rows.csv             모든 응답 행 (조합, 문항, 정답, 예측, 정오, 토큰, 원문)
  {task}_confusion_long.csv   조합·필드·정답·예측별 건수
  confusion/{task}/{cid}_{field}.csv   조합별 confusion matrix (행=정답, 열=예측)
  {task}_factor_effects.csv   요인별 주효과 (요인 켰을 때 - 껐을 때)
  {task}_pareto.csv           품질-비용 파레토 최적 조합 표시
"""
import csv
import glob
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from data_hard import HARD_CLS, HARD_EXTRACT, HARD_SCORE  # noqa: E402
import extract_ladder as EL  # noqa: E402
import scoring_versions as S  # noqa: E402

ROOT = os.path.join(HERE, "results", "grid")
OUT = os.path.join(ROOT, "csv")
CM_DIR = os.path.join(OUT, "confusion")
COST_RATIO = 5  # 비용지수 = 평균 입력토큰 + 5 × 평균 출력토큰 (출력 단가 비율 가정)
CLS_CLASSES = ["기능 오류", "성능 저하", "UI/표시", "기타", "빈값"]
os.makedirs(CM_DIR, exist_ok=True)


def _clean(v):
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        return round(v, 4)
    return v


def _cost(rows):
    i = statistics.mean(r["in_tok"] for r in rows)
    o = statistics.mean(r["out_tok"] for r in rows)
    return {"in_tok": i, "out_tok": o, "cost_idx": i + COST_RATIO * o,
            "latency": statistics.mean(r["latency"] for r in rows)}


def _macro_f1(pairs, classes):
    f1s = []
    for c in classes:
        tp = sum(1 for p, g in pairs if p == c and g == c)
        fp = sum(1 for p, g in pairs if p == c and g != c)
        fn = sum(1 for p, g in pairs if p != c and g == c)
        p_ = tp / (tp + fp) if tp + fp else 0.0
        r_ = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * p_ * r_ / (p_ + r_) if p_ + r_ else 0.0)
    return sum(f1s) / len(f1s)


def _qwk(gold, pred, k=3):
    O = [[0] * k for _ in range(k)]
    for g, p in zip(gold, pred):
        O[g][p] += 1
    n = len(gold)
    if n == 0:
        return float("nan")
    row = [sum(O[i]) for i in range(k)]
    col = [sum(O[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = (i - j) ** 2 / (k - 1) ** 2
            num += w * O[i][j]
            den += w * row[i] * col[j] / n
    return 1 - num / den if den else 0.0


# ------------------------------------------------------------ 과제별 채점

def metrics_cls(rows):
    gold = [g for _, g in HARD_CLS]
    pairs = [(r["pred"], gold[r["idx"]]) for r in rows]
    ne = [(p, g) for p, g in pairs if g != ""]
    em = [(p, g) for p, g in pairs if g == ""]
    m = {
        "acc": sum(p == g for p, g in pairs) / len(pairs),
        "acc_nonempty": sum(p == g for p, g in ne) / len(ne),
        "empty_recall": sum(p == "" for p, _ in em) / len(em),
        "false_empty": sum(p == "" for p, _ in ne) / len(ne),
        "macro_f1": _macro_f1(pairs, CLS_CLASSES),
        "parse_fail": sum(p in ("?", "ERR") for p, _ in pairs),
    }
    m.update(_cost(rows))
    return m


def metrics_scoring(rows):
    gold = {i: S.to_score(sum(c == "1" for c in b)) for i, (_, b) in enumerate(HARD_SCORE)}
    gold_bits = {i: b for i, (_, b) in enumerate(HARD_SCORE)}
    valid = [r for r in rows if r["pred"] in (0, 1, 2)]
    m = {
        "exact": sum(r["pred"] == gold[r["idx"]] for r in rows) / len(rows),
        "mae": statistics.mean(abs(r["pred"] - gold[r["idx"]]) for r in valid) if valid else float("nan"),
        "qwk": _qwk([gold[r["idx"]] for r in valid], [r["pred"] for r in valid]),
        "parse_fail": sum(r["pred"] not in (0, 1, 2) for r in rows),
    }
    hits = total = 0
    for r in rows:
        if r.get("met") is None:
            continue
        for k_i, key in enumerate(S.KEYS):
            total += 1
            hits += int(r["met"][key]) == int(gold_bits[r["idx"]][k_i])
    m["item_acc"] = hits / total if total else float("nan")
    m.update(_cost(rows))
    return m


def metrics_extract(rows):
    gold = HARD_EXTRACT
    fields = ["asset_id", "os", "symptom"]

    def hit(r, key):
        return isinstance(r["pred"], dict) and r["pred"].get(key) == gold[r["idx"]][1 + fields.index(key)]

    def f1_for(key, classes):
        gi = 1 + fields.index(key)
        pairs = [((r["pred"].get(key) if isinstance(r["pred"], dict) else None), gold[r["idx"]][gi]) for r in rows]
        return _macro_f1(pairs, classes)

    m = {
        "acc_asset": sum(hit(r, "asset_id") for r in rows) / len(rows),
        "acc_os": sum(hit(r, "os") for r in rows) / len(rows),
        "acc_symptom": sum(hit(r, "symptom") for r in rows) / len(rows),
        "acc_all": sum(all(hit(r, k) for k in fields) for r in rows) / len(rows),
        "macro_f1_os": f1_for("os", EL.OS_ENUM),
        "macro_f1_symptom": f1_for("symptom", EL.SYMPTOM_ENUM),
        "parse_fail": sum(not isinstance(r["pred"], dict) for r in rows),
    }
    m.update(_cost(rows))
    return m


METRICS = {"cls": metrics_cls, "scoring": metrics_scoring, "extract": metrics_extract}
PRIMARY = {"cls": "acc", "scoring": "exact", "extract": "acc_all"}


# ------------------------------------------------------------ 내보내기

def load(task):
    out = {}
    for path in sorted(glob.glob(os.path.join(ROOT, task, "*.json"))):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        out[data["config_id"]] = data
    return out


def _gold_of(task, idx):
    if task == "cls":
        return HARD_CLS[idx][1]
    if task == "scoring":
        return S.to_score(sum(c == "1" for c in HARD_SCORE[idx][1]))
    return None


def export_confusion(task, cid, rows, writer):
    """행=정답, 열=예측. 정의되지 않은 예측은 '실패' 열에 센다."""
    cm_dir = os.path.join(CM_DIR, task)
    os.makedirs(cm_dir, exist_ok=True)

    if task == "cls":
        specs = {"label": (CLS_CLASSES,
                           lambda x: "빈값" if x == "" else (x if x in CLS_CLASSES else "실패"),
                           lambda i: "빈값" if HARD_CLS[i][1] == "" else HARD_CLS[i][1])}
    elif task == "scoring":
        specs = {"score": (["0", "1", "2"],
                           lambda x: str(x) if x in (0, 1, 2) else "실패",
                           lambda i: str(_gold_of("scoring", i)))}
    else:
        specs = {
            "os": (EL.OS_ENUM, lambda x: x if x in EL.OS_ENUM else "실패", lambda i: HARD_EXTRACT[i][2]),
            "symptom": (EL.SYMPTOM_ENUM, lambda x: x if x in EL.SYMPTOM_ENUM else "실패",
                        lambda i: HARD_EXTRACT[i][3]),
        }

    for name, (labels, norm_pred, norm_gold) in specs.items():
        def pred_of(r, name=name):
            if task == "extract":
                return r["pred"].get(name) if isinstance(r["pred"], dict) else None
            return r["pred"]
        cols = list(labels) + ["실패"]
        counts = {}
        for r in rows:
            p = pred_of(r)
            p_key = norm_pred(p) if p is not None else "실패"
            g_key = norm_gold(r["idx"])
            counts[(g_key, p_key)] = counts.get((g_key, p_key), 0) + 1
        path = os.path.join(cm_dir, f"{cid}_{name}.csv")
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["정답\예측"] + cols)
            for g in labels:
                w.writerow([g] + [counts.get((str(g), c), 0) for c in cols])
        for g in labels:
            for c in cols:
                writer.writerow([task, cid, name, g, c, counts.get((str(g), c), 0)])


def export_task(task):
    data = load(task)
    if not data:
        print(f"[{task}] 결과 없음")
        return
    os.makedirs(OUT, exist_ok=True)
    metrics_fn = METRICS[task]
    primary = PRIMARY[task]

    summaries = []
    with open(os.path.join(OUT, f"{task}_rows.csv"), "w", newline="", encoding="utf-8-sig") as f_rows, \
            open(os.path.join(OUT, f"{task}_confusion_long.csv"), "w", newline="", encoding="utf-8-sig") as f_cm:
        rw = csv.writer(f_rows)
        cw = csv.writer(f_cm)
        rw.writerow(["task", "config_id", "run", "idx", "inquiry", "pred", "correct", "in_tok", "out_tok",
                     "latency_s", "met", "raw"])
        cw.writerow(["task", "config_id", "field", "gold", "pred", "count"])
        for cid, d in data.items():
            rows = d["rows"]
            for r in rows:
                if task == "extract":
                    correct = int(all(r["pred"].get(k) == HARD_EXTRACT[r["idx"]][j]
                                      for k, j in (("asset_id", 1), ("os", 2), ("symptom", 3))))                         if isinstance(r["pred"], dict) else 0
                else:
                    gold_val = _gold_of(task, r["idx"])
                    pred_val = r["pred"]
                    if task == "cls":
                        gold_val = "빈값" if gold_val == "" else gold_val
                        pred_val = "빈값" if pred_val == "" else pred_val
                    correct = int(pred_val == gold_val)
                rw.writerow([task, cid, r["run"], r["idx"], r["inquiry"],
                             json.dumps(r["pred"], ensure_ascii=False) if isinstance(r["pred"], dict) else r["pred"],
                             correct, r["in_tok"], r["out_tok"], round(r["latency"], 3),
                             json.dumps(r["met"], ensure_ascii=False) if r.get("met") else "",
                             r.get("raw", "")])
            export_confusion(task, cid, rows, cw)
            m = metrics_fn(rows)
            summaries.append({"config_id": cid, **d["factors"], **m})

    # 요약
    keys = list(summaries[0].keys())
    factor_keys = list(data[summaries[0]["config_id"]]["factors"].keys())
    metric_keys = [k for k in keys if k not in ["config_id"] + factor_keys]
    with open(os.path.join(OUT, f"{task}_summary.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(keys)
        for s in summaries:
            w.writerow([_clean(s[k]) for k in keys])

    # 요인 주효과 (이진 요인: 1 - 0, 다중 수준: 수준별 평균)
    with open(os.path.join(OUT, f"{task}_factor_effects.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["factor", "level", "n_configs", f"mean_{primary}", "mean_cost_idx", "delta_vs_base_" + primary])
        for fk in factor_keys:
            levels = sorted({s[fk] for s in summaries}, key=lambda v: str(v))
            base_mean = None
            for lv in levels:
                sub = [s for s in summaries if s[fk] == lv]
                mp = statistics.mean(s[primary] for s in sub)
                mc = statistics.mean(s["cost_idx"] for s in sub)
                if base_mean is None:
                    base_mean = mp
                w.writerow([fk, lv, len(sub), _clean(mp), _clean(mc), _clean(mp - base_mean)])

    # 파레토: 품질(높을수록) vs 비용(낮을수록)
    pareto = []
    for s in summaries:
        dominated = any(
            (o[primary] >= s[primary] and o["cost_idx"] <= s["cost_idx"]) and
            (o[primary] > s[primary] or o["cost_idx"] < s["cost_idx"])
            for o in summaries if o is not s
        )
        pareto.append((s["config_id"], not dominated))
    frontier = {cid for cid, ok in pareto if ok}
    with open(os.path.join(OUT, f"{task}_pareto.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["config_id", primary, "cost_idx", "pareto_optimal"])
        for s in sorted(summaries, key=lambda s: (-s[primary], s["cost_idx"])):
            w.writerow([s["config_id"], _clean(s[primary]), _clean(s["cost_idx"]),
                        int(s["config_id"] in frontier)])

    print(f"\n[{task}] 조합 {len(summaries)}개 저장 완료")
    print(f"  summary: {os.path.join(OUT, task + '_summary.csv')}")
    print(f"  pareto:  {os.path.join(OUT, task + '_pareto.csv')} (파레토 최적 {len(frontier)}개)")
    print(f"  effects: {os.path.join(OUT, task + '_factor_effects.csv')}")
    print(f"  rows:    {os.path.join(OUT, task + '_rows.csv')}")
    print(f"  confusion: {CM_DIR}{os.sep}{task}{os.sep}<config>_<field>.csv")


if __name__ == "__main__":
    tasks = sys.argv[1:] or ["cls", "scoring", "extract"]
    for t in tasks:
        export_task(t)
