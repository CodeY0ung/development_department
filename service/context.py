"""컨텍스트 엔지니어링: 무엇을 넣을지(선별), 어디에 둘지(배치), 호출 사이에 무엇을 들고 갈지(상태).

선별: 이슈 글에서 양식 잔재(HTML 주석, 이미지, 빈 머리글)를 걷고 길이 예산 안으로 줄인다.
      자를 때는 앞(제목·본문 시작)과 뒤(결론·최근 서술)를 남기고, 가운데에서는 버전·OS·오류처럼 판단에 쓰이는 줄만 건진다.
배치: 유저 프롬프트는 긴 자료(이슈) -> 보조 내용(1단계 분석, 도구 결과) -> 짧은 지시 순서다.
      바뀌는 내용은 전부 유저 프롬프트에 두고, 시스템 프롬프트는 건드리지 않아 prefix cache가 유지된다.
      도구 결과 같은 누적 내용은 뒤에만 덧붙이는(append-only) 순서로 둬서 앞부분이 호출마다 같게 한다.
상태: 파이프라인이 TriageState 하나를 들고 단계마다 채운다(pipeline.py).
"""
import json
import re

MAX_CHARS = 3200      # 이슈 본문 길이 예산 (골든셋 상한과 같다)
HEAD_RATIO = 0.65
KEEP_LINES = 12       # 잘린 가운데에서 건질 핵심 줄 수
SNIPPET_CHARS = 280   # 도구 결과의 이슈 요약 길이

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_DATA_URI = re.compile(r"data:[a-z/+.-]+;base64,[A-Za-z0-9+/=]+")
_KEY_LINE = re.compile(r"(version|vscode|vs code|os\b|windows|macos|linux|ubuntu|error|exception|fail|crash|expected|actual|steps|reproduce|\d+\.\d+\.\d+)", re.I)


def clean(text: str, max_chars: int = MAX_CHARS) -> str:
    """양식 잔재를 걷고 max_chars 안으로 줄인다. 이미 정리된 글에는 영향이 없다(멱등)."""
    t = _DATA_URI.sub("", _IMAGE.sub("", _COMMENT.sub("", text)))
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    if len(t) <= max_chars:
        return t
    if max_chars < 800:  # 예산이 작으면 생략 표시 없이 앞부분만 자른다
        return " ".join(t.split())[:max_chars]
    head_n = int(max_chars * HEAD_RATIO)
    tail_n = max_chars - head_n - 200
    head, tail, mid = t[:head_n], t[-tail_n:], t[head_n:-tail_n]
    picked = [ln.strip() for ln in mid.splitlines() if _KEY_LINE.search(ln)][:KEEP_LINES]
    keep = "\n".join(x[:160] for x in picked)
    return f"{head}\n[... {len(mid)}자 생략, 핵심 줄만 남김 ...]\n{keep}\n[... 이어서 ...]\n{tail}"


def _safe(text: str, *tags: str) -> str:
    for tg in tags:
        text = text.replace(f"<{tg}>", "").replace(f"</{tg}>", "")
    return text


def render_user(issue_text: str, analysis: str | None = None, extras: list[tuple[str, str]] | None = None,
                reminder: str = "위 이슈에 대해 submit 도구로 결과를 제출하라.", pre: list[tuple[str, str]] | None = None) -> str:
    """유저 프롬프트: (pre: 이슈 앞에 둘 블록, 예: 유사 예시) -> 긴 자료(이슈) -> 보조 내용 -> 짧은 지시(맨 끝). 이슈 속 태그는 걷어 인젝션을 막는다."""
    parts = [f"<{tag}>\n{body}\n</{tag}>" for tag, body in pre or []]
    parts.append(f"<issue>\n{_safe(clean(issue_text), 'issue', 'analysis')}\n</issue>")
    if analysis:
        parts.append(f"<analysis>\n{_safe(analysis, 'analysis')}\n</analysis>")
    for tag, body in extras or []:
        parts.append(f"<{tag}>\n{body}\n</{tag}>")
    parts.append(reminder)
    return "\n\n".join(parts)


def tool_result_block(name: str, args: dict, result) -> str:
    """도구 결과 한 건을 누적 기록용 문자열로. 길이를 줄여서 넣는다."""
    body = json.dumps(result, ensure_ascii=False)
    if len(body) > 2400:
        body = body[:2400] + "…(생략)"
    return f'<tool_result name="{name}" args={json.dumps(args, ensure_ascii=False)}>\n{body}\n</tool_result>'
