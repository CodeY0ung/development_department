"""과제별 홀드아웃 후보 CSV({task}_holdout_candidates.csv)를 합쳐 결과 화면용 finalists_screen_vs_holdout.csv를 만든다.
후보 전체를 담고, 최고와의 차이(짝지어 비교)·선정 여부·역할 열을 함께 둔다.
실행: python ablation/rebuild_finalists.py
"""
import csv
import os

CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "real_full", "csv")
COLS = ["task", "config_id", "n_screen", "n_holdout", "primary_metric", "screen_primary", "holdout_primary",
        "holdout_item_acc", "holdout_ci_lo", "holdout_ci_hi", "holdout_cost_idx", "holdout_parse_fail",
        "diff_vs_best", "diff_ci_lo", "diff_ci_hi", "indistinguishable_from_best", "is_best", "selected", "role"]

rows = []
for task in ("cls", "scoring", "extract"):
    p = os.path.join(CSV, f"{task}_holdout_candidates.csv")
    if os.path.exists(p):
        rows += [{k: r.get(k, "") for k in COLS} for r in csv.DictReader(open(p, encoding="utf-8-sig"))]
with open(os.path.join(CSV, "finalists_screen_vs_holdout.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    w.writerows(rows)
print(len(rows), "행")
