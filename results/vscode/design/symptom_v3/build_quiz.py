"""v3 재확인 10문제 퀴즈를 만든다. 화면 틀은 symptom_v2/sheet_template.html을 같이 쓴다."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "symptom_v2" / "sheet_template.html"


def main() -> None:
    items = [json.loads(line) for line in open(HERE / "human_items.jsonl", encoding="utf-8")]
    ko = json.loads((HERE / "human_items_ko.json").read_text(encoding="utf-8"))
    guide = (HERE / "guide_symptom_v3.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (?!값 \||---)(\S+) \| ([^|]+) \|", guide, re.M)
    options = [{"name": n, "def": d.strip().replace("**", "")} for n, d in rows]
    shown = [{"id": r["id"], "url": r["url"], "title": r["title"], "body": r["body"], "title_ko": ko[str(r["id"])]["t"],
              "body_ko": ko[str(r["id"])]["b"], "cut": ko[str(r["id"])]["cut"]} for r in items]  # 뽑은 묶음 이름은 화면에 넣지 않는다
    data = json.dumps({"items": shown, "options": options, "guide": guide}, ensure_ascii=False)
    data = data.replace("<", chr(92) + "u003c")  # 본문의 태그가 script를 끊지 않게
    page = TEMPLATE.read_text(encoding="utf-8")
    for old, new in (("'symptom-sheet-v2'", "'symptom-quiz-v3-10'"), ("human_labels.jsonl", "human_labels_v3_10.jsonl")):
        assert old in page, old
        page = page.replace(old, new)
    (HERE / "quiz10.html").write_text(page.replace("__DATA__", data), encoding="utf-8")
    print("items", len(shown), "options", len(options))


if __name__ == "__main__":
    main()
