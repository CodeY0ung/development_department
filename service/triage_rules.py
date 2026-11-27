"""새 판정 기준(분류 v3, 증상 v5, 점수 v3)의 실행기. 서비스와 평가가 같은 함수를 쓴다.

흐름: 분류 -> 코드가 유형을 보고 갈라 부른다.
  결함      : 증상 + 결함 항목 (지금 쓰는 조합에서는 결함 항목이 증상 출력을 받지 않아 함께 부른다)
  기능 요청 : 기능 요청 항목
  그 밖     : 추가 호출 없음
체이닝: 프롬프트 파일이 UPSTREAM을 선언한 과제는 그 앞 단계의 모델 출력(JSON)을 유저 프롬프트의 글 뒤에 받는다.
UPSTREAM이 없는 버전은 글만 받고, 분류 결과는 어느 프롬프트를 부를지 고르는 데만 쓴다. 서로 기다릴 필요가 없는 호출은 함께 실행한다.

컨텍스트 배치 (prefix cache):
  고정: JSON Schema(도구 정의) + 시스템 프롬프트. 과제마다 하나이고 호출 사이에 한 글자도 바뀌지 않는다.
  가변: 유저 프롬프트. 글(제목, 본문)이 앞, 늘 같은 짧은 지시가 맨 끝이다. 날짜, 문의 번호 같은 값은 넣지 않는다.
점수와 성능·안정성 태그는 모델이 아니라 코드가 만든다.
"""
import importlib.util
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from llm_config import LLMResult, get_client

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts" / "rules"
TASKS = ("classify", "symptom", "score_defect", "score_feature")
# 과제마다 버전을 따로 올린다(prompts/rules/{과제}_{버전}.py). 여기 적힌 조합이 서비스가 쓰는 조합이다.
CURRENT = {"classify": "v1", "symptom": "v3", "score_defect": "v1", "score_feature": "v4"}  # 결함 점수는 증상 출력을 받지 않아 증상과 병렬 (owner, 2026-11-27)
REMINDER = "위 글을 시스템 프롬프트의 기준대로 판정해 submit 도구로 제출하라."
# 앞 단계 출력을 넣는 틀. 이 틀을 바꾸면 체이닝하는 프롬프트의 저장된 응답은 같은 조건이 아니다.
UPSTREAM_BLOCK = "<previous_results>\n{lines}\n</previous_results>"
# 본문 길이의 안전 상한. 평가 데이터의 본문은 6,000자 이하라 잘리지 않는다. 정답을 단 쪽이 본 글을 모델도 그대로 봐야 한다.
MAX_BODY_CHARS = 12000

ITEM_NAMES = {
    "score_defect": {"environment": "환경", "repro_steps": "재현 절차", "expected_vs_actual": "기대 대 실제", "supporting_material": "근거 자료"},
    "score_feature": {"desired_behavior": "원하는 동작", "reason_or_use_case": "이유·사용 상황", "example_or_proposal": "예시·방식"},
}
REPEATED_ACTION = "매번 하는 행동"
SCORE_TASK = {"결함": "score_defect", "기능 요청": "score_feature"}
SOLO_SYMPTOMS = ("기타", "판단불가")
STABILITY_SYMPTOMS = {"비정상종료", "멈춤", "성능저하"}


@dataclass(frozen=True)
class Prompt:
    task: str
    system: str
    schema: dict
    upstream: tuple = ()  # 이 버전이 유저 프롬프트에 받는 앞 단계 과제


@lru_cache(maxsize=None)
def load(task: str, version: str | None = None) -> Prompt:
    """version을 생략하면 CURRENT의 버전."""
    version = version or CURRENT[task]
    path = PROMPT_DIR / f"{task}_{version}.py"
    spec = importlib.util.spec_from_file_location(f"prompts_rules_{task}_{version}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    upstream = tuple(getattr(module, "UPSTREAM", ()))
    if any(u not in TASKS or TASKS.index(u) >= TASKS.index(task) for u in upstream):
        raise ValueError(f"{path.name}: UPSTREAM은 앞 단계 과제만 쓴다: {upstream}")
    return Prompt(task, module.SYSTEM, module.SCHEMA, upstream)


# ---------------------------------------------------------------- 입력

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_DETAILS = re.compile(r"<details>.*?</details>", re.S)
_SUMMARY = re.compile(r"<summary>(.*?)</summary>", re.S)
_AUTO = re.compile(r"System Info|Extensions|A/B Experiments|Process Info|Workspace Info", re.I)
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>")
_DATA_URI = re.compile(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+")
_ISSUE_TAG = re.compile(r"</?issue>", re.I)
_BLOCK_TAG = re.compile(r"</?(?:issue|previous_results)>", re.I)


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


def render_upstream(outputs: dict[str, dict]) -> str:
    """앞 단계 출력을 과제마다 한 줄의 JSON으로 적는다. 근거 문장은 글에서 옮긴 것이므로 경계 태그를 걷는다."""
    lines = "\n".join(f"{task}: {_BLOCK_TAG.sub('', json.dumps(data, ensure_ascii=False))}" for task, data in outputs.items())
    return UPSTREAM_BLOCK.format(lines=lines)


def render_user(title: str, body: str, upstream: dict[str, dict] | None = None) -> str:
    """가변 내용만 담는다: 글(긴 자료)이 앞, 앞 단계 출력이 있으면 그 뒤, 짧은 지시가 맨 끝. 글 속의 경계 태그는 걷는다."""
    tag = _BLOCK_TAG if upstream else _ISSUE_TAG  # 앞 단계가 없는 입력은 이전 평가와 글자 그대로 같아야 한다
    safe_title = tag.sub("", " ".join((title or "").split()))
    safe_body = tag.sub("", prepare_body(body)) or "(본문 없음)"
    previous = f"{render_upstream(upstream)}\n\n" if upstream else ""
    return f"<issue>\n<title>{safe_title}</title>\n<body>\n{safe_body}\n</body>\n</issue>\n\n{previous}{REMINDER}"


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


def item_met(value: dict) -> bool:
    """모델이 met를 내면 그대로 쓴다. 행동마다 종류만 내는 버전(score_defect v4부터)은 매번 하는 행동이 두 개 이상인지 코드가 센다."""
    if "met" in value:
        return bool(value["met"])
    return sum(a["kind"] == REPEATED_ACTION for a in value["actions"]) >= 2


def parse_items(task: str, data: dict) -> dict[str, bool]:
    return {korean: item_met(data[key]) for key, korean in ITEM_NAMES[task].items()}


# ---------------------------------------------------------------- 호출

def call(task: str, title: str, body: str, client=None, version: str | None = None, model: str | None = None,
         upstream: dict[str, dict] | None = None) -> LLMResult:
    """과제 하나를 호출한다. 평가는 과제를 따로 부르고(정답 유형으로 갈라서), 서비스는 triage()를 쓴다.

    upstream은 앞 단계 과제 -> 그 출력. 프롬프트가 선언한 과제와 정확히 같아야 한다.
    """
    prompt = load(task, version)
    given = upstream or {}
    if set(given) != set(prompt.upstream):
        raise ValueError(f"{task}: 앞 단계 출력이 프롬프트 선언과 다르다. 필요 {prompt.upstream}, 받음 {tuple(given)}")
    user = render_user(title, body, {u: given[u] for u in prompt.upstream})
    return (client or get_client()).call(prompt.system, user, schema=prompt.schema, task=task, model=model)


def triage(title: str, body: str, client=None, versions: dict[str, str] | None = None, model: str | None = None) -> dict:
    """글 하나의 전체 처리. calls에는 과제별 LLMResult(토큰, 캐시, 시간)를 남긴다."""
    client = client or get_client()
    versions = {**CURRENT, **(versions or {})}
    calls = {}

    def run(task):
        upstream = {u: calls[u].data for u in load(task, versions[task]).upstream}
        return call(task, title, body, client, versions[task], model, upstream)

    calls["classify"] = run("classify")
    cls = calls["classify"].data
    issue_type = cls["type"]
    second = [t for t in (("symptom",) if issue_type == "결함" else ()) + (SCORE_TASK.get(issue_type),) if t]
    while second:
        # 앞 단계 출력이 모두 준비된 과제를 함께 부른다
        ready = [t for t in second if all(u in calls for u in load(t, versions[t]).upstream)]
        if not ready:
            raise ValueError(f"앞 단계가 실행되지 않는 과제가 있다: {second}")
        with ThreadPoolExecutor(max_workers=len(ready)) as pool:
            calls.update(zip(ready, list(pool.map(run, ready))))
        second = [t for t in second if t not in ready]
    symptoms = normalize_symptoms([s["label"] for s in calls["symptom"].data["symptoms"]]) if "symptom" in calls else []
    score_task = SCORE_TASK.get(issue_type)
    items = parse_items(score_task, calls[score_task].data) if score_task else {}
    return {"type": issue_type, "tags": tags_of(issue_type, cls["accessibility"], cls["security"], symptoms),
            "symptoms": symptoms, "items": items, "score": compute_score(issue_type, items),
            "missing": [name for name, met in items.items() if not met], "calls": calls, "versions": {t: versions[t] for t in calls}}
