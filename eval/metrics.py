"""평가 지표. 과제별 주 지표(PRIMARY)로 조합을 비교하고, 비용 지수(cost_idx)와 함께 파레토를 본다.

분류: 정확도, 라벨별 F1과 macro-F1, 기권(빈값) 비율, 파싱 실패. 정답은 라벨 하나다.
점수: 완전일치, MAE, QWK(순서 반영 일치도), 항목 정확도(D=1일 때만), 정답 점수는 직접 라벨링한 bits(앞 5자리)의 충족 개수로 계산.
추출: os 정확도, symptom 정확도, 둘 다 맞는 비율, symptom macro-F1.
"""
import statistics

from eval.data import LABELS
from service.tasks import to_score

PRIMARY = {"classify": "acc", "score": "qwk", "extract": "acc_os_and_symptom"}
ITEMS = ["env", "steps", "expected", "timing", "error"]
SYMPTOMS = ["크래시", "응답없음", "화면오류", "연결문제", "기타", "없음"]


def _f1(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return 2 * p * r / (p + r) if p + r else 0.0


def gold_score(meta) -> int:
    return to_score(sum(c == "1" for c in meta["bits"][:5]))


def item_correct(task, row, meta) -> float:
    """항목 하나가 맞았는가(0/1). 신뢰구간과 짝지은 비교에 쓴다."""
    p = row["pred"]
    if task == "classify":
        return float(p == meta["cls"])
    if task == "score":
        return float(p == gold_score(meta))
    return float(isinstance(p, dict) and p.get("os") == meta["os"] and p.get("symptom") == meta["symptom"])


def metrics_classify(rows, metas):
    pairs = [(m["cls"], r["pred"]) for r, m in zip(rows, metas)]
    f1s = {}
    for lab in LABELS:
        tp = sum(g == lab and p == lab for g, p in pairs)
        fp = sum(g != lab and p == lab for g, p in pairs)
        fn = sum(g == lab and p != lab for g, p in pairs)
        f1s[f"f1[{lab}]"] = _f1(tp, fp, fn)
    return {"acc": sum(g == p for g, p in pairs) / len(pairs), "macro_f1": statistics.mean(f1s.values()),
            "abstain_rate": sum(p == "" for _, p in pairs) / len(pairs),
            "parse_fail": sum(p not in LABELS and p != "" for _, p in pairs), **f1s}


def _qwk(gold, pred, k=3):
    o = [[0] * k for _ in range(k)]
    for g, p in zip(gold, pred):
        o[g][p] += 1
    n = len(gold)
    row = [sum(o[i]) for i in range(k)]
    col = [sum(o[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = (i - j) ** 2 / (k - 1) ** 2
            num += w * o[i][j]
            den += w * row[i] * col[j] / n
    return 1 - num / den if den else 0.0


def metrics_score(rows, metas):
    pairs = [(gold_score(m), r["pred"]) for r, m in zip(rows, metas)]
    valid = [(g, p) for g, p in pairs if p in (0, 1, 2)]
    hits = total = 0
    for r, m in zip(rows, metas):
        if r.get("met"):
            for i, k in enumerate(ITEMS):
                total += 1
                hits += int(bool(r["met"].get(k))) == int(m["bits"][i])
    return {"exact": sum(g == p for g, p in pairs) / len(pairs),
            "mae": statistics.mean(abs(g - p) for g, p in valid) if valid else float("nan"),
            "qwk": _qwk([g for g, _ in valid], [p for _, p in valid]) if valid else float("nan"),
            "item_acc": hits / total if total else float("nan"),
            "parse_fail": sum(p not in (0, 1, 2) for _, p in pairs)}


def metrics_extract(rows, metas):
    n, os_hit, sym_hit, both, fail = len(rows), 0, 0, 0, 0
    sym_pairs = []
    for r, m in zip(rows, metas):
        p = r["pred"] if isinstance(r["pred"], dict) else {}
        fail += not p
        a, b = p.get("os") == m["os"], p.get("symptom") == m["symptom"]
        os_hit, sym_hit, both = os_hit + a, sym_hit + b, both + (a and b)
        sym_pairs.append((p.get("symptom"), m["symptom"]))
    f1s = []
    for lab in SYMPTOMS:
        tp = sum(p == lab and g == lab for p, g in sym_pairs)
        fp = sum(p == lab and g != lab for p, g in sym_pairs)
        fn = sum(p != lab and g == lab for p, g in sym_pairs)
        f1s.append(_f1(tp, fp, fn))
    return {"acc_os": os_hit / n, "acc_symptom": sym_hit / n, "acc_os_and_symptom": both / n,
            "macro_f1_symptom": statistics.mean(f1s), "parse_fail": fail}


METRICS = {"classify": metrics_classify, "score": metrics_score, "extract": metrics_extract}


def cost_of(rows):
    i = statistics.mean(r["in_tok"] for r in rows)
    o = statistics.mean(r["out_tok"] for r in rows)
    return {"in_tok": i, "out_tok": o, "cache_read_tok": statistics.mean(r.get("cache_read_tok", 0) for r in rows),
            "cost_idx": i + 5 * o, "calls": statistics.mean(r.get("calls", 1) for r in rows),
            "latency": statistics.mean(r["latency"] for r in rows)}


def confusion(task, rows, metas):
    """혼동 행렬용 (정답, 예측) 쌍 목록."""
    if task == "classify":
        return [(m["cls"], r["pred"] or "빈값") for r, m in zip(rows, metas)]
    if task == "score":
        return [(str(gold_score(m)), str(r["pred"])) for r, m in zip(rows, metas)]
    return [(m["symptom"], (r["pred"] or {}).get("symptom", "?") if isinstance(r["pred"], dict) else "?") for r, m in zip(rows, metas)]
