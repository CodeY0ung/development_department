"""라운드 실행 도구 (선정 조합 하나로 개발용 반복 -> 마지막에 후보 5개 확인).

python ablation/prompt_opt/rr.py init                      v1(원래), v2 스냅샷을 prompt_versions/에 만든다
python ablation/prompt_opt/rr.py mk <task> <ver>           defs/<task>_<ver>.py의 OVERRIDES로 새 버전을 만든다 (불변 스냅샷 + 로그)
python ablation/prompt_opt/rr.py dev <task> <ver> [all]    DEV에서 선정 조합(all이면 후보 5개)을 평가하고 로그에 기록한다
python ablation/prompt_opt/rr.py errs <task> <ver>         DEV 오답 유형과 사례(선정 조합)를 보여 준다
"""
import collections
import importlib.util
import os
import re
import sys

import lib
import versions as V
import cls_pieces
import scoring_pieces
import extract_pieces
import cls_round
import opt_round

HERE = os.path.dirname(os.path.abspath(__file__))
SEL = {"cls": "R1E0F1M0Cnone", "scoring": "CL1SEC1FEW0EVID0M0", "extract": "R1A1F0EV0C0M0"}
CANDS = {"cls": cls_round.CANDS, "scoring": opt_round.CANDS["scoring"], "extract": opt_round.CANDS["extract"]}
BASE = {"cls": lib.CLS_BASE, "scoring": lib.SCORING_BASE, "extract": lib.EXTRACT_BASE}
PIECES_V2 = {"cls": cls_pieces.PIECES["v2"], "scoring": scoring_pieces.PIECES["v2"], "extract": extract_pieces.PIECES["v2"]}
KEYM = {"cls": ("exact_set_acc", "macro_f1"), "scoring": ("qwk", "exact", "item_acc(5항목)"),
        "extract": ("acc_os_and_symptom", "acc_os", "acc_symptom", "macro_f1_symptom")}


def pieces_for(task, ver):
    return None if ver == "v1" else V.full_pieces(task, ver)


def init():
    for task in ("cls", "scoring", "extract"):
        if not V.exists(task, "v1"):
            V.create_version(task, "v1", dict(BASE[task]), None, 0, "원래 프롬프트(기법 조각 그대로)")
        if not V.exists(task, "v2"):
            V.create_version(task, "v2", V.overlay(task, "v1", PIECES_V2[task]), "v1", 1,
                             "라운드 1: DEV 오답 분석 반영 (prompt_opt/CHANGELOG.md 참고)")
    V.render_md()
    print("init 완료")


def mk(task, ver):
    path = os.path.join(HERE, "defs", f"{task}_{ver}.py")
    spec = importlib.util.spec_from_file_location("d", path)
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)
    V.create_version(task, ver, V.overlay(task, d.PARENT, d.OVERRIDES), d.PARENT, d.ROUND, d.REASON)
    V.render_md()
    print(task, ver, "생성. 바뀐 조각:", V.manifest(task, ver)["changed"])


def _items(task):
    items, dev, S, He, Ho = lib.split_idx(task)
    return items, dev, Ho


def dev(task, ver, allc=False):
    items, devi, _ = _items(task)
    P = pieces_for(task, ver)
    res = {}
    for cid in (CANDS[task] if allc else [SEL[task]]):
        rows = lib.evaluate(task, cid, P, ver if ver != "v1" else "base", items, devi, "dev")
        m = lib.summarize(task, rows, items)
        res[cid] = {**{k: round(m[k], 4) for k in KEYM[task]}, "cost_idx": int(m["cost_idx"]), "parse_fail": m["parse_fail"], "n": len(rows)}
        print(task, ver, cid, res[cid], flush=True)
    if ver != "v1":
        V.log_result(task, ver, V.manifest(task, ver)["round"], "dev_result", res, "후보 5개" if allc else "선정 조합만")
        V.render_md()
    return res


def errs(task, ver):
    items, devi, _ = _items(task)
    rows = lib.evaluate(task, SEL[task], pieces_for(task, ver), ver if ver != "v1" else "base", items, devi, "dev")
    c = collections.Counter()
    lines = []
    for r in rows:
        m = items[r["idx"]][1]
        if task == "cls":
            g = m["cls_labels"][0]
            p = r["pred"][0] if isinstance(r["pred"], list) and r["pred"] else str(r["pred"])
            if g != p:
                c[(g, p)] += 1
                summ = items[r["idx"]][0].split("\n", 1)
                lines.append(f"#{r['idx']} {g}->{p} | {summ[0][:100]} | {re.sub(chr(92)+'s+', ' ', summ[1] if len(summ) > 1 else '')[:160]}")
        elif task == "scoring":
            g, p = lib.R.score_pair(r, items)
            if g != p:
                c[(g, p)] += 1
            gm = ["env", "steps", "expected", "timing", "error"]
            for k, bit in zip(gm, m["bits"][:5]):
                pm = bool((r.get("met") or {}).get(k))
                if pm != (bit == "1"):
                    c[("항목:" + k, "과충족" if pm else "미충족")] += 1
        else:
            g_os, g_sym = lib.R.extract_gold(m)
            pr = r["pred"] if isinstance(r["pred"], dict) else {}
            if pr.get("os") != g_os:
                c[("OS", g_os, pr.get("os"))] += 1
                summ = items[r["idx"]][0].split(chr(10), 1)
                lines.append(f"#{r['idx']} OS {g_os}->{pr.get('os')} | {summ[0][:90]} | {re.sub(chr(92)+'s+', ' ', summ[1] if len(summ) > 1 else '')[:200]}")
            if pr.get("symptom") != g_sym:
                c[("증상", g_sym, pr.get("symptom"))] += 1
    print("오답 유형:", dict(c.most_common()))
    print("\n".join(lines[:60]))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "init":
        init()
    elif cmd == "mk":
        mk(sys.argv[2], sys.argv[3])
    elif cmd == "dev":
        dev(sys.argv[2], sys.argv[3], len(sys.argv) > 4 and sys.argv[4] == "all")
    elif cmd == "errs":
        errs(sys.argv[2], sys.argv[3])
