"""분류 클래스 확장(6개 + 빈값)용 평가셋을 만든다.

- 기존 290건은 번호와 순서를 그대로 두고, 해당하는 건만 라벨을 고친다.
  (점수·추출 평가는 기존 290건 파일을 그대로 쓰므로 영향이 없다.)
- 뒤에 새로 수집한 크래시·멈춤, 보안·개인정보 건을 붙인다 (번호 290~).
- 정답 근거: 크래시·멈춤은 Bugzilla `crash`/`topcrash` 키워드와 본문, 보안·개인정보는 `sec-*`/`csectype-*` 키워드.
  기준은 LABELING_GUIDE.md 10장.

출력: ablation/data_raw/bugzilla_cls_v2.jsonl, labels_cls_v2.jsonl
실행: python ablation/build_cls_v2_dataset.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data_raw")

C, S, P = "크래시·멈춤", "보안·개인정보", "성능 저하"

# 기존 290건 중 라벨을 고치는 건 (본문을 읽고 판정)
RELABEL = {
    1882029: [C], 1877881: [C], 1884359: [C], 1878784: [C],          # 앱이 죽는 문제 (crash 키워드 3건 + 디버그 빌드 크래시)
    1883678: [S], 1887320: [S], 1873367: [S], 1873528: [S],          # sec-*/csectype-* 키워드
    1938030: [P, C], 2049845: [P, C],                                  # 느림과 함께 응답 없이 멈춤
}

# 새로 붙이는 건: 크래시·멈춤 (crash 키워드가 있고 본문이 사용자 보고 형태인 건)
NEW_CRASH = [1935218, 1927946, 1926558, 1927350, 1942419, 1952085, 1973450, 1995857, 2006449, 2008074,
             2031108, 2057435, 2076836, 1934450, 2037578, 1975044, 1897675, 1930546, 1931776, 1938824,
             1934499, 1918579, 1874630, 1878300, 1939450, 1921319, 1931756, 1877690, 2069919, 1988998, 1977071]
# 새로 붙이는 건: 보안·개인정보 (sec-*/csectype-* 키워드. 크래시·DoS 성격이 강한 건은 경계가 모호해 제외)
NEW_SECURITY = [1916742, 1928825, 1931233, 1932555, 1970997, 1972244, 1994164, 1997176, 2046858, 1889942,
                1894495, 1896250, 1969937, 1970084, 1979534, 1979918, 2036169, 2040834, 2049034, 1876595,
                1879786, 1886687, 1890615, 1902131, 1908684, 1917483, 1943804, 1950056, 1951280, 1955182,
                1910298, 1929005]


def jl(name):
    return [json.loads(l) for l in open(os.path.join(D, name), encoding="utf-8")]


def main():
    items = jl("bugzilla_eval_all.jsonl")
    labels = jl("labels_all_multi.jsonl")
    assert len(items) == len(labels) == 290
    by_id = {r["id"]: i for i, r in enumerate(items)}

    out_items, out_labels = list(items), []
    for i, (r, m) in enumerate(zip(items, labels)):
        m = dict(m)
        m["source"] = "orig"
        if r["id"] in RELABEL:
            m["cls_labels"] = RELABEL[r["id"]]
        out_labels.append(m)
    assert all(b in by_id for b in RELABEL), "재라벨 대상이 평가셋에 없음"

    pool = {r["id"]: r for r in jl("bugzilla_crashsec_pool.jsonl")}
    pool.update({r["id"]: r for r in jl("bugzilla_security_pool.jsonl")})
    existing = set(by_id)
    for ids, lab, src in [(NEW_CRASH, C, "crash"), (NEW_SECURITY, S, "security")]:
        for bid in ids:
            assert bid in pool, f"수집 풀에 없음: {bid}"
            assert bid not in existing, f"이미 평가셋에 있음: {bid}"
            existing.add(bid)
            r = pool[bid]
            idx = len(out_items)
            out_items.append({k: r.get(k) for k in ["id", "url", "product", "component", "op_sys", "platform",
                                                      "keywords", "creation_time", "summary", "body"]})
            out_labels.append({"idx": idx, "id": bid, "unresolved": False, "cls_labels": [lab], "source": src,
                               "keywords": r.get("keywords", [])})

    with open(os.path.join(D, "bugzilla_cls_v2.jsonl"), "w", encoding="utf-8") as f:
        for r in out_items:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(D, "labels_cls_v2.jsonl"), "w", encoding="utf-8") as f:
        for m in out_labels:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    from collections import Counter
    cnt = Counter("빈값" if m["unresolved"] else "/".join(m["cls_labels"]) for m in out_labels)
    print(len(out_items), "건")
    for k, v in sorted(cnt.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    sys.exit(main())
