"""평가셋 검수용 한글 퀴즈를 만든다.

사용법: python tools/data_build/v2/build_review_quiz.py
입력: data/vscode/v2/test_draft_v3.jsonl, data/vscode/v2/test_ko.jsonl
출력: data/vscode/v2/review/quiz.html
가린 20문제(blind20)는 초안, 근거, 애매 표시를 파일에 아예 넣지 않는다. hint(수집 묶음)와 GitHub 라벨도 넣지 않는다.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V2 = ROOT / "data" / "vscode" / "v2"
DESIGN = ROOT / "results" / "vscode" / "design"
GUIDES = [("분류 지침", DESIGN / "classification_v3/guide_classification_v3.md"),
          ("증상 지침 (멀티 라벨 규칙)", DESIGN / "symptom_v5/guide_symptom_v5.md"),
          ("점수 지침", DESIGN / "score_v3/guide_score_v3.md")]
TYPES = [("결함", "VS Code·확장의 기능이 이미 되어야 하는데 안 되거나 잘못됐다고 보고"),
         ("기능 요청", "새로 지원, 추가, 변경해 달라고 청함"),
         ("질문·도움", "사용법 질문, 또는 안 되는 대상이 내 코드·과제·외부 서비스·PC 설정"),
         ("판단 불가", "무엇이 안 되는지도, 무엇을 원하는지도 알 수 없음")]
TAGS = [("접근성", "보조 기술·키보드·시청각 제약 사용자가 쓰지 못하거나 어려워지는 문제나 요청"),
        ("보안", "권한·승인 우회, 비밀 정보 노출, 허용 안 한 실행·접근의 위험. AI는 장치를 무시했다고 말할 때만. 애매하면 붙임")]
SCORE_ITEMS = {
    "결함": [("환경", "버전과 OS가 둘 다 (OS는 글만 보고 알 수 있으면 인정, 숫자만은 아님)"),
           ("재현 절차", "문제를 만들려고 따라 해야 하는 행동이 두 단계 이상. 업데이트·설치 같은 지난 일은 안 셈"),
           ("기대 대 실제", "기대한 동작을 글에 직접 적음(should, 전에는 됐다, X 대신 Y 등). 짐작만 되면 없음"),
           ("근거 자료", "오류 문구·로그·코드·재현 저장소·첨부. 자동 시스템 정보·확장 목록은 아님")],
    "기능 요청": [("원하는 동작", "무엇이 어떻게 되기를 바라는지 구체적"),
              ("이유·사용 상황", "왜 필요한지, 어떤 상황에서 불편한지"),
              ("예시·방식", "화면, 설정, API, 사용 흐름의 예시나 제안 방식")],
}


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip()]


def named(pairs):
    return [{"name": n, "def": d} for n, d in pairs]


def evidence_pairs(ev):
    out = []
    if ev.get("main"):
        out.append(["유형의 근거", ev["main"]])
    out += [[f"증상 '{k}'의 근거", v] for k, v in (ev.get("symptoms") or {}).items() if v]
    out += [[f"태그 '{k}'의 근거", v] for k, v in (ev.get("tags") or {}).items() if v]
    if ev.get("expected"):
        out.append(["기대를 적은 문장", ev["expected"]])
    if ev.get("repro"):
        out.append(["재현 절차로 본 부분", ev["repro"]])
    return out


def main():
    rows = sorted(load(V2 / "test_draft_v3.jsonl"), key=lambda r: r["order"])
    ko = {r["id"]: r for r in load(V2 / "test_ko.jsonl")}
    symptom_guide = GUIDES[1][1].read_text(encoding="utf-8")
    table = re.findall(r"^\| (?!값 \||---)(\S+) \| ([^|]+) \|", symptom_guide, re.M)
    symptoms = [(n, d.strip().replace("**", "")) for n, d in table]
    items = []
    for r in rows:
        k = ko[r["id"]]
        item = {"id": r["id"], "order": r["order"], "blind": bool(r["blind20"]), "url": r["url"], "title": r["title"], "body": r["body"],
                "title_ko": k["title_ko"], "body_ko": k["body_ko"], "cut": bool(k.get("cut"))}
        if not r["blind20"]:
            item.update({"draft": r["draft"], "why": r.get("why", ""), "unsure": r.get("unsure", []),
                         "evidence": evidence_pairs(r.get("evidence", {}))})
        items.append(item)
    assert len(items) == 100 and sum(i["blind"] for i in items) == 20
    assert all("draft" not in i for i in items if i["blind"])
    payload = {"items": items, "types": named(TYPES), "tags": named(TAGS), "symptoms": named(symptoms),
               "scoreItems": {k: named(v) for k, v in SCORE_ITEMS.items()},
               "guides": [{"name": n, "text": p.read_text(encoding="utf-8")} for n, p in GUIDES]}
    data = json.dumps(payload, ensure_ascii=False).replace("<", chr(92) + "u003c")  # 본문의 태그가 script를 끊지 않게
    page = (HERE / "review_quiz_template.html").read_text(encoding="utf-8").replace("__DATA__", data)
    out = V2 / "review" / "quiz.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print("items", len(items), "blind", sum(i["blind"] for i in items), "symptom options", len(symptoms), "->", out)


if __name__ == "__main__":
    main()
