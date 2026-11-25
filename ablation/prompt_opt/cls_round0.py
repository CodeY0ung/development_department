"""분류 라운드 0: 후보 5개의 원래 프롬프트를 DEV에서 측정하고 오류 유형을 본다 (DEV만 사용)."""
import json, sys, collections
sys.path.insert(0, 'ablation/prompt_opt')
import lib
CANDS = ["R1E0F0M0Cfull", "R1E1F1M0Cfull", "R1E0F1M0Cfull", "R1E1F0M0Cshort", "R1E0F1M0Cnone"]  # 마지막이 현재 선정 조합
if __name__ == "__main__":
    items, dev, S, He, Ho = lib.split_idx("cls")
    for cid in CANDS:
        rows = lib.evaluate("cls", cid, None, "base", items, dev, "dev")
        m = lib.summarize("cls", rows, items)
        print(cid, "DEV n", len(rows), "정확도 %.3f" % m["exact_set_acc"], "비용", int(m["cost_idx"]), "parse_fail", m["parse_fail"])
    # 오류 유형 (선정 조합과 최고 조합)
    for cid in (CANDS[0], CANDS[-1]):
        rows = lib.evaluate("cls", cid, None, "base", items, dev, "dev")
        c = collections.Counter()
        for r in rows:
            g = items[r["idx"]][1]["cls_labels"][0]
            p = r["pred"][0] if isinstance(r["pred"], list) and r["pred"] else str(r["pred"])
            if g != p: c[(g, p)] += 1
        print(cid, "DEV 오답", sum(c.values()), dict(c))
