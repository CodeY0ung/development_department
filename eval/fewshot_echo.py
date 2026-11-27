"""few-shot 프롬프트가 예시의 답을 베끼는지 저장된 응답으로 확인한다. 모델 호출 없음.

실행: python -m eval.fewshot_echo            (score_feature v4와 v7 비교)
보는 것
  copied    : 근거(evidence)에 예시 글의 구절이 있고 그 구절이 입력 글에는 없는 판정 수 (예시 문장을 베낀 것)
  ungrounded: 근거가 입력 글(제목·본문)에서 그대로 찾아지지 않는 비율 (v4와 비교한다. 따옴표, 공백, 대소문자, 줄임표는 무시)
  combos    : 예측한 세 항목 조합의 분포. 예시의 조합 쪽으로 쏠렸는지 정답 분포, 비교 버전과 함께 본다
본문은 출력하지 않는다.
"""
import json
import re
import sys
from collections import Counter

from eval import feature_new as N
from eval import rules_eval as E
from service import triage_rules as T

TASK = "score_feature"
SHINGLE = 4


def words(text):
    return re.findall(r"[^\W_]+", (text or "").lower())


def grams(w, n=SHINGLE):
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def example_texts(system):
    """프롬프트의 <example> 안에서 예시 글의 제목과 본문만 뽑는다."""
    out = []
    for block in re.findall(r"<example id=[^>]*>(.*?)</example>", system, re.S):
        out += re.findall(r"^(?:제목|본문): (.*)$", block, re.M)
    return out


def grounded(evidence, source):
    """근거의 각 조각(줄임표로 나뉜)이 입력에 낱말 순서대로 이어져 있으면 True."""
    hay = " " + " ".join(words(source)) + " "
    parts = [" ".join(words(p)) for p in re.split(r"\.\.\.|…", evidence)]
    return all(f" {p} " in hay for p in parts if p)


def stores(name, ver):
    prompts = {"classify": "v1", "symptom": "v2", "score_defect": "v3", TASK: ver}
    if name == "validation":
        folders = ["responses"] + [f"variance/feature_repeat/{r}/validation" for r in ("rep2", "rep3")]
    elif name == "boundary":
        folders = ["responses_boundary"] + [f"variance/feature_repeat/{r}/boundary" for r in ("rep2", "rep3")]
    else:
        folders = [f"variance/{'feature_new' if name == 'new' else 'feature_owner'}/{r}" for r in N.REPS]
    return [E.load_store(TASK, prompts, f) for f in folders]


SETS = {"validation": lambda: E.GOLD_VERSION, "boundary": lambda: E.BOUNDARY, "new": lambda: "boundary_feature_v2",
        "owner": lambda: "boundary_feature_owner_v2"}


def measure(ver, examples):
    shingles = set().union(*(grams(words(t)) for t in examples)) if examples else set()
    copied, ungrounded, total, combos, gold_combos = [], 0, 0, Counter(), Counter()
    for name, gold_name in SETS.items():
        rows = [r for r in E.load_gold(gold_name()) if r["labels"]["type"] == "기능 요청"]
        for n, store in enumerate(stores(name, ver)):
            for r in rows:
                data = store[r["id"]]["data"]
                source = r["title"] + "\n" + T.prepare_body(r["body"])
                combos[tuple(int(bool(data[k]["met"])) for k in T.ITEM_NAMES[TASK])] += 1
                if n == 0:
                    gold_combos[tuple(int(r["labels"]["items"][v]) for v in T.ITEM_NAMES[TASK].values())] += 1
                for key in T.ITEM_NAMES[TASK]:
                    evidence = data[key]["evidence"].strip()
                    if not evidence:
                        continue
                    total += 1
                    ungrounded += not grounded(evidence, source)
                    if (grams(words(evidence)) & shingles) - grams(words(source)):
                        copied.append((name, n + 1, r["id"], key))
    size = sum(combos.values())
    return {"evidence_total": total, "ungrounded": ungrounded, "ungrounded_rate": ungrounded / total,
            "copied": copied, "combo_share": {"".join(map(str, k)): v / size for k, v in sorted(combos.items())},
            "gold_combo_share": {"".join(map(str, k)): v / sum(gold_combos.values()) for k, v in sorted(gold_combos.items())}}


def main(base="v4", new="v7"):
    examples = example_texts(T.load(TASK, new).system)
    assert examples, f"{new}에 <example> 블록이 없다"
    out = {"base": base, "new": new, "examples": len(examples) // 2,
           "results": {v: measure(v, examples) for v in (base, new)}}
    target = E.OUT / "variance" / "fewshot" / f"echo_{base}_{new}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    result = main(*sys.argv[1:])
    for ver, m in result["results"].items():
        print(f"{ver}: 근거 {m['evidence_total']}개, 입력에서 못 찾은 근거 {m['ungrounded']}개({m['ungrounded_rate']:.1%}), 예시 구절을 옮긴 근거 {len(m['copied'])}개")
        for c in m["copied"][:20]:
            print("   ", c)
    combos = sorted(set().union(*(m["combo_share"] for m in result["results"].values()), result["results"][result["new"]]["gold_combo_share"]))
    print("조합(동작·이유·예시)  정답  " + "  ".join(result["results"]))
    for c in combos:
        print(f"   {c}   {result['results'][result['new']]['gold_combo_share'].get(c, 0):6.1%} " +
              " ".join(f"{m['combo_share'].get(c, 0):6.1%}" for m in result["results"].values()))
