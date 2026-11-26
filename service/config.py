"""과제별 선정 조합 설정(config/selected.json) 읽기. 평가가 끝나면 이 파일만 바꿔 서비스에 반영한다."""
import json
from pathlib import Path

from service.prompts import TaskSpec, make_merged_spec, make_spec

PATH = Path(__file__).resolve().parent.parent / "config" / "selected.json"


def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def spec_for(task: str, cfg: dict | None = None) -> TaskSpec:
    cfg = cfg or load()
    f = dict(cfg["tasks"][task])
    effort = f.pop("effort", None)
    if task == "merged":
        spec = make_merged_spec(f)
        spec.effort = effort
        return spec
    return make_spec(task, f, effort)
