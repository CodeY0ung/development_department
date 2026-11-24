"""ablation 결과 JSON을 CSV로 내보내고 confusion matrix를 만든다. API는 호출하지 않는다.

실행:
  python ablation/export_csv.py          # cls, scoring 모두
  python ablation/export_csv.py cls      # 분류만

출력 (ablation/results/csv/):
  {task}_rows.csv             모든 버전의 개별 응답 (버전, 회차, 문의, 정답, 예측, 정오, 토큰, 지연, 원문)
  {task}_summary.csv          버전별 지표 요약
  {task}_confusion_long.csv   버전·정답·예측별 건수 (피벗용 긴 형식)
  confusion/{task}_{version}.csv   버전별 confusion matrix (행=정답, 열=예측)
"""
import csv
import glob
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import run_eval as R  # noqa: E402
import scoring_versions as S  # noqa: E402
from data import GOLD_CLS, GOLD_SCORE  # noqa: E402

RES = os.path.join(HERE, "results")
OUT = os.path.join(RES, "csv")
CM_DIR = os.path.join(OUT, "confusion")
os.makedirs(CM_DIR, exist_ok=True)

CLS_CLASSES = ["기능 오류", "성능 저하", "UI/표시", "기타", "빈값"]
CLS_COLS = CLS_CLASSES + ["파싱실패"]
SCORE_CLASSES = ["0", "1", "2"]
SCORE_COLS = SCORE_CLASSES + ["실패"]


def version_key(v: str) -> int:
    m = re.search(r"(\d+)$", v)
    return int(m.group(1)) if m else 0


def load(task: str) -> dict:
    data = {}
    for path in glob.glob(os.path.join(RES, f"{task}_*.json")):
        version = os.path.basename(path)[len(task) + 1:-len(".json")]
        with open(path, encoding="utf-8") as f:
            data[version] = json.load(f)
    return dict(sorted(data.items(), key=lambda kv: version_key(kv[0])))


def gold_of(task: str, idx: int):
    if task == "cls":
        return GOLD_CLS[idx][1]  # '' = 빈값
    bits = GOLD_SCORE[idx][1]
    return S.to_score(sum(c == "1" for c in bits))


def cls_label(x) -> str:
    if x == "":
        return "빈값"
    if x in ("?", "ERR"):
        return "파싱실패"
    return x


def score_label(x) -> str:
    return str(x) if x in (0, 1, 2) else "실패"


def is_correct(task: str, pred, gold) -> bool:
    return pred == gold


def confusion(task: str, rows: list) -> tuple:
    """(행 라벨, 열 라벨, {(정답, 예측): 건수}) 반환."""
    if task == "cls":
        row_labels, col_labels, to_label = CLS_CLASSES, CLS_COLS, cls_label
        gold_label = lambda g: "빈값" if g == "" else g  # noqa: E731
    else:
        row_labels, col_labels, to_label = SCORE_CLASSES, SCORE_COLS, score_label
        gold_label = str  # noqa: E731
    counts = {}
    for r in rows:
        key = (gold_label(gold_of(task, r["idx"])), to_label(r["pred"]))
        counts[key] = counts.get(key, 0) + 1
    return row_labels, col_labels, counts


def write_matrix(path: str, row_labels, col_labels, counts: dict) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["정답\\예측"] + col_labels)
        for g in row_labels:
            w.writerow([g] + [counts.get((g, p), 0) for p in col_labels])


def print_matrix(title: str, row_labels, col_labels, counts: dict) -> None:
    print(f"\n[{title}] 행=정답, 열=예측")
    head = "정답\\예측".ljust(8) + "".join(c.rjust(9) for c in col_labels)
    print(head)
    for g in row_labels:
        line = g.ljust(8) + "".join(str(counts.get((g, p), 0)).rjust(9) for p in col_labels)
        print(line)


def clean(v):
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        return round(v, 4)
    return v


def export_extract(show: bool = True) -> None:
    """추출: 필드별 정답/예측 컬럼, 필드별 confusion matrix(os, symptom)."""
    import extract_ladder as EL
    from data_extract import GOLD_EXTRACT

    data = load("extract")
    if not data:
        print("[extract] 결과 JSON이 없습니다.")
        return
    fields = ["asset_id", "os", "symptom"]

    rows_path = os.path.join(OUT, "extract_rows.csv")
    with open(rows_path, "w", newline="", encoding="utf-8-sig") as f:
        cols = ["version", "run", "idx", "inquiry",
                "gold_asset_id", "gold_os", "gold_symptom",
                "pred_asset_id", "pred_os", "pred_symptom",
                "correct_all", "in_tok", "out_tok", "latency_s", "raw"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for version, rows in data.items():
            for r in rows:
                gold = GOLD_EXTRACT[r["idx"]]
                pred = r["pred"] if isinstance(r["pred"], dict) else {}
                w.writerow({
                    "version": version, "run": r["run"], "idx": r["idx"], "inquiry": r["inquiry"],
                    "gold_asset_id": gold[1], "gold_os": gold[2], "gold_symptom": gold[3],
                    "pred_asset_id": pred.get("asset_id", "ERR"), "pred_os": pred.get("os", "ERR"),
                    "pred_symptom": pred.get("symptom", "ERR"),
                    "correct_all": int(pred.get("asset_id") == gold[1] and pred.get("os") == gold[2]
                                       and pred.get("symptom") == gold[3]),
                    "in_tok": r.get("in_tok", 0), "out_tok": r["out_tok"],
                    "latency_s": round(r["latency"], 3), "raw": r.get("raw", ""),
                })

    summary_path = os.path.join(OUT, "extract_summary.csv")
    summaries = {v: R.extract_metrics(rows) for v, rows in data.items()}
    keys = list(next(iter(summaries.values())).keys())
    with open(summary_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["version"] + keys)
        for v, m in summaries.items():
            w.writerow([v] + [clean(m[k]) for k in keys])

    long_path = os.path.join(OUT, "extract_confusion_long.csv")
    field_classes = {"os": EL.OS_ENUM, "symptom": EL.SYMPTOM_ENUM}
    gold_index = {"os": 2, "symptom": 3}
    with open(long_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["version", "field", "gold", "pred", "count"])
        for version, rows in data.items():
            for field, classes in field_classes.items():
                cols = classes + ["파싱실패"]
                counts = {}
                for r in rows:
                    gold = GOLD_EXTRACT[r["idx"]][gold_index[field]]
                    pred = r["pred"].get(field) if isinstance(r["pred"], dict) else None
                    pred_label = pred if pred in classes else "파싱실패"
                    counts[(gold, pred_label)] = counts.get((gold, pred_label), 0) + 1
                write_matrix(os.path.join(CM_DIR, f"extract_{field}_{version}.csv"), classes, cols, counts)
                for g in classes:
                    for p in cols:
                        w.writerow([version, field, g, p, counts.get((g, p), 0)])
                if show:
                    print_matrix(f"extract {field} {version}", classes, cols, counts)

    print(f"\n저장 완료 (task=extract)")
    print(f"  rows:      {rows_path}")
    print(f"  summary:   {summary_path}")
    print(f"  confusion: {long_path}")
    print(f"  matrices:  {CM_DIR}{os.sep}extract_<field>_<version>.csv")


def export(task: str, show: bool = True) -> None:
    if task == "extract":
        return export_extract(show)
    data = load(task)
    if not data:
        print(f"[{task}] 결과 JSON이 없습니다.")
        return

    # 1) 개별 응답 행
    rows_path = os.path.join(OUT, f"{task}_rows.csv")
    with open(rows_path, "w", newline="", encoding="utf-8-sig") as f:
        fields = ["version", "run", "idx", "inquiry", "gold", "pred", "correct",
                  "in_tok", "out_tok", "latency_s", "met", "raw"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for version, rows in data.items():
            for r in rows:
                gold = gold_of(task, r["idx"])
                if task == "cls":
                    gold_out = "빈값" if gold == "" else gold
                    pred_out = cls_label(r["pred"])
                else:
                    gold_out = gold
                    pred_out = score_label(r["pred"])
                met = json.dumps(r["met"], ensure_ascii=False) if r.get("met") else ""
                w.writerow({
                    "version": version, "run": r["run"], "idx": r["idx"],
                    "inquiry": r["inquiry"], "gold": gold_out, "pred": pred_out,
                    "correct": int(is_correct(task, r["pred"], gold)),
                    "in_tok": r.get("in_tok", 0), "out_tok": r["out_tok"],
                    "latency_s": round(r["latency"], 3),
                    "met": met, "raw": r.get("raw", ""),
                })

    # 2) 버전별 지표 요약
    summary_path = os.path.join(OUT, f"{task}_summary.csv")
    summaries = {}
    for version, rows in data.items():
        m = R.cls_metrics(rows) if task == "cls" else R.score_metrics(rows)
        summaries[version] = m
    keys = list(next(iter(summaries.values())).keys())
    with open(summary_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["version"] + keys)
        for version, m in summaries.items():
            w.writerow([version] + [clean(m[k]) for k in keys])

    # 3) confusion matrix: 버전별 파일 + 긴 형식 하나
    long_path = os.path.join(OUT, f"{task}_confusion_long.csv")
    with open(long_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["version", "gold", "pred", "count"])
        for version, rows in data.items():
            row_labels, col_labels, counts = confusion(task, rows)
            write_matrix(os.path.join(CM_DIR, f"{task}_{version}.csv"), row_labels, col_labels, counts)
            for g in row_labels:
                for p in col_labels:
                    w.writerow([version, g, p, counts.get((g, p), 0)])
            if show:
                print_matrix(f"{task} {version}", row_labels, col_labels, counts)

    print(f"\n저장 완료 (task={task})")
    print(f"  rows:      {rows_path}")
    print(f"  summary:   {summary_path}")
    print(f"  confusion: {long_path}")
    print(f"  matrices:  {CM_DIR}{os.sep}{task}_<version>.csv")


if __name__ == "__main__":
    tasks = sys.argv[1:] or ["cls", "scoring", "extract"]
    for t in tasks:
        export(t)
