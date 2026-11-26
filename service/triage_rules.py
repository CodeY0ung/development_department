"""새 판정 기준(분류 v3, 증상 v5, 점수 v3)의 실행기. 서비스와 평가가 같은 함수를 쓴다.

흐름: 분류 -> 코드가 유형을 보고 갈라 부른다.
  결함      : 증상 + 결함 항목 (두 호출은 서로의 결과를 쓰지 않으므로 함께 실행한다)
  기능 요청 : 기능 요청 항목
  그 밖     : 추가 호출 없음
앞 단계의 모델 출력은 다음 프롬프트에 글로 넣지 않는다. 분류 결과는 어느 프롬프트를 부를지 고르는 데만 쓴다.

컨텍스트 배치 (prefix cache):
  고정: JSON Schema(도구 정의) + 시스템 프롬프트. 과제마다 하나이고 호출 사이에 한 글자도 바뀌지 않는다.
  가변: 유저 프롬프트. 글(제목, 본문)이 앞, 늘 같은 짧은 지시가 맨 끝이다. 날짜, 문의 번호 같은 값은 넣지 않는다.
점수와 성능·안정성 태그는 모델이 아니라 코드가 만든다.
"""
import importlib.util
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from llm_config import LLMResult, get_client

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts" / "rules"
TASKS = ("classify", "symptom", "score_defect", "score_feature")
# 과제마다 버전을 따로 올린다(prompts/rules/{과제}_{버전}.py). 여기 적힌 조합이 서비스가 쓰는 조합이다.
CURRENT = {"classify": "v1", "symptom": "v0", "score_defect": "v1", "score_feature": "v1"}
REMINDER = "위 글을 시스템 프롬프트의 기준대로 판정해 submit 도구로 제출하라."
# 본문 길이의 안전 상한. 평가 데이터의 본문은 6,000자 이하라 잘리지 않는다. 정답을 단 쪽이 본 글을 모델도 그대로 봐야 한다.
MAX_BODY_CHARS = 12000

ITEM_NAMES = {
    "score_defect": {"environment": "환경", "repro_steps": "재현 절차", "expected_vs_actual": "기대 대 실제", "supporting_material": "근거 자료"},
    "score_feature": {"desired_behavior": "원하는 동작", "reason_or_use_case": "이유·사용 상황", "example_or_proposal": "예시·방식"},
}
SCORE_TASK = {"결함": "score_defect", "기능 요청": "score_feature"}
SOLO_SYMPTOMS = ("기타", "판단불가")
STABILITY_SYMPTOMS = {"비정상종료", "멈춤", "성능저하"}


@dataclass(frozen=True)
class Prompt:
    task: str
    system: str
    schema: dict


@lru_cache(maxsize=None)
def load(task: str, version: str | None = None) -> Prompt:
    """version을 생략하면 CURRENT의 버전."""
    version = version or CURRENT[task]
    path = PROMPT_DIR / f"{task}_{version}.py"
    spec = importlib.util.spec_from_file_location(f"prompts_rules_{task}_{version}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return Prompt(task, module.SYSTEM, module.SCHEMA)


# ---------------------------------------------------------------- 입력

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_DETAILS = re.compile(r"<details>.*?</details>", re.S)
_SUMMARY = re.compile(r"<summary>(.*?)</summary>", re.S)
_AUTO = re.compile(r"System Info|Extensions|A/B Experiments|Process Info|Workspace Info", re.I)
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>")
_DATA_URI = re.compile(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+")
_ISSUE_TAG = re.compile(r"</?issue>", re.I)


def _auto_section(match: re.Match) -> str:
    block = match.group(0)
    found = _SUMMARY.search(block)
    name = re.sub(r"<[^>]+>", "", found.group(1)).strip() if found else ""
    if _AUTO.search(name) or (not name and _AUTO.search(block[:200])):
        return f"[신고 도구가 자동으로 붙인 접힌 영역: {name or '정보'}]"
    return block


def prepare_body(body: str, max_chars: int = MAX_BODY_CHARS) -> str:
    """평가 데이터를 수집할 때와 같은 처리(tools/data_build/v2/collect_test.py의 clean). 이미 처리한 글은 바뀌지 않는다.

    첨부는 지우지 않고 표시로 남긴다(근거 자료 판정에 필요). 상한을 넘는 글만 앞과 뒤를 남기고 가운데를 생략한다.
    """
    t = _COMMENT.sub("", body or "")
    t = _DETAILS.sub(_auto_section, t)
    t = _IMAGE.sub("[이미지 첨부]", t)
    t = _DATA_URI.sub("[첨부 데이터]", t)
    t = re.sub(r"\n\s*\n\s*\n+", "\n\n", t.replace("\r", "")).strip()
    if len(t) > max_chars:
        head = int(max_chars * 0.7)
        tail = max_chars - head
        t = f"{t[:head]}\n[... 길어서 가운데 {len(t) - max_chars}자를 생략함 ...]\n{t[-tail:]}"
    return t


def render_user(title: str, body: str) -> str:
    """가변 내용만 담는다: 글(긴 자료)이 앞, 짧은 지시가 맨 끝. 글 속의 issue 태그는 걷어 경계를 지킨다."""
    safe_title = _ISSUE_TAG.sub("", " ".join((title or "").split()))
    safe_body = _ISSUE_TAG.sub("", prepare_body(body)) or "(본문 없음)"
    return f"<issue>\n<title>{safe_title}</title>\n<body>\n{safe_body}\n</body>\n</issue>\n\n{REMINDER}"


# ---------------------------------------------------------------- 결과 정리 (코드가 맡는 규칙)

def normalize_symptoms(labels: list[str]) -> list[str]:
    """중복을 없앤다. 기타·판단불가는 혼자만 쓰므로, 다른 증상이 함께 있으면 뺀다."""
    unique = list(dict.fromkeys(labels))
    concrete = [s for s in unique if s not in SOLO_SYMPTOMS]
    return concrete or unique[:1]


def compute_score(issue_type: str, items: dict[str, bool]) -> int | None:
    """항목(한글 이름 -> 충족)에서 점수를 계산한다. 질문·도움과 판단 불가는 점수가 없다(None)."""
    met = sum(items.values())
    if issue_type == "결함":
        return 2 if items["재현 절차"] and met >= 3 else 1 if met >= 2 else 0
    if issue_type == "기능 요청":
        return 2 if items["원하는 동작"] and met == 3 else 1 if items["원하는 동작"] and met == 2 else 0
    return None


def tags_of(issue_type: str, accessibility: bool, security: bool, symptoms: list[str]) -> list[str]:
    tags = [name for name, on in (("접근성", accessibility), ("보안", security)) if on]
    if issue_type == "결함" and STABILITY_SYMPTOMS & set(symptoms):
        tags.append("성능·안정성")
    return tags


def parse_items(task: str, data: dict) -> dict[str, bool]:
    return {korean: bool(data[key]["met"]) for key, korean in ITEM_NAMES[task].items()}


# ---------------------------------------------------------------- 호출

def call(task: str, title: str, body: str, client=None, version: str | None = None, model: str | None = None) -> LLMResult:
    """과제 하나를 호출한다. 평가는 과제를 따로 부르고(정답 유형으로 갈라서), 서비스는 triage()를 쓴다."""
    prompt = load(task, version)
    return (client or get_client()).call(prompt.system, render_user(title, body), schema=prompt.schema, task=task, model=model)


def triage(title: str, body: str, client=None, versions: dict[str, str] | None = None, model: str | None = None) -> dict:
    """글 하나의 전체 처리. calls에는 과제별 LLMResult(토큰, 캐시, 시간)를 남긴다."""
    client = client or get_client()
    versions = {**CURRENT, **(versions or {})}
    run = lambda task: call(task, title, body, client, versions[task], model)  # noqa: E731
    calls = {"classify": run("classify")}
    cls = calls["classify"].data
    issue_type = cls["type"]
    second = [t for t in (("symptom",) if issue_type == "결함" else ()) + (SCORE_TASK.get(issue_type),) if t]
    if second:
        with ThreadPoolExecutor(max_workers=len(second)) as pool:
            calls.update(zip(second, pool.map(run, second)))
    symptoms = normalize_symptoms([s["label"] for s in calls["symptom"].data["symptoms"]]) if "symptom" in calls else []
    score_task = SCORE_TASK.get(issue_type)
    items = parse_items(score_task, calls[score_task].data) if score_task else {}
    return {"type": issue_type, "tags": tags_of(issue_type, cls["accessibility"], cls["security"], symptoms),
            "symptoms": symptoms, "items": items, "score": compute_score(issue_type, items),
            "missing": [name for name, met in items.items() if not met], "calls": calls, "versions": {t: versions[t] for t in calls}}
