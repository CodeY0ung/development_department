"""평가셋 보강: 소수 라벨(성능 저하, 빈값)을 추가한 확장 평가셋을 만든다.

- 기존 250건은 순서·번호를 그대로 두고, 뒤에 추가 40건(번호 250~289)을 붙인다.
  -> 기존 스크리닝 표본(번호 0~249)과 이미 계산한 결과가 그대로 유효하다.
- 추가 항목의 정답은 본문 전체를 읽고 LABELING_GUIDE.md 기준으로 판정했다.

출력: ablation/data_raw/bugzilla_eval_all.jsonl, labels_all_multi.jsonl
실행: python ablation/build_extra_dataset.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data_raw")
sys.path.insert(0, os.path.dirname(HERE))
from llm_scoring_v2 import to_score  # noqa: E402  (실서비스 판정 함수)

P, U, F = "성능 저하", "UI/표시", "기능 오류"
# id: (분류 라벨 집합, 체크리스트 비트 env/steps/expected/timing/error/asset, os, 증상, 출처 파일)
EXTRA = {
    # --- 성능 저하: 수정 완료(FIXED) 리포트
    1911022: ([P], "011000", "없음", "응답없음", "pool"),
    1924193: ([P], "011100", "없음", "기타", "pool"),
    1927094: ([P], "000000", "없음", "기타", "pool"),
    1949451: ([P, U], "101000", "없음", "기타", "pool"),
    2027860: ([P], "011000", "없음", "기타", "pool"),
    2056929: ([P], "111000", "Linux", "응답없음", "pool"),
    2059393: ([P], "111100", "Linux", "기타", "pool"),
    2073539: ([P], "111000", "Windows", "기타", "pool"),
    2086580: ([P], "001000", "없음", "기타", "pool"),
    1923585: ([P], "011000", "없음", "응답없음", "pool"),
    1993760: ([P], "101000", "Linux", "기타", "pool"),
    1924841: ([P], "000000", "없음", "기타", "pool"),
    1904623: ([P], "000010", "없음", "기타", "pool"),
    1986711: ([P], "011000", "없음", "기타", "pool"),
    2027571: ([P], "111000", "Android", "기타", "pool"),
    2052169: ([P], "100000", "Android", "기타", "pool"),
    2054085: ([P], "111000", "없음", "기타", "pool"),
    1893784: ([P], "111100", "Android", "기타", "pool"),
    2046301: ([P], "101100", "Windows", "응답없음", "pool"),
    2049845: ([P], "111000", "Linux", "응답없음", "pool"),
    1918208: ([P], "011000", "없음", "기타", "pool"),
    1996984: ([P], "001000", "없음", "응답없음", "pool"),
    2040055: ([P], "011100", "없음", "응답없음", "pool"),
    # --- 성능 저하: 정보 부족으로 종료된(INCOMPLETE) 리포트 중 증상이 성능인 건
    1879310: ([P], "110000", "Android", "기타", "pool"),
    1915757: ([P], "101100", "macOS", "기타", "pool"),
    1875634: ([P], "111100", "macOS", "기타", "pool"),
    1931751: ([P], "101000", "Linux", "기타", "pool"),
    1931780: ([P], "101100", "Windows", "응답없음", "pool"),
    1922778: ([P], "111000", "Windows", "응답없음", "pool"),
    1911875: ([P], "001000", "없음", "응답없음", "pool"),
    1925851: ([P], "101100", "Windows", "응답없음", "pool"),
    1912408: ([P], "100100", "Windows", "응답없음", "pool"),
    1938030: ([P], "100100", "macOS", "응답없음", "pool"),
    1931810: ([P], "000100", "없음", "기타", "invalid"),
    # --- 빈값(판정 불가): 본문만으로 4개 라벨 중 하나를 확정할 수 없는 리포트
    1887578: ([], "110000", "macOS", "없음", "pool"),
    1914708: ([], "100100", "Windows", "없음", "pool"),
    1894609: ([], "100000", "없음", "없음", "pool"),
    1913355: ([], "111000", "Windows", "없음", "pool"),
    1894493: ([], "100000", "macOS", "없음", "invalid"),
    1900068: ([], "000000", "없음", "없음", "invalid"),
}


def load_by_id(name):
    return {r["id"]: r for r in (json.loads(l) for l in open(os.path.join(D, name), encoding="utf-8"))}


def main():
    base = [json.loads(l) for l in open(os.path.join(D, "bugzilla_eval_250.jsonl"), encoding="utf-8")]
    base_labels = [json.loads(l) for l in open(os.path.join(D, "labels_250_multi.jsonl"), encoding="utf-8")]
    sources = {"pool": load_by_id("bugzilla_extra_pool.jsonl"), "invalid": load_by_id("bugzilla_extra_invalid.jsonl")}
    existing = {r["id"] for r in base}

    items, labels = list(base), list(base_labels)
    for k, (bid, (cls, bits, os_, sym, src)) in enumerate(EXTRA.items()):
        assert bid not in existing, f"이미 평가셋에 있음: {bid}"
        r = sources[src][bid]
        idx = len(base) + k
        items.append({k2: r.get(k2) for k2 in ("id", "url", "product", "component", "op_sys", "platform", "keywords",
                                               "creation_time", "summary", "body")} | {"extra": True})
        met = sum(c == "1" for c in bits)
        labels.append({"idx": idx, "id": bid, "url": r["url"], "product": r["product"], "unresolved": not cls,
                       "cls_labels": cls, "symptom_labels": [] if sym == "없음" else [sym], "os": os_, "bits": bits,
                       "met": met, "score": to_score(met), "extra": True})

    with open(os.path.join(D, "bugzilla_eval_all.jsonl"), "w", encoding="utf-8") as f:
        for r in items:
            f.write(json.dumps(r, ensure_ascii=False) + chr(10))
    with open(os.path.join(D, "labels_all_multi.jsonl"), "w", encoding="utf-8") as f:
        for m in labels:
            f.write(json.dumps(m, ensure_ascii=False) + chr(10))

    import collections
    prim = collections.Counter("빈값" if m["unresolved"] else m["cls_labels"][0] for m in labels)
    print(f"확장 평가셋 {len(items)}건 (기존 {len(base)} + 추가 {len(EXTRA)})")
    print("분류(주 라벨):", dict(prim))
    print("점수 분포:", sorted(collections.Counter(m["score"] for m in labels).items()))


if __name__ == "__main__":
    main()
