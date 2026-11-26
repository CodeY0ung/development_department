"""과제 실행기: TaskSpec 하나로 이슈 하나를 처리한다(분류·점수·추출·합친 호출). 서비스와 평가가 같은 함수를 쓴다.

P=1이면 호출이 2번이다: 1단계 분석(stage1) -> 그 결과를 유저 프롬프트에 이어 붙인 2단계 판정.
모든 호출은 시스템/유저 프롬프트를 분리하고, JSON Schema 구조화 출력을 쓰며, 과제별 CallParams를 적용한다.
"""
from dataclasses import dataclass, field

from dataclasses import replace

from llm_config import LLMResult, get_client, params_for
from service import context, retrieval
from service.prompts import ITEMS, TaskSpec, render_analysis


def _met(v) -> bool:
    """항목 판정 값: boolean 또는 {met, evidence}(증거 인용 변형)."""
    return bool(v.get("met")) if isinstance(v, dict) else bool(v)


def to_score(met_count: int) -> int:
    """체크리스트 충족 개수 -> 0~2점. 점수는 모델이 아니라 코드가 계산한다."""
    return 2 if met_count >= 3 else (1 if met_count >= 2 else 0)


@dataclass
class TaskResult:
    task: str
    pred: object                 # classify: 라벨 문자열("" = 빈값), score: int, extract: {os, symptom}
    data: dict                   # 모델이 낸 구조화 출력 원본
    met: dict | None = None      # score(D=1)일 때 항목별 충족
    in_tok: int = 0
    out_tok: int = 0
    cache_read_tok: int = 0
    latency: float = 0.0
    calls: int = 0
    extra: dict = field(default_factory=dict)


def _sum(results: list[LLMResult]):
    return (sum(r.in_tok for r in results), sum(r.out_tok for r in results),
            sum(r.cache_read_tok for r in results), sum(r.latency for r in results))


def _call_main(client, spec: TaskSpec, issue_text: str, task_key: str, extras=None):
    """(P=1이면 1단계 포함) 호출을 수행하고 LLMResult 목록과 최종 data를 돌려준다."""
    results, analysis = [], None
    if spec.factors["P"] and spec.stage1_system:
        r1 = client.call(spec.stage1_system, context.render_user(issue_text, extras=extras, reminder="위 이슈를 분석해 submit 도구로 제출하라."),
                         schema=spec.stage1_schema, task="analyze", params=replace(params_for("analyze"), effort=spec.effort))
        results.append(r1)
        analysis = render_analysis(r1.data)
    pre = [("examples", retrieval.render_examples(issue_text, 3))] if spec.has("retr3") else None  # 유사 예시는 이슈마다 달라 유저 프롬프트에 둔다
    r = client.call(spec.system, context.render_user(issue_text, analysis=analysis, pre=pre, extras=extras), schema=spec.schema, task=task_key,
                    params=replace(params_for(task_key), effort=spec.effort))
    results.append(r)
    return results, r.data


def run_task(spec: TaskSpec, issue_text: str, client=None, extras: list[tuple[str, str]] | None = None) -> TaskResult:
    """extras: 이슈 뒤에 붙이는 (태그, 내용). 과제 간 체이닝에서 앞 단계 결과를 넘길 때 쓴다."""
    client = client or get_client()
    key = {"classify": "classify", "score": "score", "extract": "extract", "merged": "triage"}[spec.task]
    results, data = _call_main(client, spec, issue_text, key, extras)
    i, o, c, lat = _sum(results)
    base = dict(data=data, in_tok=i, out_tok=o, cache_read_tok=c, latency=lat, calls=len(results))
    if spec.task == "classify":
        label = data.get("label", "")
        return TaskResult("classify", "" if label == "빈값" else label, **base)
    if spec.task == "score":
        if spec.factors["D"]:
            met = {k: _met(data.get(k)) for k in ITEMS}
            return TaskResult("score", to_score(sum(met.values())), met=met, **base)
        return TaskResult("score", int(data.get("score", -1)), **base)
    if spec.task == "extract":
        return TaskResult("extract", {"os": data.get("os") or "없음", "symptom": data.get("symptom") or "없음"}, **base)
    # merged: 한 번의 호출에서 세 과제의 결과를 모두 읽는다.
    met = {k: bool(data.get(k)) for k in ITEMS}
    label = data.get("label", "")
    return TaskResult("merged", {"classify": "" if label == "빈값" else label, "score": to_score(sum(met.values())),
                                 "extract": {"os": data.get("os") or "없음", "symptom": data.get("symptom") or "없음"}},
                      met=met, **base)
