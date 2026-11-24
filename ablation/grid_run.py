"""기법 조합 전수 실행 (고난도 평가셋). 이미 결과가 있는 조합은 건너뛴다(중단 후 재실행 가능).

실행:
  python ablation/grid_run.py cls            # 분류 48조합
  python ablation/grid_run.py scoring        # 점수 17조합
  python ablation/grid_run.py extract        # 추출 64조합
  python ablation/grid_run.py cls --runs 2   # 반복 횟수 지정 (기본 1)

결과: ablation/results/grid/{task}/{config_id}.json
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from common import parallel  # noqa: E402
from data_hard import HARD_CLS, HARD_EXTRACT, HARD_SCORE  # noqa: E402
import grid  # noqa: E402

ITEMS = {"cls": HARD_CLS, "scoring": HARD_SCORE, "extract": HARD_EXTRACT}
ROOT = os.path.join(HERE, "results", "grid")


def safe(cfg, inquiry):
    try:
        return grid.predict(cfg, inquiry)
    except Exception as e:  # 실패도 지표에 반영
        return {"pred": "ERR", "met": None, "in_tok": 0, "out_tok": 0, "latency": 0.0,
                "raw": "", "error": f"{type(e).__name__}: {e}"}


def run(task: str, runs: int = 1) -> None:
    items = ITEMS[task]
    cfgs = grid.configs(task)
    out_dir = os.path.join(ROOT, task)
    os.makedirs(out_dir, exist_ok=True)
    print(f"[{task}] 조합 {len(cfgs)}개 × 문항 {len(items)}개 × {runs}회", flush=True)

    for n, cfg in enumerate(cfgs, 1):
        path = os.path.join(out_dir, f"{cfg.cid}.json")
        if os.path.exists(path):
            print(f"  ({n}/{len(cfgs)}) {cfg.cid} 이미 있음, 건너뜀", flush=True)
            continue
        t0 = time.time()
        tasks = [(r, i) for r in range(runs) for i in range(len(items))]
        outs = parallel(lambda t: safe(cfg, items[t[1]][0]), tasks)
        rows = []
        for (r, i), out in zip(tasks, outs):
            rows.append({"run": r, "idx": i, "inquiry": items[i][0], **out})
        payload = {"task": task, "config_id": cfg.cid, "factors": cfg.factors, "rows": rows}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1)
        errs = sum(1 for r in rows if r["pred"] == "ERR")
        print(f"  ({n}/{len(cfgs)}) {cfg.cid} 완료 {time.time() - t0:.0f}s, 오류 {errs}건", flush=True)


if __name__ == "__main__":
    task = sys.argv[1] if len(sys.argv) > 1 else "cls"
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 1
    run(task, runs)
