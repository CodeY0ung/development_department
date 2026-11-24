"""기법 조합(요인 설계) 생성기.

과제별 요인과 조합 수:
- 분류 (cls):   루브릭 R, 빈값 규칙 E, Few-shot F, 마크다운 M, CoT C∈{none, full, short}  -> 2·2·2·2·3 = 48
- 점수 (scoring): 기준선(holistic) 1개 + 체크리스트 구성 {인젝션 방어 SEC, Few-shot FEW, 근거 인용 EVID, 마크다운 MD} 2^4 = 16 -> 17
- 추출 (extract): 루브릭 R, 없음 규칙 A, Few-shot F, 근거 인용 EV, CoT, 마크다운 M -> 2^6 = 64

모든 조합은 구조화 출력(도구 호출)을 기본으로 쓰되, 분류는 기준선과 같은 자연어 출력을 쓴다.
(분류는 도구 없이 자연어 + 최종 라벨 줄 형식을 쓴다.)
"""
import itertools
import re
from dataclasses import dataclass, field

from common import text_call, tool_call
from cls_versions import (
    EMPTY_STANDALONE as CLS_EMPTY,
    FEWSHOT as CLS_FEWSHOT,
    FINAL_EMPTY,
    FINAL_NO_EMPTY,
    LABELS,
    NATURAL_FORMAT,
    RUBRIC as CLS_RUBRIC,
    ROLE as CLS_ROLE,
    join,
    parse_final,
    parse_natural,
    parse_natural_empty,
    plain,
)
from cls_ladder import COT_FULL_MD, COT_SHORT
from extract_ladder import (
    ABSENT as EX_ABSENT,
    FEWSHOT as EX_FEWSHOT,
    FIELDS as EX_FIELDS,
    FIELDS_SECTION as EX_FIELDS_SECTION,
    OS_ENUM,
    OUTPUT_EVIDENCE as EX_OUTPUT_EVIDENCE,
    OUTPUT_FLAT as EX_OUTPUT_FLAT,
    ROLE as EX_ROLE,
    RUBRIC as EX_RUBRIC,
    SYMPTOM_ENUM,
    parse_natural as _unused_parse,  # noqa: F401
)
from extract_ladder import COT as EX_COT
from scoring_versions import (
    CHECKLIST,
    FEWSHOT as SC_FEWSHOT,
    KEYS,
    OUTPUT_EVIDENCE as SC_OUTPUT_EVIDENCE,
    OUTPUT_MET as SC_OUTPUT_MET,
    ROLE as SC_ROLE,
    RULE_BASE,
    RULE_EVIDENCE,
    SECURITY,
    S1_PROMPT,
    make_tool,
    to_score,
    wrap,
)
from data_hard import HARD_CLS, HARD_EXTRACT, HARD_SCORE  # noqa: F401  (정답 확인용 참조)

import re as _re

# ------------------------------------------------------------------ 공통


@dataclass
class Config:
    task: str
    cid: str
    factors: dict
    system: str = ""
    tool: dict | None = None
    meta: dict = field(default_factory=dict)


def _md_or_plain(parts, md: bool) -> str:
    text = join(*parts)
    return text if md else plain(text)


# ------------------------------------------------------------------ 분류

LABEL_SIMPLE = "## 라벨\n\n라벨은 기능 오류, 성능 저하, UI/표시, 기타 중 하나다."


def cls_configs():
    cfgs = []
    for R, E, F, M in itertools.product([0, 1], repeat=4):
        for C in ["none", "full", "short"]:
            parts = [CLS_ROLE, CLS_RUBRIC if R else LABEL_SIMPLE]
            if F:
                parts.append(CLS_FEWSHOT)
            if E:
                parts.append(CLS_EMPTY)
            if C == "none":
                parts.append(NATURAL_FORMAT)
            else:
                parts.append(COT_FULL_MD if C == "full" else COT_SHORT)
                parts.append(FINAL_EMPTY if E else FINAL_NO_EMPTY)
            cfgs.append(Config(
                task="cls", cid=f"R{R}E{E}F{F}M{M}C{C}",
                factors={"R": R, "E": E, "F": F, "M": M, "C": C},
                system=_md_or_plain(parts, bool(M)),
                meta={"E": E, "C": C},
            ))
    return cfgs


def predict_cls(cfg: Config, inquiry: str) -> dict:
    text, in_tok, out_tok, latency = text_call(cfg.system, inquiry)
    if cfg.factors["C"] == "none":
        pred = parse_natural_empty(text) if cfg.factors["E"] else parse_natural(text)
    else:
        pred = parse_final(text)
    return {"pred": pred, "in_tok": in_tok, "out_tok": out_tok, "latency": latency, "raw": text}


# ------------------------------------------------------------------ 점수

SCORE_BASELINE = Config(task="scoring", cid="base", factors={"CL": 0, "SEC": 0, "FEW": 0, "EVID": 0, "MD": 0},
                        system=S1_PROMPT)


def scoring_configs():
    cfgs = [SCORE_BASELINE]
    for SEC, FEW, EVID, MD in itertools.product([0, 1], repeat=4):
        parts = [SC_ROLE, CHECKLIST, RULE_BASE + ("\n" + RULE_EVIDENCE if EVID else "")]
        if SEC:
            parts.append(SECURITY)
        if FEW:
            parts.append(SC_FEWSHOT)
        parts.append(SC_OUTPUT_EVIDENCE if EVID else SC_OUTPUT_MET)
        cfgs.append(Config(
            task="scoring", cid=f"CL1SEC{SEC}FEW{FEW}EVID{EVID}M{MD}",
            factors={"CL": 1, "SEC": SEC, "FEW": FEW, "EVID": EVID, "MD": MD},
            system=_md_or_plain(parts, bool(MD)),
            tool=make_tool(with_evidence=bool(EVID)),
        ))
    return cfgs


def predict_scoring(cfg: Config, inquiry: str) -> dict:
    if cfg.factors["CL"] == 0:
        text, in_tok, out_tok, latency = text_call(cfg.system, inquiry)
        m = re.search(r"(?<![~\d])([012])\s*점", text)
        if m:
            pred = int(m.group(1))
        else:
            digits = re.findall(r"[012]", text)
            pred = int(digits[-1]) if digits else -1
        return {"pred": pred, "met": None, "in_tok": in_tok, "out_tok": out_tok,
                "latency": latency, "raw": text}

    user = wrap(inquiry) if cfg.factors["SEC"] else inquiry
    tool_input, in_tok, out_tok, latency = tool_call(cfg.system, user, cfg.tool)
    met = {}
    for key in KEYS:
        raw = tool_input.get(key)
        if not isinstance(raw, dict):
            raw = {}
        ok = bool(raw.get("met"))
        if cfg.factors["EVID"]:
            evidence = (raw.get("evidence") or "").strip()
            ok = ok and bool(evidence) and evidence in inquiry
        met[key] = ok
    return {"pred": to_score(sum(met.values())), "met": met, "in_tok": in_tok, "out_tok": out_tok,
            "latency": latency, "raw": str(tool_input)}


# ------------------------------------------------------------------ 추출

def _extract_tool(EV: int, CoT: int) -> dict:
    def field_schema(key):
        base = {"type": "string"}
        if key == "os":
            base = {"type": "string", "enum": OS_ENUM}
        elif key == "symptom":
            base = {"type": "string", "enum": SYMPTOM_ENUM}
        if EV:
            return {"type": "object", "properties": {"value": base, "evidence": {"type": "string"}},
                    "required": ["value", "evidence"]}
        return base

    props = {}
    if CoT:
        props["reasoning"] = {"type": "string"}
    for key in EX_FIELDS:
        props[key] = field_schema(key)
    return {"name": "submit_extract", "description": "문의에서 asset_id, os, symptom을 추출해 제출한다.",
            "input_schema": {"type": "object", "properties": props, "required": list(props.keys())}}


def extract_configs():
    cfgs = []
    for R, A, F, EV, CoT, MD in itertools.product([0, 1], repeat=6):
        parts = [EX_ROLE, EX_FIELDS_SECTION]
        if R:
            parts.append(EX_RUBRIC)
        if A:
            parts.append(EX_ABSENT)
        if F:
            parts.append(EX_FEWSHOT)
        if CoT:
            parts.append(EX_COT)
        if EV:
            parts.append(EX_OUTPUT_EVIDENCE)
        else:
            parts.append(EX_OUTPUT_FLAT)
        if CoT:
            parts.append("- reasoning 필드를 먼저 채우고, 그 내용에 맞춰 나머지 항목을 채운다.")
        cfgs.append(Config(
            task="extract", cid=f"R{R}A{A}F{F}EV{EV}C{CoT}M{MD}",
            factors={"R": R, "A": A, "F": F, "EV": EV, "C": CoT, "M": MD},
            system=_md_or_plain(parts, bool(MD)),
            tool=_extract_tool(EV, CoT),
        ))
    return cfgs


def predict_extract(cfg: Config, inquiry: str) -> dict:
    tool_input, in_tok, out_tok, latency = tool_call(cfg.system, inquiry, cfg.tool)
    pred = {}
    for key in EX_FIELDS:
        item = tool_input.get(key)
        if cfg.factors["EV"]:
            if not isinstance(item, dict):
                item = {"value": item} if isinstance(item, str) else {}
            value = item.get("value") or "없음"
            evidence = (item.get("evidence") or "").strip()
            if value != "없음" and (not evidence or evidence not in inquiry):
                value = "없음"  # 근거가 원문에 없으면 신뢰하지 않음
            pred[key] = value
        else:
            pred[key] = item or "없음"
    return {"pred": pred, "in_tok": in_tok, "out_tok": out_tok, "latency": latency,
            "raw": str(tool_input)}


# ------------------------------------------------------------------ 공개 API

CONFIGS = {"cls": cls_configs, "scoring": scoring_configs, "extract": extract_configs}
PREDICT = {"cls": predict_cls, "scoring": predict_scoring, "extract": predict_extract}


def configs(task: str):
    return CONFIGS[task]()


def predict(cfg: Config, inquiry: str) -> dict:
    return PREDICT[cfg.task](cfg, inquiry)
