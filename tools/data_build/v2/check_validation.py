"""작성 에이전트의 출력을 합치고 기계 검사를 한다.

사용법: python tools/data_build/v2/check_validation.py <out_*.jsonl이 있는 폴더> [--write]
검사: 설계표와 번호·순서 일치, 빈 글, 제목 중복, 실제 이슈 문장 복사(연속 8단어 일치), 보기 이름 노출.
--write면 data/vscode/v2/validation_draft.jsonl을 쓴다(정답은 설계표에서 가져온다).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "data" / "vscode" / "v2"
LABEL_WORDS = ["비정상종료", "데이터손실", "표시·안내이상", "작업실패", "다르게동작", "성능저하", "판단불가"]


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip()]


def shingles(text, n=8):
    words = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def real_texts():
    files = [ROOT / "data/vscode/pool.jsonl", V2 / "test_candidates.jsonl"]
    files += sorted((ROOT / "results/vscode/design").glob("*/human_items.jsonl"))
    files += sorted((ROOT / "results/vscode/design/symptom_v1/shards").glob("*.jsonl"))
    for f in files:
        if f.exists():
            for r in load(f):
                yield (r.get("title") or r.get("summary") or "") + "\n" + (r.get("body") or "")


def main(folder, write):
    spec = load(V2 / "validation_spec.jsonl")
    written = {}
    for k in range(1, 5):
        for r in load(Path(folder) / f"out_{k}.jsonl"):
            written[r["sid"]] = r
    problems = []
    missing = [s["sid"] for s in spec if s["sid"] not in written]
    if missing or len(written) != len(spec):
        problems.append(("missing_or_extra", missing, len(written)))
    real = set()
    for text in real_texts():
        real |= shingles(text)
    titles = {}
    rows = []
    for s in spec:
        w = written.get(s["sid"])
        if not w:
            continue
        text = w["title"] + "\n" + w["body"]
        if not w["title"].strip() or not w["body"].strip():
            problems.append(("empty", s["sid"]))
        key = w["title"].strip().lower()
        if key in titles:
            problems.append(("duplicate_title", s["sid"], titles[key]))
        titles[key] = s["sid"]
        copied = [x for x in shingles(text) & real if not re.search(r"steps to reproduce|type bug|system info|vs code version", x)]
        if copied:
            problems.append(("copied_8gram", s["sid"], len(copied), sorted(copied)[:2]))
        hit = [x for x in LABEL_WORDS if x in text]
        if hit:
            problems.append(("label_word", s["sid"], hit))
        rows.append({"id": s["sid"], "title": w["title"], "body": w["body"],
                     "labels": {k: s[k] for k in ("type", "tags", "symptom", "items")},
                     "difficulty": s["difficulty"], "shape": s["shape"], "area": s["area"], "boundary": w.get("boundary", ""),
                     "label_basis": w.get("label_basis", ""), "synthetic": True, "writer": "claude-sonnet subagent"})
    sys.stdout.reconfigure(encoding="utf-8")
    print("rows", len(rows), "real shingles", len(real))
    for p in problems:
        print(p)
    print("problems", len(problems))
    lens = sorted(len(r["body"]) for r in rows)
    print("body chars min/median/max", lens[0], lens[len(lens) // 2], lens[-1])
    if write:
        with open(V2 / "validation_draft.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("written", V2 / "validation_draft.jsonl")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
