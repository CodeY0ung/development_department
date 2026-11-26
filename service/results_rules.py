"""새 판정 기준 평가 화면의 데이터. 저장된 요약과 오답 분석만 읽고 모델은 호출하지 않는다.

GET /api/results/rules?run=r0  (FDE 이상)
"""
import json

from eval import rules_eval as E


def runs() -> list[str]:
    return [r for r in E.runs() if (E.OUT / "runs" / r / "summary.json").exists()]


def build(run: str | None = None) -> dict | None:
    """run을 생략하면 가장 최근 실행. 없는 실행이면 None."""
    found = runs()
    run = run or (found[-1] if found else None)
    if run not in found:
        return None
    folder = E.OUT / "runs" / run
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    def read(path):
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    boundary = read(folder / "boundary.json")
    if boundary:
        boundary = {"n": boundary["n"], "gold_version": boundary["gold_version"], "compare": boundary["compare"],
                    "headline": [{"task": t, "name": n, **r} for t, n, r in E.headline(boundary)]}
    return {"runs": found, "summary": summary, "boundary": boundary,
            "variance": [read(p) for p in sorted((E.OUT / "variance").glob("*/summary.json"))],
            "analysis": read(folder / "analysis.json"),
            "headline": [{"task": t, "name": n, **r} for t, n, r in E.headline(summary)],
            "types": E.TYPES}
