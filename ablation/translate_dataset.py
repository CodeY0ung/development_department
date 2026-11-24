"""실데이터(Bugzilla 250건)를 한국어로 번역한다. 번역은 llm_config의 Haiku로 호출한다.

- 코드, 로그, 에러 문구, URL, 파일 경로, 식별자, 설정 키는 번역하지 않고 그대로 둔다.
- 이미 번역된 항목은 건너뛴다(중단 후 재실행 가능).

실행: python ablation/translate_dataset.py
출력: ablation/data_raw/bugzilla_eval_250_ko.jsonl (id, summary_ko, body_ko)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from common import parallel, text_call  # noqa: E402

SRC = os.path.join(HERE, "data_raw", "bugzilla_eval_all.jsonl")
DST = os.path.join(HERE, "data_raw", "bugzilla_eval_all_ko.jsonl")
OLD_DST = os.path.join(HERE, "data_raw", "bugzilla_eval_250_ko.jsonl")  # 앞 250건의 기존 번역

SYSTEM = """너는 소프트웨어 버그 리포트를 영어에서 한국어로 번역하는 번역가다.

규칙:
- 입력 전체를 자연스러운 한국어로 번역한다. 요약하거나 덧붙이지 않는다.
- 아래는 번역하지 않고 원문 그대로 둔다: 코드, 로그, 에러 메시지, 스택트레이스, URL, 파일 경로, 함수·변수·식별자,
  about:config 설정 이름, 버전 번호, 제품·기능 이름(예: Firefox, Nightly, Thunderbird), 마크다운 서식(**, ```, 번호 목록).
- "Steps to reproduce"는 "재현 단계", "Expected result"는 "기대 결과", "Actual result"는 "실제 결과"로 번역한다.
- 첨부 파일 줄("Created attachment ...")은 "첨부 파일: ..." 형태로 번역한다.
- 번역문만 출력한다. 설명, 머리말, 따옴표를 붙이지 않는다."""


STRICT_SYSTEM = SYSTEM + """

추가 규칙(반드시 지킨다):
- 같은 내용을 두 번 쓰지 않는다. 입력의 분량과 순서를 그대로 유지한다.
- 입력의 끝까지 빠짐없이 번역한다. 끝부분 문장도 영어로 남기지 않는다.
- 입력에 있는 코드 펜스(```)의 개수와 위치를 그대로 유지하고, 새로 추가하지 않는다."""

HANGUL = re.compile(r"[가-힣]")
FENCE = re.compile(r"```.*?```", re.S)
ENG_LINE = re.compile(r"^(?:[A-Za-z][A-Za-z'\-]*[ ,.]+){6,}")


def quality_issues(src: str, out: str) -> list:
    """번역 결과의 이상 징후. 비어 있으면 통과."""
    issues = []
    ratio = len(out) / max(1, len(src))
    if len(src) > 150 and ratio > 1.5:
        issues.append(f"너무 김 {ratio:.2f}")
    if len(src) > 150 and ratio < 0.4:
        issues.append(f"너무 짧음 {ratio:.2f}")
    if src.count("```") != out.count("```"):
        issues.append("코드 펜스 수 불일치")
    if META.search(out) and not META.search(src):
        issues.append("메타 문장")
    # 코드 블록 밖에서 번역되지 않은 영어 문장 줄
    prose = FENCE.sub("", out)
    eng = [l for l in prose.splitlines() if ENG_LINE.match(l.strip().lstrip("*-# ")) and not HANGUL.search(l)]
    src_prose = FENCE.sub("", src)
    src_eng = [l for l in src_prose.splitlines() if ENG_LINE.match(l.strip().lstrip("*-# "))]
    if len(eng) >= 2 and len(eng) >= 0.5 * max(1, len(src_eng)):
        issues.append(f"영어 문장 {len(eng)}줄 미번역")
    return issues


META = re.compile(r"(?i)hmm|I need to translate|here is the translation|here's the translation|번역하면 다음과|번역해 보겠|번역문은|\(Note:")


def title_issues(src: str, out: str) -> list:
    """제목 번역 검사: 한 줄이어야 하고, 메타 문장이 없어야 하며, 번역되어 있어야 한다."""
    issues = []
    if len(out.strip().splitlines()) > 1:
        issues.append("여러 줄")
    if META.search(out):
        issues.append("메타 문장")
    if len(out) > 2.5 * max(20, len(src)):
        issues.append("너무 김")
    if len(re.findall(r"[A-Za-z]{3,}", src)) >= 4 and not HANGUL.search(out):
        issues.append("미번역")
    return issues


TITLE_SYSTEM = """너는 버그 리포트 제목을 영어에서 한국어로 번역한다.
- 제목 한 줄만 출력한다. 설명, 머리말, 따옴표, 줄바꿈, 괄호 메모를 붙이지 않는다.
- 코드, 식별자, 설정 이름, URL, 제품 이름(Firefox, Thunderbird 등)은 번역하지 않는다."""


def translate_title(text: str, attempts: int = 3) -> str:
    best, best_n = None, 99
    for n in range(attempts):
        out = translate(text, SYSTEM if n == 0 else TITLE_SYSTEM)
        issues = title_issues(text, out)
        if not issues:
            return out
        if len(issues) < best_n:
            best, best_n = out, len(issues)
    return best


def translate(text: str, system: str = SYSTEM) -> str:
    out, _in, _out, _lat = text_call(system, text, max_tokens=3000)
    return out.strip()


def translate_checked(text: str, attempts: int = 3):
    """검사를 통과할 때까지 재시도한다. 끝까지 실패하면 가장 문제가 적은 결과를 돌려준다."""
    best, best_issues = None, None
    for n in range(attempts):
        out = translate(text, SYSTEM if n == 0 else STRICT_SYSTEM)
        issues = quality_issues(text, out)
        if not issues:
            return out, []
        if best is None or len(issues) < len(best_issues):
            best, best_issues = out, issues
    return best, best_issues


def one(row: dict) -> dict:
    try:
        summary_ko = translate_title(row["summary"])
        body_ko, issues = translate_checked(row["body"])
        res = {"id": row["id"], "summary_ko": summary_ko, "body_ko": body_ko}
        if issues:
            res["needs_review"] = issues
        return res
    except Exception as e:
        return {"id": row["id"], "error": f"{type(e).__name__}: {e}"}


def main() -> None:
    rows = [json.loads(l) for l in open(SRC, encoding="utf-8")]
    done = {}
    for path in (OLD_DST, DST):  # 기존 번역을 먼저 불러온 뒤 새 파일로 덮어쓴다
        if not os.path.exists(path):
            continue
        for l in open(path, encoding="utf-8"):
            r = json.loads(l)
            if "error" not in r:
                done[r["id"]] = r
    src_by_id = {r["id"]: r for r in rows}
    # 기존 결과 중 검사에 걸리는 항목은 다시 번역한다
    redo = [i for i, r in done.items()
            if quality_issues(src_by_id[i]["body"], r["body_ko"]) or title_issues(src_by_id[i]["summary"], r["summary_ko"])]
    for i in redo:
        done.pop(i)
    todo = [r for r in rows if r["id"] not in done]
    print(f"전체 {len(rows)}건, 번역 필요 {len(todo)}건 (이전 결과 중 재번역 {len(redo)}건)", flush=True)
    for r in parallel(one, todo):
        if "error" not in r:
            done[r["id"]] = r
        else:
            print("실패:", r, flush=True)
    with open(DST, "w", encoding="utf-8") as f:
        for r in rows:
            if r["id"] in done:
                f.write(json.dumps(done[r["id"]], ensure_ascii=False) + chr(10))
    review = [i for i, r in done.items() if r.get("needs_review")]
    print(f"저장 완료: {len(done)}/{len(rows)}건 | 검토 필요 표시 {len(review)}건 -> {DST}", flush=True)


if __name__ == "__main__":
    main()
