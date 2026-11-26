"""검증셋 100건의 설계표를 만든다. 정답을 먼저 정하고(분포를 보장), 글은 작성 에이전트가 설계표에 맞춰 쓴다.

사용법: python tools/data_build/v2/validation_spec.py
출력: data/vscode/v2/validation_spec.jsonl (이미 있으면 덮어쓰지 않는다)
"""
import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "vscode" / "v2" / "validation_spec.jsonl"
SEED = 20261127

SYMPTOMS = ["비정상종료", "멈춤", "성능저하", "데이터손실", "표시·안내이상", "작업실패", "다르게동작", "기타"]
DEFECT_ITEMS = ["환경", "재현 절차", "기대 대 실제", "근거 자료"]
FEATURE_ITEMS = ["원하는 동작", "이유·사용 상황", "예시·방식"]
# 점수별 항목 조합(환경, 재현, 기대, 근거). 기대 대 실제는 문장에서 드러나면 충족이라, 없는 조합은 적게 둔다.
DEFECT_PATTERNS = {2: ["1110"] * 7 + ["1111"] * 7 + ["0111"] * 4 + ["1101"] * 3,
                   1: ["1010"] * 6 + ["0011"] * 4 + ["0110"] * 5 + ["1011"] * 4 + ["1100"] * 2 + ["1001"] * 1,
                   0: ["0000"] * 5 + ["0010"] * 8 + ["1000"] * 5 + ["0001"] * 3}
FEATURE_PATTERNS = ["111"] * 6 + ["110"] * 3 + ["101"] * 3 + ["100"] * 3 + ["010"] * 2 + ["011"] * 1
AREAS = ["editor text input", "integrated terminal", "source control and git", "extensions marketplace and install",
         "remote SSH", "WSL", "dev containers", "debugger", "search and replace", "settings and settings sync",
         "chat and agent sessions", "inline suggestions", "Jupyter notebooks", "tasks and build", "test explorer",
         "markdown preview", "keybindings and keyboard layout", "color themes and icons", "window and workbench layout",
         "file explorer", "sign-in and accounts", "update and installation", "language features (hover, go to definition)",
         "webview panels", "profiles", "timeline and local history", "problems panel", "output panel and logs",
         "diff and merge editor", "command palette and quick open", "snippets", "multi-root workspaces", "MCP servers",
         "accessible view", "zoom and display scaling", "startup", "hot exit and backup", "formatting and linting",
         "port forwarding", "voice and dictation"]
OSES = ["Windows", "macOS", "Linux"]


def score(kind, bits):
    n = bits.count("1")
    if kind == "결함":
        return 2 if bits[1] == "1" and n >= 3 else 1 if n >= 2 else 0
    return 2 if bits[0] == "1" and n == 3 else 1 if bits[0] == "1" and n == 2 else 0


def main():
    if OUT.exists():
        print("이미 있다:", OUT)
        return
    rng = random.Random(SEED)
    rows = []
    patterns = [p for lv in (2, 1, 0) for p in DEFECT_PATTERNS[lv]]
    assert len(patterns) == 64 and all(score("결함", p) == lv for lv, ps in DEFECT_PATTERNS.items() for p in ps)
    symptoms = [s for s in SYMPTOMS for _ in range(8)]
    rng.shuffle(patterns)
    for s, p in zip(symptoms, patterns):
        rows.append({"type": "결함", "symptom": s, "bits": p})
    feats = FEATURE_PATTERNS[:]
    rng.shuffle(feats)
    rows += [{"type": "기능 요청", "symptom": "없음", "bits": p} for p in feats]
    rows += [{"type": "질문·도움", "symptom": "없음", "bits": ""} for _ in range(12)]
    rows += [{"type": "판단 불가", "symptom": "없음", "bits": ""} for _ in range(6)]
    for r in rows:
        r["tags"] = []

    def tag(name, pick, n):
        pool = [r for r in rows if pick(r) and not r["tags"]]
        for r in rng.sample(pool, n):
            r["tags"].append(name)

    tag("접근성", lambda r: r["type"] == "결함" and r["symptom"] == "표시·안내이상", 4)
    tag("접근성", lambda r: r["type"] == "결함" and r["symptom"] in ("작업실패", "다르게동작"), 5)
    tag("접근성", lambda r: r["type"] == "기능 요청", 4)
    tag("접근성", lambda r: r["type"] == "질문·도움", 1)
    tag("보안", lambda r: r["type"] == "결함" and r["symptom"] in ("다르게동작", "작업실패", "표시·안내이상", "기타", "데이터손실"), 7)
    tag("보안", lambda r: r["type"] == "기능 요청", 2)
    tag("보안", lambda r: r["type"] == "질문·도움", 1)

    difficulty = ["쉬움"] * 40 + ["보통"] * 35 + ["경계"] * 25
    rng.shuffle(difficulty)
    for r, d in zip(rows, difficulty):
        r["difficulty"] = d

    # 글의 모양. 정답 항목과 모순되지 않는 모양만 준다.
    def assign(shape, n, ok):
        pool = [r for r in rows if "shape" not in r and ok(r)]
        for r in rng.sample(pool, min(n, len(pool))):
            r["shape"] = shape

    thin = lambda r: (r["type"] in ("판단 불가", "질문·도움")) or (r["type"] == "결함" and r["bits"] in ("0000", "0010")) or (r["type"] == "기능 요청" and r["bits"] in ("100", "010"))
    assign("one_line", 10, thin)
    assign("a11y_audit_template", 6, lambda r: "접근성" in r["tags"] and r["type"] == "결함")
    assign("issue_reporter_form", 20, lambda r: r["type"] == "결함" and r["bits"][0] == "1")
    assign("ai_written_report", 8, lambda r: (r["type"] == "결함" and score("결함", r["bits"]) == 2) or (r["type"] == "기능 요청" and r["bits"] == "111"))
    assign("long_detailed", 12, lambda r: r["type"] in ("결함", "기능 요청") and r["bits"].count("1") >= 2)
    assign("non_english", 4, lambda r: r["type"] != "판단 불가")
    assign("casual_frustrated", 12, lambda r: r["type"] != "기능 요청" and r["bits"].count("1") <= 2)
    for r in rows:
        r.setdefault("shape", "plain")

    rng.shuffle(rows)
    areas = (AREAS * 3)[: len(rows)]
    rng.shuffle(areas)
    for n, (r, area) in enumerate(zip(rows, areas), 1):
        items = {}
        names = DEFECT_ITEMS if r["type"] == "결함" else FEATURE_ITEMS if r["type"] == "기능 요청" else []
        for name, bit in zip(names, r.pop("bits")):
            items[name] = bit == "1"
        r.update({"sid": f"V{n:03d}", "area": area, "os_hint": rng.choice(OSES), "items": items})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            order = ["sid", "type", "tags", "symptom", "items", "difficulty", "shape", "area", "os_hint"]
            f.write(json.dumps({k: r[k] for k in order}, ensure_ascii=False) + "\n")

    print("rows", len(rows))
    print("type", dict(Counter(r["type"] for r in rows)))
    print("symptom", dict(Counter(r["symptom"] for r in rows if r["type"] == "결함")))
    print("tags", dict(Counter(t for r in rows for t in r["tags"])))
    for kind, names in (("결함", DEFECT_ITEMS), ("기능 요청", FEATURE_ITEMS)):
        lv = Counter(score(kind, "".join("1" if r["items"][x] else "0" for x in names)) for r in rows if r["type"] == kind)
        print("score", kind, dict(sorted(lv.items())))
        print("item met", kind, {x: sum(r["items"][x] for r in rows if r["type"] == kind) for x in names})
    print("difficulty", dict(Counter(r["difficulty"] for r in rows)))
    print("shape", dict(Counter(r["shape"] for r in rows)))


if __name__ == "__main__":
    main()
