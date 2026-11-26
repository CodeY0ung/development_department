"""Function calling 도구 3개(모두 읽기 전용). 모델은 도구 이름과 인자만 고르고, 실행은 코드가 한다.

search_known_issues  검색어로 해결된 알려진 이슈를 찾는다
get_issue            이슈 번호로 본문 일부를 가져온다
request_missing_info 점수에서 빠진 정보 항목에 대한 제보자용 질문 문장을 만든다
도구 결과는 데이터로만 취급한다(이슈 본문 속 지시문은 따르지 않는다. 에이전트 시스템 프롬프트에 규칙이 있다).
"""
from service import context, store

MAX_SEARCH_LIMIT = 5
MISSING_FIELDS = ["os", "version", "steps", "expected", "timing", "error"]

QUESTIONS = {
    "os": "사용 중인 운영체제와 버전(예: Windows 11, macOS 14.5, Ubuntu 22.04)을 알려 주세요.",
    "version": "VS Code 버전(도움말 > 정보에서 확인)과 Stable/Insiders 구분을 알려 주세요.",
    "steps": "문제가 생기기까지의 조작 순서를 단계별로 알려 주세요.",
    "expected": "원래 기대한 동작과 실제로 일어난 동작을 각각 알려 주세요.",
    "timing": "언제부터(어느 버전·업데이트 이후), 얼마나 자주 발생하는지 알려 주세요.",
    "error": "화면에 나온 오류 문구나 개발자 도구·출력 창의 로그를 붙여 주세요.",
}

TOOL_DOCS = """- search_known_issues(query, limit): 검색어(영어 핵심 단어 3~8개 권장)로 해결된 알려진 이슈를 찾는다. limit 최대 5.
- get_issue(number): 이슈 번호로 제목과 본문 일부를 가져온다. 검색 결과로 이미 본 번호만 쓴다.
- request_missing_info(fields): 제보자에게 물어볼 질문 문장을 만든다. fields는 os, version, steps, expected, timing, error 중에서 고른다."""


def search_known_issues(query: str, limit: int = 3, exclude: int | None = None) -> dict:
    limit = max(1, min(int(limit or 3), MAX_SEARCH_LIMIT))
    hits = store.search_known_issues(str(query), k=limit, exclude=exclude)
    return {"count": len(hits), "issues": [
        {"number": h["number"], "title": h["title"], "score": h["score"],
         "snippet": context.clean(h["body"], context.SNIPPET_CHARS), "url": h["url"]} for h in hits]}


def get_issue(number: int) -> dict:
    row = store.get_issue(int(number))
    if not row:
        return {"error": f"알려진 이슈에 #{number}가 없습니다."}
    return {"number": row["number"], "title": row["title"], "labels": row["labels"],
            "body": context.clean(row["body"], 1200), "url": row["url"]}


def request_missing_info(fields: list) -> dict:
    fs = [f for f in (fields or []) if f in QUESTIONS]
    return {"questions": [QUESTIONS[f] for f in fs]}


REGISTRY = {"search_known_issues": search_known_issues, "get_issue": get_issue, "request_missing_info": request_missing_info}
ACTIONS = list(REGISTRY) + ["final"]


def execute(name: str, args: dict, exclude: int | None = None) -> dict:
    """도구를 실행한다. 이름이 없거나 인자가 잘못되면 오류 내용을 결과로 돌려줘 모델이 고칠 수 있게 한다."""
    fn = REGISTRY.get(name)
    if fn is None:
        return {"error": f"알 수 없는 도구: {name}"}
    try:
        if name == "search_known_issues":
            return fn(args.get("query", ""), args.get("limit", 3), exclude=exclude)
        if name == "get_issue":
            return fn(args["number"])
        return fn(args.get("fields", []))
    except (KeyError, TypeError, ValueError) as e:
        return {"error": f"인자 오류: {type(e).__name__}: {e}"}
