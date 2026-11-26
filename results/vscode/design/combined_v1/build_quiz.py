"""통합 확인 퀴즈(분류·증상·점수)를 만든다. 사용법: python build_quiz.py"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parent
GUIDES = [("분류 지침", DESIGN / "classification_v1/guide_classification_v1.md"),
          ("증상 지침 (겹칠 때의 규칙)", DESIGN / "symptom_v3/guide_symptom_v3.md"),
          ("점수 지침", DESIGN / "score_v1/guide_score_v1.md")]
TYPES = [("결함", "VS Code에서 이미 되어야 할 기능·설정이 안 되거나 잘못됐다고 보고한다"),
         ("기능 요청", "새로 지원, 추가, 변경해 달라고 청한다"),
         ("질문·도움", "사용법, 자기 코드, 과제, PC 환경의 도움을 청하고, VS Code가 잘못됐다는 내용이 없다"),
         ("판단 불가", "무엇이 안 되는지도, 무엇을 원하는지도 알 수 없다(제목이 구체적이면 제목으로 정한다)")]
TAGS = [("접근성", "키보드·화면 낭독기 등 보조 기술, 시각·청각 제약이 있는 사용자가 쓰지 못하거나 어려워지는 문제나 요청"),
        ("보안", "권한·신뢰 확인의 우회, 비밀 정보 노출, 허용하지 않은 코드 실행·접근의 위험. 단순 로그인 실패나 잦은 확인창은 제외")]
SCORE_ITEMS = {
    "결함": [("환경", "VS Code(또는 문제가 난 확장)의 구체적 버전과 OS 이름이 둘 다 있다"),
           ("재현 절차", "문제를 일으키는 행동이 순서대로 두 단계 이상 적혀 있다(번호 없어도 됨)"),
           ("기대 대 실제", "실제 일과 기대한 동작의 대비가 드러난다. '안 된다'만은 아님"),
           ("근거 자료", "오류 문구·코드, 로그, 코드 조각, 재현 저장소, 또는 스크린샷·영상·로그 첨부. 자동으로 붙은 시스템 정보·확장 목록은 아님")],
    "기능 요청": [("원하는 동작", "무엇이 어떻게 되기를 바라는지 구체적이다"),
              ("이유·사용 상황", "왜 필요한지, 어떤 상황에서 불편한지 적혀 있다"),
              ("예시·방식", "화면, 설정, API, 사용 흐름 같은 예시나 제안 방식이 있다")],
}


def named(pairs):
    return [{"name": n, "def": d} for n, d in pairs]


def main() -> None:
    items = [json.loads(line) for line in open(HERE / "human_items.jsonl", encoding="utf-8")]
    ko = json.loads((HERE / "human_items_ko.json").read_text(encoding="utf-8"))
    symptom_guide = (DESIGN / "symptom_v3/guide_symptom_v3.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (?!값 \||---)(\S+) \| ([^|]+) \|", symptom_guide, re.M)
    symptoms = [(n, d.strip().replace("**", "")) for n, d in rows if n != "없음"]  # 없음은 유형이 결함이 아닐 때 코드가 채운다
    shown = [{"id": r["id"], "url": r["url"], "title": r["title"], "body": r["body"], "title_ko": ko[str(r["id"])]["t"],
              "body_ko": ko[str(r["id"])]["b"], "cut": ko[str(r["id"])]["cut"]} for r in items]  # GitHub 라벨과 묶음 이름은 넣지 않는다
    payload = {"items": shown, "types": named(TYPES), "tags": named(TAGS), "symptoms": named(symptoms),
               "scoreItems": {k: named(v) for k, v in SCORE_ITEMS.items()},
               "guides": [{"name": n, "text": p.read_text(encoding="utf-8")} for n, p in GUIDES]}
    data = json.dumps(payload, ensure_ascii=False).replace("<", chr(92) + "u003c")  # 본문의 태그가 script를 끊지 않게
    page = (HERE / "quiz_template.html").read_text(encoding="utf-8").replace("__DATA__", data)
    (HERE / "quiz.html").write_text(page, encoding="utf-8")
    print("items", len(shown), "symptom options", len(symptoms))


if __name__ == "__main__":
    main()
