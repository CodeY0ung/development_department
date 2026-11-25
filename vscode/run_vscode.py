"""VS Code 골든셋 G1(200건)으로 기법 조합 평가를 돌린다. 세 과제가 같은 200건을 쓴다.

기존 평가 모듈(real_eval, real_full, grid)은 Bugzilla와 3개 라벨에 묶여 있어서, 실행 시점에 라벨·경로·로더·분류 조각만 바꿔 끼운다
(기존 파일과 Bugzilla 결과는 건드리지 않는다). 결과는 ablation/results/vscode_full/ 에 쌓인다.

실행: python vscode/run_vscode.py <v0|screen|confirm|all>
  v0       기법 없는 날것의 프롬프트를 200건 전체에서 한 번 잰다(참고 수치, 기준 아님)
  screen   조합 전체(분류 32[CoT는 압축만], 점수 17, 추출 64)를 스크리닝 60건으로 평가하고 과제별 상위 5개를 뽑는다
  confirm  상위 5개를 나머지 140건(홀드아웃)에서 확인한다
  all      screen + confirm
"""
import csv
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AB = os.path.join(ROOT, "ablation")
sys.path.insert(0, AB)
sys.path.insert(0, HERE)

import cls_vscode as V  # noqa: E402
import grid  # noqa: E402
import real_eval as R  # noqa: E402
import real_full as F  # noqa: E402

DATA = os.path.join(HERE, "data")
FULL = os.path.join(AB, "results", "vscode_full")
CSV = os.path.join(FULL, "csv")


def load_items(task=None):
    """(본문, 메타) 목록. 세 과제 모두 같은 200건. 메타는 real_eval 지표가 읽는 키를 맞춘다."""
    gold = {json.loads(l)["idx"]: json.loads(l) for l in open(os.path.join(DATA, "golden_g1.jsonl"), encoding="utf-8")}
    lab = {json.loads(l)["idx"]: json.loads(l) for l in open(os.path.join(DATA, "labels_g1.jsonl"), encoding="utf-8")}
    items = []
    for i in sorted(gold):
        g, l = gold[i], lab[i]
        meta = {"idx": i, "id": g["id"], "cls_labels": [g["cls"]], "unresolved": False, "bits": l["bits"],
                "os": l["os"], "symptom_labels": [] if l["symptom"] == "없음" else [l["symptom"]],
                "synthetic": bool(g.get("synthetic"))}
        items.append((f"{g['summary']}\n{g['body']}", meta))
    return items


def stratified_screen(items, n_per_class=12, seed=20261126):
    """클래스별 같은 수(12건 x 5 = 60)로 뽑은 스크리닝 집합. 세 과제가 함께 쓴다."""
    rng = random.Random(seed)
    groups = {}
    for i, (_, m) in enumerate(items):
        groups.setdefault(m["cls_labels"][0], []).append(i)
    chosen = []
    for c in V.LABELS:
        pool = groups[c][:]
        rng.shuffle(pool)
        chosen += pool[:n_per_class]
    return sorted(chosen)


def activate():
    """기존 모듈의 라벨·경로·로더·분류 조각을 VS Code용으로 바꿔 끼운다."""
    R.CLS_LABELS = V.LABELS
    R.BOLD = __import__("re").compile(r"\*\*(" + "|".join(V.LABELS) + r"|빈값)\*\*")
    R.load_items = load_items
    F.FULL, F.CSV = FULL, CSV
    os.makedirs(CSV, exist_ok=True)
    F.stratified_screen = stratified_screen
    for name, obj in {"CLS_ROLE": V.ROLE, "CLS_RUBRIC": V.RUBRIC, "CLS_FEWSHOT": V.FEWSHOT, "CLS_EMPTY": V.EMPTY_STANDALONE,
                      "NATURAL_FORMAT": V.NATURAL_FORMAT, "FINAL_EMPTY": V.FINAL_EMPTY, "FINAL_NO_EMPTY": V.FINAL_NO_EMPTY,
                      "COT_FULL_MD": V.COT_FULL_MD, "COT_SHORT": V.COT_SHORT, "LABEL_SIMPLE": V.LABEL_SIMPLE,
                      "parse_natural": V.parse_natural, "parse_natural_empty": V.parse_natural_empty, "parse_final": V.parse_final}.items():
        setattr(grid, name, obj)


def use_combo_v1():
    """v1 조합(기법 7개 전수, 과제당 128개)으로 조합 생성기·예측기·요인 목록을 바꿔 끼운다."""
    import combo_v1 as C1
    sys.path.insert(0, HERE)
    for t in ("cls", "scoring", "extract"):
        grid.CONFIGS[t] = (lambda t=t: C1.make_configs(t))
    grid.predict = lambda cfg, inquiry: C1.PREDICT[cfg.task](cfg, inquiry)
    R.predict_cls_multi = lambda cfg, inquiry: C1.PREDICT["cls"](cfg, inquiry)
    for t in F.FACTOR_ORDER:
        F.FACTOR_ORDER[t] = list(C1.FACTORS)


def v0_configs():
    cls = grid.Config(task="cls", cid="v0", factors={"R": 0, "E": 0, "F": 0, "M": 0, "C": "none"}, system=V.V0_PROMPT, meta={"E": 0, "C": "none"})
    ext = next(c for c in grid.configs("extract") if c.cid == "R0A0F0EV0C0M0")
    return {"cls": cls, "scoring": grid.SCORE_BASELINE, "extract": ext}


def run_v0(items):
    idx = list(range(len(items)))
    rows_out = []
    for task, cfg in v0_configs().items():
        print(f"[v0:{task}] {len(idx)}건", flush=True)
        rows = F.ensure(task, cfg, idx, items)
        s = F.summarize(task, cfg, rows, items)
        rows_out.append({"task": task, "config_id": cfg.cid, "n": len(rows), **{k: s[k] for k in s if k not in ("task", "config_id")}})
        print(task, {k: round(v, 4) for k, v in s.items() if isinstance(v, float)}, flush=True)
    keys = sorted({k for r in rows_out for k in r})
    with open(os.path.join(CSV, "v0_summary.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows_out)


def main(mode):
    activate()
    if mode != "v0":
        use_combo_v1()
    items = load_items()
    frozen = os.path.join(FULL, "screen_idx.json")
    if os.path.exists(frozen):
        S = json.load(open(frozen, encoding="utf-8"))
    else:
        S = stratified_screen(items)
        json.dump(S, open(frozen, "w"))
    print(f"골든셋 {len(items)}건, 스크리닝 {len(S)}건, 홀드아웃 {len(items) - len(S)}건", flush=True)
    if mode == "v0":
        run_v0(items)
    if mode in ("screen", "all"):
        F.screen(items, S)
        F.analyze_screen(items, S)
    if mode in ("confirm", "all"):
        F.confirm(items, S)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
