"""과제 간 프롬프트 체이닝: 분류 -> 추출 -> 점수. 서비스와 평가가 같은 정의를 쓴다.

v1 = v0(기법 없음)에 체이닝만 더한 버전이다.
- 시스템 프롬프트: v0 그대로에 "이전 단계 결과" 문단 하나를 출력 형식 앞에 넣는다(고정 내용).
- 앞 단계의 모델 출력은 유저 프롬프트에서 이슈 뒤에 붙인다(가변 내용, prefix cache 배치).
- 분류는 앞 단계가 없으므로 v0와 같다.
"""
from dataclasses import replace
from pathlib import Path

from service import prompts as P

# 버전별 최종 시스템 프롬프트 파일. 모델에 가는 문장은 이 파일이 정본이다(prompts/{버전}/{과제}.md).
PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _from_file(version: str, task: str, spec: P.TaskSpec) -> P.TaskSpec:
    """파일이 있으면 시스템 프롬프트를 파일의 SYSTEM 문자열로 바꾼다. 파일이 없으면 조합 결과를 그대로 쓴다."""
    path = PROMPT_DIR / version / f"{task}.py"
    if not path.exists():
        return spec
    import importlib.util
    mod_spec = importlib.util.spec_from_file_location(f"prompts_{version}_{task}", path)
    module = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(module)
    return replace(spec, system=module.SYSTEM)

STAGES = ["classify", "extract", "score"]
UPSTREAM = {"extract": "classify", "score": "extract"}  # 각 단계가 받는 앞 단계
OUTPUT_HEADING = "출력 형식"

NOTES_V1 = {
    "extract": """이전 단계 결과

- classification 구역은 앞 단계가 이 이슈를 분류한 라벨이다. 틀릴 수 있는 참고 정보다.
- os와 symptom은 이슈 원문을 근거로 정한다. 라벨만 보고 값을 정하지 않으며, 라벨이 원문과 어긋나면 원문을 따른다.""",
    "score": """이전 단계 결과

- extraction 구역은 앞 단계가 이 이슈에서 추출한 os와 symptom이다. 틀릴 수 있는 참고 정보다.
- 점수는 이슈 원문을 근거로 정한다. os가 없음이어도 원문에 기기나 버전이 있으면 환경 정보가 있는 것이다.
- symptom이 없음이라는 것만으로 다른 항목도 없다고 판단하지 않는다.""",
}


# 실습 가이드(docs/PRACTICE_GUIDE.md)에서 정한 과제별 조합. P는 끈다: 과제 간 체이닝은 NOTES_V1이 맡는다.
GUIDE = {
    "classify": (dict(R=0, F=1, D=0, P=0, C=1, A=1, M=1), "shots3"),
    "extract": (dict(R=0, F=1, D=0, P=0, C=1, A=1, M=1), "reason"),
    "score": (dict(R=1, F=1, D=0, P=0, C=1, A=1, M=1), None),
}


def spec_guide(task: str) -> P.TaskSpec:
    f, variant = GUIDE[task]
    return _from_file("guide", task, _compose_v1(task, P.factor_dict(**f), variant))


def spec_v2(task: str) -> P.TaskSpec:
    """실습 프롬프트 버전: guide와 같은 조합에서, 분류 빈값 규칙과 추출 3단계 추론을 실습 문서대로 강화한 파일."""
    f, variant = GUIDE[task]
    return _from_file("v2", task, _compose_v1(task, P.factor_dict(**f), variant))


def spec_v3(task: str) -> P.TaskSpec:
    """v3: v2에서 분류의 빈값 규칙만 완화된 규칙으로 되돌린 버전. 추출과 점수는 v2와 같다."""
    f, variant = GUIDE[task]
    return _from_file("v3", task, _compose_v1(task, P.factor_dict(**f), variant))


def spec_v4(task: str) -> P.TaskSpec:
    """v4: v3에서 추출 프롬프트에 항목 정의(루브릭)만 더한 버전. 분류와 점수는 v3와 같다."""
    f, variant = GUIDE[task]
    return _from_file("v4", task, _compose_v1(task, P.factor_dict(**f), variant))


def spec_v5(task: str) -> P.TaskSpec:
    """v5: v4에서 점수만 항목별 판정(D=1)으로 바꾼 버전. 점수는 코드가 충족 개수로 계산한다. 분류와 추출은 v4와 같다."""
    f, variant = GUIDE[task]
    if task == "score":
        return _from_file("v5", task, _compose_v1(task, P.factor_dict(**{**f, "D": 1}), variant))
    return _from_file("v5", task, spec_v4(task))


def spec_v6(task: str) -> P.TaskSpec:
    """v6: v5에서 점수의 steps 기준에 '두 단계 이상' 한 문장만 더한 버전."""
    return _from_file("v6", task, spec_v5(task))


def spec_v0(task: str) -> P.TaskSpec:
    return _from_file("v0", task, P.make_spec(task, P.factor_dict()))


def spec_v1(task: str, factors: dict | None = None, variant: str | None = None) -> P.TaskSpec:
    """체이닝 명세. factors를 생략하면 v1(기법 없음)이다. 서비스의 점수는 D=1을 넘긴다."""
    if factors is None and variant is None:
        return _from_file("v1", task, _compose_v1(task, P.factor_dict()))
    return _compose_v1(task, factors or P.factor_dict(), variant)


def _compose_v1(task: str, factors: dict, variant: str | None = None) -> P.TaskSpec:
    """조합 코드로 명세를 만든다. 파일을 내보낼 때와 파일이 없을 때, 서비스의 D=1 호출에 쓴다."""
    base = P.make_spec(task, factors, variant=variant)
    if task not in NOTES_V1:
        return base
    # 출력 형식 제목은 마크다운(M=1)이면 "## 출력 형식", 아니면 "출력 형식"이다. 둘 중 하나만 있어야 한다.
    marker = next(m for m in (f"\n\n## {OUTPUT_HEADING}\n", f"\n\n{OUTPUT_HEADING}\n") if base.system.count(m) == 1)
    return replace(base, system=base.system.replace(marker, f"\n\n{NOTES_V1[task]}{marker}"))


def upstream_extras(task: str, pred) -> list[tuple[str, str]] | None:
    """앞 단계의 출력(TaskResult.pred)을 유저 프롬프트에 붙일 (태그, 내용)으로 바꾼다."""
    if task == "extract":
        return [("classification", f"label: {pred or '빈값'}")]
    if task == "score":
        return [("extraction", f"os: {pred['os']}\nsymptom: {pred['symptom']}")]
    return None


# 버전 이름 -> 명세 함수. 결과 화면의 변경 내역이 버전 사이의 프롬프트 차이를 계산할 때 쓴다.
SPECS = {"v0": spec_v0, "v1": spec_v1, "guide": spec_guide, "v2": spec_v2, "v3": spec_v3, "v3repeat": spec_v3, "v4": spec_v4, "v5": spec_v5, "v6": spec_v6}
