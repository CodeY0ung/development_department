"""VS Code 골든셋 G1을 만든다: 클래스 5개 균등(본문 3200자 이하), 양식 머리글 제거(정답 누수 방지).

- 제거: HTML 주석(<!-- ... -->, 템플릿 이름 bug_report_template 등이 정답을 드러냄), 템플릿 머리글 줄(Steps to reproduce 등 제목만 있는 줄)
- 유지: 본문의 사실(버전, OS 값, 재현 단계, 오류 문구 등). 정답(라벨 파생 클래스, OS, 증상)은 원문 기준으로 정한다.
- 제외: Copilot이 팀을 대신해 쓴 이슈("Authored with GitHub Copilot"), 팀이 쓴 취약점 공지(CVE 안내문, 문장 자체가 보안임을 드러내 분류가 공짜가 됨),
  릴리스 검증용 테스트 계획 글("Testing #NNNN"), 정리 후 본문이 너무 짧거나 긴 건
- 보안 클래스는 공지를 빼면 남는 이슈가 적어서 있는 만큼만 쓴다(클래스 균등이 깨진다).
출력: vscode/data/golden_g1.jsonl
"""
import json
import os
import random
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "vscode")
POOL = os.path.join(DATA, "pool.jsonl")
OUT = os.path.join(DATA, "golden_g1.jsonl")
CLASSES = ["결함", "개선 요청", "성능·안정성", "접근성", "보안"]
PER_CLASS = 40
MAX_LEN = 3200  # 성능·안정성 이슈는 로그가 길어 1600자로는 대부분 빠진다
AI_AUTHORED = re.compile(r"(authored|written|created|generated|drafted)\s+(with|by)\s+(github\s+)?copilot|on behalf of @", re.I)
ADVISORY = re.compile(r"vulnerability exists in|MSRC details|security/advisories|CVE-\d{4}-\d+", re.I)
TESTPLAN = re.compile(r"^\s*(Testing #\d+|Test plan item)", re.I)
COMMENT = re.compile(r"<!--.*?-->", re.S)
HEADING = re.compile(r"^\s*(?:#{1,4}\s*|\*\*)?(steps? to reproduce|steps|expected(?: behavior| result)?|actual(?: behavior| result)?|summary|description|"
                     r"environment|additional (?:info|context)|workarounds|patches|references|does this issue occur when all extensions are disabled\??)"
                     r"(?:\*\*)?\s*:?\s*$", re.I)


def normalize(body):
    t = COMMENT.sub("", body)
    lines = [ln for ln in t.split("\n") if not HEADING.match(ln)]
    t = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def main(seed=20261201):
    rows = [json.loads(l) for l in open(POOL, encoding="utf-8")]
    rng = random.Random(seed)
    by = {c: [] for c in CLASSES}
    for r in rows:
        if AI_AUTHORED.search(r["body"]) or ADVISORY.search(r["body"]):
            continue
        body = normalize(r["body"])
        if TESTPLAN.search(body):  # 머리글 주석을 걷어낸 뒤의 첫 줄로 판단
            continue
        if not (100 <= len(body) <= MAX_LEN):
            continue
        by[r["cls"]].append({**r, "body_raw": r["body"], "body": body})
    print({c: len(v) for c, v in by.items()})
    picked = []
    for c in CLASSES:
        v = by[c][:]
        rng.shuffle(v)
        picked += v[:PER_CLASS]
    rng.shuffle(picked)
    for i, r in enumerate(picked):
        r["idx"] = i
    with open(OUT, "w", encoding="utf-8") as f:
        for r in picked:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("저장", len(picked), dict(Counter(r["cls"] for r in picked)))
    leak = sum(1 for r in picked if re.search(r"bug_report_template|feature_request_template|Do Not Delete This", r["body"]))
    print("정답 누수 문구가 남은 건:", leak)


if __name__ == "__main__":
    main()
