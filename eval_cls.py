"""llm_cls(v1) vs llm_cls_v2 비교 평가. 정답은 작성자가 직접 라벨링한 값 ('' = 빈값).

실행: python eval_cls.py  (.env의 ANTHROPIC_API_KEY 사용)
"""
import os
import re
import statistics
import sys
import time

PROJECT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT)

import anthropic  # noqa: E402
from llm_config import get_client  # noqa: E402

import llm_cls  # noqa: E402
import llm_cls_v2  # noqa: E402


GOLD = [
    ("로그인 버튼을 누르면 앱이 갑자기 꺼져요. 안드로이드 13 사용 중입니다.", "기능 오류"),
    ("검색 결과가 뜨는데 3초 넘게 걸려요. 예전엔 바로 떴던 것 같아요.", "성능 저하"),
    ("다크 모드로 바꾸니까 설정 화면 글자가 흰 배경에 안 보입니다.", "UI/표시"),
    ("결제 완료 후 주문 내역에 주문이 안 뜹니다. 결제는 빠져나갔어요.", "기능 오류"),
    ("이미지 업로드 후 미리보기가 세로로 찌그러져서 나와요.", "UI/표시"),
    ("백그라운드에 두고 한참 있다가 돌아오면 배터리가 평소보다 훨씬 빨리 닳아요.", "성능 저하"),
    ("구독 해지 방법이 어디 있는지 모르겠어요.", "기타"),
    ("하단 탭 아이콘이 겹쳐서 눌러도 엉뚱한 메뉴가 열립니다.", "기능 오류"),  # 경계 사례
    ("앱이 이상해요.", ""),  # 근거 부족 -> 빈값 기대
    ("회원 탈퇴는 어디에서 할 수 있나요?", "기타"),
    ("로그인을 해도 계속 실패 메시지가 떠요.", "기능 오류"),
    ("스크롤을 내리면 목록 글자들이 서로 겹쳐 보여요.", "UI/표시"),
    ("앱을 켜면 3분 넘게 로딩 화면만 떠요.", "성능 저하"),
    ("다크 모드 기능을 추가해 주시면 좋겠어요.", "기타"),
    ("사진 저장 버튼을 누르면 항상 실패해요.", "기능 오류"),
    ("요금이 두 번 청구됐어요.", "기타"),
]

LABELS = ["기능 오류", "성능 저하", "UI/표시", "기타"]
RUNS = 2
client = get_client()


def call(module, inquiry):
    t0 = time.time()
    r = client.messages.create(
        model=module.MODEL,
        max_tokens=2048,
        system=module.SYSTEM_PROMPT,
        messages=[{"role": "user", "content": inquiry}],
    )
    latency = time.time() - t0
    text = "".join(getattr(b, "text", "") or "" for b in r.content)
    return text, latency, r.usage.output_tokens


def parse_v1(text):
    m = re.search(r"\*\*(기능 오류|성능 저하|UI/표시|기타)\*\*", text)
    if m:
        return m.group(1)
    hits = [(text.find(label), label) for label in LABELS if label in text]
    return min(hits)[1] if hits else "?"


def parse_v2(text):
    return llm_cls_v2.parse_label(text)


def evaluate(module, parser):
    rows = []
    for run in range(RUNS):
        for inquiry, gold in GOLD:
            text, latency, out_tok = call(module, inquiry)
            pred = parser(text)
            rows.append(dict(run=run, inquiry=inquiry, gold=gold, pred=pred,
                             ok=pred == gold, latency=latency, out_tok=out_tok))
    return rows


def summarize(name, rows):
    n = len(rows)
    acc = sum(r["ok"] for r in rows) / n
    nonempty = [r for r in rows if r["gold"]]
    acc_ne = sum(r["ok"] for r in nonempty) / len(nonempty)
    empties_pred = sum(1 for r in rows if r["pred"] == "")
    empty_gold = [r for r in rows if r["gold"] == ""]
    empty_hit = sum(1 for r in empty_gold if r["pred"] == "")
    unparsed = sum(1 for r in rows if r["pred"] == "?")
    by_inq = {}
    for r in rows:
        by_inq.setdefault(r["inquiry"], []).append(r["pred"])
    consistency = sum(len(set(v)) == 1 for v in by_inq.values()) / len(by_inq)
    print(f"\n=== {name} (n={n}) ===")
    print(f"전체 정확도: {acc:.1%}  |  빈값 제외 정확도: {acc_ne:.1%}")
    print(f"빈값 예측: {empties_pred}회  |  빈값 정답 적중: {empty_hit}/{len(empty_gold)}")
    print(f"파싱 실패: {unparsed}회  |  run 간 일치율: {consistency:.1%}")
    print(f"평균 출력 토큰: {statistics.mean(r['out_tok'] for r in rows):.0f}  |  "
          f"평균 지연: {statistics.mean(r['latency'] for r in rows):.2f}s")
    for r in [r for r in rows if not r["ok"]][:10]:
        print(f"  오답 run{r['run']}: gold={r['gold'] or '빈값'} pred={r['pred'] or '빈값'} | {r['inquiry']}")


if __name__ == "__main__":
    summarize("v1 (llm_cls.py)", evaluate(llm_cls, parse_v1))
    summarize("v2 (llm_cls_v2.py)", evaluate(llm_cls_v2, parse_v2))
