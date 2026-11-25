"""버전별 혼동 행렬·클래스별 지표·종합 지표를 모아 prompt_versions/analysis.json으로 저장한다. 결과 화면(프롬프트 개선 탭)이 읽는다.
저장된 응답(store)만 읽는다. 없는 응답은 LLM을 호출해 만들어 버리므로 --test는 최종 시험이 끝난 뒤에만 쓴다.
python build_version_analysis.py [--test]
"""
import json
import math
import os
import sys

import lib
import rr
import versions as V

sys.path.insert(0, lib.AB)
import confusion_tools as C  # noqa: E402

FAIL = C.FAIL


def clean(v):
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def analyze(task, rows, items):
    fields = {}
    for r in rows:
        m = items[r["idx"]][1]
        for name, labs, g, p in C._fields(task, r, m):
            f = fields.setdefault(name, {"labels": labs, "counts": {}})
            pk = p if p in labs else FAIL
            f["counts"][(g, pk)] = f["counts"].get((g, pk), 0) + 1
    out = []
    for name, f in fields.items():
        labs = f["labels"]; cols = labs + [FAIL]
        mat = [[f["counts"].get((g, c), 0) for c in cols] for g in labs]
        per = []
        for k, lab in enumerate(labs):
            tp = mat[k][k]; sup = sum(mat[k]); pt = sum(mat[j][k] for j in range(len(labs)))
            pr = tp / pt if pt else None; rc = tp / sup if sup else None
            f1 = (2 * pr * rc / (pr + rc)) if pr and rc else (0.0 if sup and pt else None)
            per.append({"label": lab, "support": sup, "precision": pr, "recall": rc, "f1": f1})
        out.append({"name": name, "labels": labs, "columns": cols, "matrix": mat, "per_label": per})
    m = lib.summarize(task, rows, items)
    return {"n": len(rows), "fields": out, "metrics": {k: clean(v) for k, v in m.items()}}


def main(with_test):
    res = {}
    for task in ("cls", "scoring", "extract"):
        items, devi, Ho = rr._items(task)
        res[task] = {}
        for ver in sorted(os.listdir(os.path.join(V.ROOT_V, task)), key=lambda x: int(x[1:])):
            try:
                P = rr.pieces_for(task, ver)
            except Exception:
                continue
            tag = ver if ver != "v1" else "base"
            for cid in [rr.SEL[task]]:  # 선정 조합만 (후보 5개 전체를 새로 부르면 오래 걸린다)
                rows = lib.evaluate(task, cid, P, tag, items, devi, "dev")
                res[task].setdefault(ver, {}).setdefault(cid, {})["dev"] = analyze(task, rows, items)
    if with_test:
        import final_test as FT
        for task in ("cls", "scoring", "extract"):
            if task == "cls":
                items = FT.load_test2(); idxs, split = list(range(len(items))), "fresh2"
            else:
                items, _, _, _, idxs = lib.split_idx(task); split = "test"
            for ver in FT.VERS[task]:
                P = rr.pieces_for(task, ver); tag = ver if ver != "v1" else "base"
                for cid in [rr.SEL[task]]:
                    rows = lib.evaluate(task, cid, P, tag, items, idxs, split)
                    res[task].setdefault(ver, {}).setdefault(cid, {})["test"] = analyze(task, rows, items)
    path = os.path.join(V.ROOT_V, "analysis.json")
    json.dump(res, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    print("저장", path)


if __name__ == "__main__":
    main("--test" in sys.argv)
