"""저장된 평가 응답에서 혼동 행렬과 오답 사례를 계산한다 (API 호출 없음).

- 응답: ablation/results/real_full/{task}_{cid}.json (없으면 results/real/ 의 250건 결과)
- 정답: ablation/data_raw/labels_250_multi.jsonl
- 부분집합: screen(스크리닝 60건) | holdout(홀드아웃 190건) | all(응답이 있는 전체)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, "data_raw")
FULL = os.path.join(HERE, "results", "real_full")
OLD = os.path.join(HERE, "results", "real")
sys.path.insert(0, ROOT)

CLS_LABELS = ["결함", "개선 요청", "작업", "빈값"]
SYMPTOM_LABELS = ["크래시", "응답없음", "화면오류", "연결문제", "기타", "없음"]
OS_LABELS = ["Windows", "macOS", "Linux", "Android", "iOS", "기타", "없음"]
FAIL = "실패"

_cache = {}


def _labels(task=None):
    use_intent = task == "cls" and os.path.exists(os.path.join(DATA, "labels_intent.jsonl"))
    key = "cls" if task == "cls" and (use_intent or os.path.exists(os.path.join(DATA, "labels_cls_v2.jsonl"))) else "base"
    if key not in _cache:
        if key == "cls":
            lf, bf = ("labels_intent.jsonl", "bugzilla_intent.jsonl") if use_intent else ("labels_cls_v2.jsonl", "bugzilla_cls_v2.jsonl")
            labels = [json.loads(l) for l in open(os.path.join(DATA, lf), encoding="utf-8")]
            en = {r["id"]: r["summary"] for r in (json.loads(l) for l in open(os.path.join(DATA, bf), encoding="utf-8"))}
        else:
            lab = "labels_all_multi.jsonl" if os.path.exists(os.path.join(DATA, "labels_all_multi.jsonl")) else "labels_250_multi.jsonl"
            labels = [json.loads(l) for l in open(os.path.join(DATA, lab), encoding="utf-8")]
            en = {}
        ko = {}
        for name in ("bugzilla_eval_250_ko.jsonl", "bugzilla_eval_all_ko.jsonl"):  # 뒤의 파일이 우선
            p = os.path.join(DATA, name)
            if os.path.exists(p):
                ko.update({json.loads(l)["id"]: json.loads(l) for l in open(p, encoding="utf-8")})
        # 번역이 없는 새 수집 건은 영문 제목을 쓴다.
        titles = {m["id"]: ko.get(m["id"], {}).get("summary_ko", "") or en.get(m["id"], "") for m in labels}
        _cache[key] = (labels, titles)
    return _cache[key]


def _to_score():
    from llm_scoring_v2 import to_score  # 실서비스 판정 함수
    return to_score


def load_rows(task, cid):
    for base in (FULL,):
        p = os.path.join(base, f"{task}_{cid}.json")
        if os.path.exists(p):
            return {r["idx"]: r for r in json.load(open(p, encoding="utf-8"))["rows"]}
    return {}


def subset_idx(name, n=None, task=None):
    n = n or len(_labels(task)[0])
    sfile = f"screen_idx_{task}.json" if os.path.exists(os.path.join(FULL, f"screen_idx_{task}.json")) else "screen_idx.json"
    screen = json.load(open(os.path.join(FULL, sfile), encoding="utf-8"))
    if name == "screen":
        return screen
    if name == "holdout":
        s = set(screen)
        return [i for i in range(n) if i not in s]
    return list(range(n))


def _cls_pair(r, m):
    g = "빈값" if m["unresolved"] or not m["cls_labels"] else m["cls_labels"][0]
    p = r["pred"]
    if p in ("?", "ERR"):
        return g, FAIL
    if isinstance(p, list):
        return g, (p[0] if p else "빈값")
    return g, ("빈값" if p == "" else p)


def _score_pair(r, m):
    ts = _to_score()
    g = ts(m["met"])
    met = r.get("met")
    if met is None:
        p = r["pred"]
        return str(g), (str(p) if p in (0, 1, 2) else FAIL)
    return str(g), str(ts(sum(bool(met.get(k)) for k in ["env", "steps", "expected", "timing", "error"])))


def _fields(task, r, m):
    """(이름, 라벨목록, 정답, 예측) 목록."""
    if task == "cls":
        g, p = _cls_pair(r, m)
        return [("분류 라벨(주 라벨)", CLS_LABELS, g, p)]
    if task == "scoring":
        g, p = _score_pair(r, m)
        return [("점수", ["0", "1", "2"], g, p)]
    pred = r["pred"] if isinstance(r["pred"], dict) else {}
    g_sym = m["symptom_labels"][0] if m["symptom_labels"] else "없음"
    return [("OS", OS_LABELS, m["os"], pred.get("os") or FAIL),
            ("증상", SYMPTOM_LABELS, g_sym, pred.get("symptom") or FAIL)]


def build(task, cid, subset="holdout", max_errors=60):
    labels, titles = _labels(task)
    rows = load_rows(task, cid)
    idxs = [i for i in subset_idx(subset, task=task) if i in rows]
    fields = {}
    errors = []
    for i in idxs:
        r, m = rows[i], labels[i]
        for name, labs, g, p in _fields(task, r, m):
            f = fields.setdefault(name, {"labels": labs, "counts": {}})
            p_key = p if p in labs else FAIL
            f["counts"][(g, p_key)] = f["counts"].get((g, p_key), 0) + 1
            if g != p_key:
                errors.append({"n": i, "id": m["id"], "title": titles.get(m["id"], ""), "field": name,
                               "gold": g, "pred": p})
    out = []
    for name, f in fields.items():
        labs = f["labels"]
        cols = labs + [FAIL]
        matrix = [[f["counts"].get((g, c), 0) for c in cols] for g in labs]
        per = []
        for k, lab in enumerate(labs):
            tp = matrix[k][k]
            support = sum(matrix[k])
            pred_total = sum(matrix[j][k] for j in range(len(labs)))
            prec = tp / pred_total if pred_total else None
            rec = tp / support if support else None
            f1 = (2 * prec * rec / (prec + rec)) if prec and rec else (0.0 if support and pred_total else None)
            per.append({"label": lab, "support": support, "precision": prec, "recall": rec, "f1": f1})
        out.append({"name": name, "labels": labs, "columns": cols, "matrix": matrix, "per_label": per})
    return {"task": task, "config_id": cid, "subset": subset, "n": len(idxs),
            "fields": out, "errors": errors[:max_errors], "n_errors": len(errors),
            "metrics": _overall_metrics(task, [rows[i] for i in idxs])}


def _overall_metrics(task, sub_rows):
    """선택한 평가 데이터에서의 과제별 종합 지표(정확도, F1, QWK 등)와 비용. NaN은 None으로 바꾼다."""
    if not sub_rows:
        return {}
    import real_eval as R  # 평가 스크립트와 같은 계산식을 쓴다
    items = R.load_items(task)
    m = R.METRICS[task](sub_rows, items)
    m.update(R.cost_of(sub_rows))
    return {k: (None if isinstance(v, float) and v != v else v) for k, v in m.items()}
