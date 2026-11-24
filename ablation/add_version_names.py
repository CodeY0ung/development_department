"""결과 CSV에 '버전 이름'과 '조합 설명' 열을 붙인다.

대상: ablation/results/real_full/csv/{cls,scoring,extract}_screen_summary.csv, finalists_screen_vs_holdout.csv
실행: python ablation/add_version_names.py   (여러 번 실행해도 열이 중복되지 않는다)
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import version_names as V  # noqa: E402

CSV_DIR = os.path.join(HERE, "results", "real_full", "csv")
NEW_COLS = ["version_id", "version_name", "combo_label"]


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows, keys):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def factors_from_cid(task, cid):
    """요약 CSV에는 요인 열이 있지만, 파이널리스트 CSV에는 없으므로 조합 ID로 복원한다."""
    import re
    if task == "scoring" and cid == "base":
        return {"CL": 0, "SEC": 0, "FEW": 0, "EVID": 0, "MD": 0}
    rx = {"cls": r"R(\d)E(\d)F(\d)M(\d)C(none|full|short)",
          "scoring": r"CL(\d)SEC(\d)FEW(\d)EVID(\d)M(\d)",
          "extract": r"R(\d)A(\d)F(\d)EV(\d)C(\d)M(\d)"}[task]
    m = re.fullmatch(rx, cid)
    return dict(zip(V.FACTOR_KEYS[task], m.groups()))


def annotate(path, task_of_row):
    rows = read(path)
    if not rows:
        return 0
    for r in rows:
        task = task_of_row(r)
        cid = r["config_id"]
        r["version_id"] = V.version_id(task, cid)
        r["version_name"] = V.version_name(task, cid)
        r["combo_label"] = V.combo_label(task, factors_from_cid(task, cid))
    keys = [k for k in rows[0].keys() if k not in NEW_COLS]
    # 조합 ID 바로 뒤에 두 열을 둔다
    pos = keys.index("config_id") + 1
    keys = keys[:pos] + NEW_COLS + keys[pos:]
    write(path, rows, keys)
    return len(rows)


def main():
    total = 0
    for task in ["cls", "scoring", "extract"]:
        p = os.path.join(CSV_DIR, f"{task}_screen_summary.csv")
        if os.path.exists(p):
            n = annotate(p, lambda r, t=task: t)
            total += n
            print(f"{os.path.basename(p)}: {n}행")
    p = os.path.join(CSV_DIR, "finalists_screen_vs_holdout.csv")
    if os.path.exists(p):
        n = annotate(p, lambda r: r["task"])
        total += n
        print(f"{os.path.basename(p)}: {n}행")
    print("완료")


if __name__ == "__main__":
    main()
