"""실데이터(Bugzilla 250건, 멀티라벨) 조합 평가.

- 분류: 집합 기준 정확도, 라벨별 F1, micro/macro-F1, 판정 불가 재현율(빈값), 과잉 기권률
- 점수: 새 임계값(llm_scoring_v2.to_score) 기준 완전일치·MAE·QWK, 항목 정확도(asset 제외 5개)
- 추출: os, symptom 정확도 및 symptom macro-F1 (asset은 실데이터에 없으므로 평가하지 않음)

조합: 분류 8(루브릭·빈값·Few-shot), 점수 8(인젝션 방어·Few-shot·근거 인용), 추출 16(루브릭·없음 규칙·Few-shot·근거 인용).

실행: python ablation/real_eval.py [조합ID ...]   (생략 시 위 32개 조합 전부)
결과: ablation/results/real/{task}_{cid}.json 과 ablation/results/real/csv/*.csv
"""
import csv
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from common import parallel, text_call  # noqa: E402
import grid  # noqa: E402
from llm_scoring_v2 import to_score as to_score_real  # noqa: E402  (실서비스 판정 함수)

DATA_DIR = os.path.join(HERE, "data_raw")
OUT = os.path.join(HERE, "results", "real")
CSV_DIR = os.path.join(OUT, "csv")
CM_DIR = os.path.join(CSV_DIR, "confusion")
os.makedirs(CM_DIR, exist_ok=True)

CLS_LABELS = ["결함", "개선 요청", "작업"]
SYMPTOM_LABELS = ["크래시", "응답없음", "화면오류", "연결문제", "기타"]
OS_LABELS = ["Windows", "macOS", "Linux", "Android", "iOS", "기타", "없음"]
PRIMARY = {"cls": "exact_set_acc", "scoring": "qwk", "extract": "acc_os_and_symptom"}


def real_grid_cids():
    cls = [f"R{R}E{E}F{F}M0Cnone" for R in (0, 1) for E in (0, 1) for F in (0, 1)]
    scoring = [f"CL1SEC{S}FEW{F}EVID{V}M0" for S in (0, 1) for F in (0, 1) for V in (0, 1)]
    extract = [f"R{R}A{A}F{F}EV{V}C0M0" for R in (0, 1) for A in (0, 1) for F in (0, 1) for V in (0, 1)]
    return {"cls": cls, "scoring": scoring, "extract": extract}


DEFAULT_CIDS = real_grid_cids()


def load_items(task=None):
    # 분류는 클래스 확장 평가셋(6개 라벨 + 빈값, 353건)을 쓴다. 앞 290건의 번호는 다른 과제의 평가셋과 같다.
    if task == "cls" and os.path.exists(os.path.join(DATA_DIR, "labels_intent.jsonl")):  # 문의 의도(결함/개선 요청/작업) 평가셋
        rows = [json.loads(l) for l in open(os.path.join(DATA_DIR, "bugzilla_intent.jsonl"), encoding="utf-8")]
        multi = [json.loads(l) for l in open(os.path.join(DATA_DIR, "labels_intent.jsonl"), encoding="utf-8")]
        return [(f"{r['summary']}\n{r['body']}", m) for r, m in zip(rows, multi)]
    if task == "cls" and os.path.exists(os.path.join(DATA_DIR, "labels_cls_v2.jsonl")):
        rows = [json.loads(l) for l in open(os.path.join(DATA_DIR, "bugzilla_cls_v2.jsonl"), encoding="utf-8")]
        multi = [json.loads(l) for l in open(os.path.join(DATA_DIR, "labels_cls_v2.jsonl"), encoding="utf-8")]
        return [(f"{r['summary']}\n{r['body']}", m) for r, m in zip(rows, multi)]
    # 확장 평가셋(250 + 보강 40)이 있으면 그것을 쓴다. 앞 250건의 번호는 같다.
    suffix = "all" if os.path.exists(os.path.join(DATA_DIR, "labels_all_multi.jsonl")) else "250"
    rows = [json.loads(l) for l in open(os.path.join(DATA_DIR, f"bugzilla_eval_{suffix}.jsonl"), encoding="utf-8")]
    multi = [json.loads(l) for l in open(os.path.join(DATA_DIR, f"labels_{suffix}_multi.jsonl"), encoding="utf-8")]
    return [(f"{r['summary']}\n{r['body']}", m) for r, m in zip(rows, multi)]


# ------------------------------------------------------------ 예측

BOLD = re.compile(r"\*\*(결함|개선 요청|작업|빈값)\*\*")


def predict_cls_multi(cfg, inquiry):
    """분류: 굵게 표시된 라벨을 모두 읽는다. **빈값**이면 기권(빈 집합). CoT 조합은 '최종 라벨:' 줄을 읽는다."""
    if cfg.factors["C"] != "none":
        out = grid.predict(cfg, inquiry)  # parse_final: 라벨 / "" / "?"
        p = out["pred"]
        out["pred"] = "?" if p == "?" else ([] if p == "" else [p])
        return out
    text, in_tok, out_tok, latency = text_call(cfg.system, inquiry)
    found = []
    for m in BOLD.finditer(text):
        if m.group(1) not in found:
            found.append(m.group(1))
    if "빈값" in found:
        pred = []
    elif found:
        pred = found
    else:
        hits = sorted((text.find(l), l) for l in CLS_LABELS if l in text)
        pred = [hits[0][1]] if hits else "?"
    return {"pred": pred, "in_tok": in_tok, "out_tok": out_tok, "latency": latency, "raw": text}


def _safe(cfg, inquiry):
    try:
        if cfg.task == "cls":
            return predict_cls_multi(cfg, inquiry)
        return grid.predict(cfg, inquiry)
    except Exception as e:
        return {"pred": "ERR", "met": None, "in_tok": 0, "out_tok": 0, "latency": 0.0,
                "raw": "", "error": f"{type(e).__name__}: {e}"}


def run_config(cfg, items):
    outs = parallel(lambda i: _safe(cfg, items[i][0]), list(range(len(items))))
    return [{"idx": i, "id": items[i][1]["id"], **out} for i, out in enumerate(outs)]


# ------------------------------------------------------------ 지표

def _f1(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return (2 * p * r / (p + r) if p + r else 0.0), p, r


def cls_pred_set(p):
    if p in ("?", "ERR"):
        return set(), True
    if isinstance(p, list):
        return set(p), False
    return (set() if p == "" else {p}), False


def metrics_cls(rows, items):
    pred_sets, gold_sets, unresolved, parse_fail = [], [], [], 0
    for r in rows:
        m = items[r["idx"]][1]
        p_set, bad = cls_pred_set(r["pred"])
        parse_fail += bad
        pred_sets.append(p_set)
        gold_sets.append(set(m["cls_labels"]))
        unresolved.append(m["unresolved"])
    n = len(rows)
    exact = sum(p == g for p, g in zip(pred_sets, gold_sets)) / n
    tp_all = fp_all = fn_all = 0
    f1s = {}
    for lab in CLS_LABELS:
        tp = sum(lab in p and lab in g for p, g in zip(pred_sets, gold_sets))
        fp = sum(lab in p and lab not in g for p, g in zip(pred_sets, gold_sets))
        fn = sum(lab not in p and lab in g for p, g in zip(pred_sets, gold_sets))
        f1s[lab] = _f1(tp, fp, fn)[0]
        tp_all, fp_all, fn_all = tp_all + tp, fp_all + fp, fn_all + fn
    unres = [i for i, u in enumerate(unresolved) if u]
    lab_idx = [i for i, u in enumerate(unresolved) if not u]
    out = {
        "exact_set_acc": exact,
        "micro_f1": _f1(tp_all, fp_all, fn_all)[0],
        "macro_f1": statistics.mean(f1s.values()),
        "abstain_recall(빈값)": (sum(not pred_sets[i] for i in unres) / len(unres)) if unres else float("nan"),
        "false_abstain(과잉기권)": sum(not pred_sets[i] for i in lab_idx) / len(lab_idx),
        "parse_fail": parse_fail, "n_unresolved": len(unres),
    }
    for lab, v in f1s.items():
        out[f"f1[{lab}]"] = v
    return out


def _qwk(gold, pred, k=3):
    O = [[0] * k for _ in range(k)]
    for g, p in zip(gold, pred):
        O[g][p] += 1
    n = len(gold)
    row = [sum(O[i]) for i in range(k)]
    col = [sum(O[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = (i - j) ** 2 / (k - 1) ** 2
            num += w * O[i][j]
            den += w * row[i] * col[j] / n
    return 1 - num / den if den else 0.0


def score_pair(r, items):
    m = items[r["idx"]][1]
    g = to_score_real(sum(c == "1" for c in m["bits"]))
    met = r.get("met")
    if met is None:  # 기준선: 모델이 직접 낸 점수
        return g, (r["pred"] if r["pred"] in (0, 1, 2) else -1)
    p = to_score_real(sum(bool(met.get(k)) for k in ["env", "steps", "expected", "timing", "error"]))
    return g, p


def metrics_scoring(rows, items):
    pairs = [score_pair(r, items) for r in rows]
    valid = [(g, p) for g, p in pairs if p in (0, 1, 2)]
    hits = total = 0
    for r in rows:
        met = r.get("met")
        if met is None:
            continue
        bits = items[r["idx"]][1]["bits"]
        for k_i, key in enumerate(["env", "steps", "expected", "timing", "error"]):
            total += 1
            hits += int(bool(met.get(key))) == int(bits[k_i])
    return {
        "exact": sum(g == p for g, p in pairs) / len(pairs),
        "mae": statistics.mean(abs(g - p) for g, p in valid) if valid else float("nan"),
        "qwk": _qwk([g for g, _ in valid], [p for _, p in valid]) if valid else float("nan"),
        "item_acc(5항목)": hits / total if total else float("nan"),
        "parse_fail": sum(p not in (0, 1, 2) for _, p in pairs),
    }


def extract_gold(m):
    return m["os"], (m["symptom_labels"][0] if m["symptom_labels"] else "없음")


def metrics_extract(rows, items):
    n = len(rows)
    os_hit = sym_hit = both = parse_fail = 0
    sym_pairs = []
    for r in rows:
        g_os, g_sym = extract_gold(items[r["idx"]][1])
        p = r["pred"]
        if not isinstance(p, dict):
            parse_fail += 1
            p = {}
        ok_os, ok_sym = p.get("os") == g_os, p.get("symptom") == g_sym
        os_hit += ok_os
        sym_hit += ok_sym
        both += ok_os and ok_sym
        sym_pairs.append((p.get("symptom"), g_sym))
    f1s = []
    for lab in SYMPTOM_LABELS + ["없음"]:
        tp = sum(1 for pr, g in sym_pairs if pr == lab and g == lab)
        fp = sum(1 for pr, g in sym_pairs if pr == lab and g != lab)
        fn = sum(1 for pr, g in sym_pairs if pr != lab and g == lab)
        f1s.append(_f1(tp, fp, fn)[0])
    return {"acc_os": os_hit / n, "acc_symptom": sym_hit / n, "acc_os_and_symptom": both / n,
            "macro_f1_symptom": statistics.mean(f1s), "parse_fail": parse_fail}


METRICS = {"cls": metrics_cls, "scoring": metrics_scoring, "extract": metrics_extract}


def cost_of(rows):
    i = statistics.mean(r["in_tok"] for r in rows)
    o = statistics.mean(r["out_tok"] for r in rows)
    return {"in_tok": i, "out_tok": o, "cost_idx": i + 5 * o,
            "latency": statistics.mean(r["latency"] for r in rows)}


# ------------------------------------------------------------ 분석 출력

FACTOR_RX = {
    "cls": re.compile(r"R(\d)E(\d)F(\d)M0Cnone"),
    "scoring": re.compile(r"CL1SEC(\d)FEW(\d)EVID(\d)M0"),
    "extract": re.compile(r"R(\d)A(\d)F(\d)EV(\d)C0M0"),
}
FACTOR_NAMES = {"cls": ["루브릭R", "빈값E", "FewshotF"], "scoring": ["인젝션방어SEC", "FewshotFEW", "근거인용EVID"],
                "extract": ["루브릭R", "없음규칙A", "FewshotF", "근거인용EV"]}


def factors_of(task, cid):
    m = FACTOR_RX[task].fullmatch(cid)
    return dict(zip(FACTOR_NAMES[task], map(int, m.groups())))


def write_matrix(path, labels, counts):
    cols = list(labels) + ["빈값/기타값/실패"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["정답\\예측"] + cols)
        for g in labels:
            w.writerow([g] + [counts.get((g, c), 0) for c in cols])


def confusion_for(task, cid, rows, items, long_writer):
    def add(name, labels, pairs):
        counts = {}
        for g, p in pairs:
            p_key = p if p in labels else "빈값/기타값/실패"
            counts[(g, p_key)] = counts.get((g, p_key), 0) + 1
        write_matrix(os.path.join(CM_DIR, f"{task}_{cid}_{name}.csv"), labels, counts)
        for g in labels:
            for c in list(labels) + ["빈값/기타값/실패"]:
                long_writer.writerow([task, cid, name, g, c, counts.get((g, c), 0)])

    if task == "cls":
        pairs = []
        for r in rows:
            m = items[r["idx"]][1]
            g = m["cls_labels"][0] if m["cls_labels"] else "빈값"
            p_set, bad = cls_pred_set(r["pred"])
            p = next(iter(r["pred"])) if (isinstance(r["pred"], list) and r["pred"]) else ("빈값" if not bad else "실패")
            pairs.append((g, p))
        add("label", CLS_LABELS + ["빈값"], pairs)
    elif task == "scoring":
        pairs = [(str(g), str(p)) for g, p in (score_pair(r, items) for r in rows)]
        add("score", ["0", "1", "2"], pairs)
    else:
        os_pairs, sym_pairs = [], []
        for r in rows:
            g_os, g_sym = extract_gold(items[r["idx"]][1])
            p = r["pred"] if isinstance(r["pred"], dict) else {}
            os_pairs.append((g_os, p.get("os")))
            sym_pairs.append((g_sym, p.get("symptom")))
        add("os", OS_LABELS, os_pairs)
        add("symptom", SYMPTOM_LABELS + ["없음"], sym_pairs)


def _round(v):
    return round(v, 4) if isinstance(v, float) else v


def analyze(task, summaries, rows_by_cid, items):
    primary = PRIMARY[task]
    # 요약
    keys = []
    for s in summaries:
        for k in s:
            if k not in keys:
                keys.append(k)
    with open(os.path.join(CSV_DIR, f"{task}_summary.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for s in summaries:
            w.writerow({k: _round(v) for k, v in s.items()})
    # 요인 주효과
    with open(os.path.join(CSV_DIR, f"{task}_factor_effects.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["factor", "level", "n_configs", f"mean_{primary}", "mean_cost_idx"])
        for name in FACTOR_NAMES[task]:
            for lv in (0, 1):
                sub = [s for s in summaries if s[name] == lv]
                if not sub:
                    continue
                w.writerow([name, lv, len(sub), _round(statistics.mean(s[primary] for s in sub)),
                            _round(statistics.mean(s["cost_idx"] for s in sub))])
    # 파레토
    frontier = set()
    for s in summaries:
        dominated = any((o[primary] >= s[primary] and o["cost_idx"] <= s["cost_idx"]) and
                        (o[primary] > s[primary] or o["cost_idx"] < s["cost_idx"])
                        for o in summaries if o is not s)
        if not dominated:
            frontier.add(s["config_id"])
    with open(os.path.join(CSV_DIR, f"{task}_pareto.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["config_id", primary, "cost_idx", "pareto_optimal"])
        for s in sorted(summaries, key=lambda s: (-s[primary], s["cost_idx"])):
            w.writerow([s["config_id"], _round(s[primary]), _round(s["cost_idx"]), int(s["config_id"] in frontier)])
    # 혼동 행렬
    with open(os.path.join(CSV_DIR, f"{task}_confusion_long.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["task", "config_id", "field", "gold", "pred", "count"])
        for cid, rows in rows_by_cid.items():
            confusion_for(task, cid, rows, items, w)
    # 응답 행
    with open(os.path.join(CSV_DIR, f"{task}_rows.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["task", "config_id", "idx", "id", "pred", "in_tok", "out_tok", "latency_s", "raw"])
        for cid, rows in rows_by_cid.items():
            for r in rows:
                pred = json.dumps(r["pred"], ensure_ascii=False) if not isinstance(r["pred"], str) else r["pred"]
                w.writerow([task, cid, r["idx"], r["id"], pred, r["in_tok"], r["out_tok"],
                            round(r["latency"], 3), r.get("raw", "")])
    return frontier


def main(cids_arg):
    items = load_items()
    for task in ["cls", "scoring", "extract"]:
        cfgs = {c.cid: c for c in grid.configs(task)}
        wanted = [c for c in (cids_arg or DEFAULT_CIDS[task]) if c in cfgs]
        if not wanted:
            continue
        summaries, rows_by_cid = [], {}
        for cid in wanted:
            path = os.path.join(OUT, f"{task}_{cid}.json")
            if os.path.exists(path):
                rows = json.load(open(path, encoding="utf-8"))["rows"]
            else:
                rows = run_config(cfgs[cid], items)
                json.dump({"task": task, "config_id": cid, "rows": rows},
                          open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            m = METRICS[task](rows, items)
            m.update(cost_of(rows))
            summaries.append({"task": task, "config_id": cid, **factors_of(task, cid), **m})
            rows_by_cid[cid] = rows
            print(f"[{task}] {cid} 완료", flush=True)
        frontier = analyze(task, summaries, rows_by_cid, items)
        print(f"[{task}] 파레토 최적: {sorted(frontier)}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
