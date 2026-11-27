"""결함 점수 호출의 추론 강도(effort) 실험: 기본 설정(score_defect)과 low(score_defect_low).

실행: python -m eval.effort_check smoke     (결함 글 5건 x 2설정 = 10번. 설정이 적용되는지, 출력 토큰과 시간이 줄어드는지 확인)
프롬프트는 같다(score_defect의 지금 버전). 글은 한 번에 하나씩, 글마다 먼저 부르는 설정을 바꾼다.
5건은 확인용이며 정확도나 속도의 결론에 쓰지 않는다. 결과: results/vscode/rules/variance/effort/smoke.json
"""
import json
import random
import statistics as st
import sys

from eval import rules_eval as E
from service import triage_rules as T

ARMS = {"default": "score_defect", "low": "score_defect_low"}  # llm_config.TASK_PARAMS의 이름
OUT = E.OUT / "variance" / "effort"
SEED = 31


def smoke(n=5):
    import llm_config
    client = llm_config.get_client()
    version = T.CURRENT["score_defect"]
    prompt = T.load("score_defect", version)
    rows = [r for r in E.load_gold() if r["labels"]["type"] == "결함"]
    random.Random(SEED).shuffle(rows)
    out = []
    for i, row in enumerate(rows[:n]):
        for arm in (("default", "low") if i % 2 == 0 else ("low", "default")):
            res = client.call(prompt.system, T.render_user(row["title"], row["body"]), schema=prompt.schema, task=ARMS[arm])
            items = T.parse_items("score_defect", res.data)
            out.append({"id": row["id"], "arm": arm, "effort": llm_config.params_for(ARMS[arm]).effort, "in_tok": res.in_tok,
                        "out_tok": res.out_tok, "latency": res.latency, "cache_read_tok": res.cache_read_tok,
                        "json_chars": len(json.dumps(res.data, ensure_ascii=False)), "items_match": items == row["labels"]["items"], "data": res.data})
            print(f"  {row['id']} {arm:7} 출력 {res.out_tok:5d}토큰  JSON {out[-1]['json_chars']:4d}자  {res.latency:5.1f}s  정답 일치 {out[-1]['items_match']}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "smoke.json").write_text(json.dumps({"prompt": f"score_defect_{version}", "model": llm_config.MODEL, "rows": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    for arm in ARMS:
        mine = [r for r in out if r["arm"] == arm]
        print(f"{arm:7} 평균 출력 {st.mean(r['out_tok'] for r in mine):.0f}토큰, JSON {st.mean(r['json_chars'] for r in mine):.0f}자, "
              f"시간 {st.mean(r['latency'] for r in mine):.1f}s, 입력 {st.mean(r['in_tok'] for r in mine):.0f}, 정답 일치 {sum(r['items_match'] for r in mine)}/{len(mine)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] != ["smoke"]:
        sys.exit("사용법: python -m eval.effort_check smoke")
    smoke()
