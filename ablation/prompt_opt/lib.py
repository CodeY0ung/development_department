"""프롬프트 개선 작업 공용 코드 (기존 파일은 수정하지 않고 import만 한다).

- 조각(피스) 사전 P를 받아 조합 Config를 만든다. 기본 조각은 기존 모듈의 것이고, 고도화한 조각은 *_v2 모듈에서 덮어쓴다.
- 응답 저장소는 results/prompt_opt/store/ 아래에 따로 둔다(기존 real_full 결과와 섞이지 않음). 키는 (과제, 태그, 조합ID, 항목 id).
- 태그 'base'(원래 프롬프트)는 기존 real_full 저장 응답이 있으면 재사용한다(같은 코드·같은 항목이라 호출을 아낄 수 있다).
- 데이터 분리: DEV(오류 분석·개선에 사용), TEST(최종 1회 측정에만 사용).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.dirname(HERE)
ROOT = os.path.dirname(AB)
for p in (AB, ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import real_eval as R  # noqa: E402
import real_full as F  # noqa: E402
import eval_select as E  # noqa: E402
import grid  # noqa: E402
from common import parallel, tool_call  # noqa: E402
from grid import Config, _md_or_plain  # noqa: E402
import cls_versions as CV  # noqa: E402
import cls_ladder as CL  # noqa: E402
import scoring_versions as SV  # noqa: E402
import extract_ladder as EX  # noqa: E402

RES = os.path.join(AB, "results", "prompt_opt")
STORE = os.path.join(RES, "store")
os.makedirs(STORE, exist_ok=True)
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)

PRIMARY = R.PRIMARY

# ------------------------------------------------------------------ 기본 조각 (원래 프롬프트)

CLS_BASE = dict(ROLE=CV.ROLE, RUBRIC=CV.RUBRIC, LABEL_SIMPLE=grid.LABEL_SIMPLE, FEWSHOT=CV.FEWSHOT,
                EMPTY=CV.EMPTY_STANDALONE, NATURAL_FORMAT=CV.NATURAL_FORMAT, COT_FULL=CL.COT_FULL_MD,
                COT_SHORT=CL.COT_SHORT, FINAL_EMPTY=CV.FINAL_EMPTY, FINAL_NO_EMPTY=CV.FINAL_NO_EMPTY)
SCORING_BASE = dict(ROLE=SV.ROLE, CHECKLIST=SV.CHECKLIST, RULE_BASE=SV.RULE_BASE, RULE_EVIDENCE=SV.RULE_EVIDENCE,
                    SECURITY=SV.SECURITY, FEWSHOT=SV.FEWSHOT, OUTPUT_EVIDENCE=SV.OUTPUT_EVIDENCE, OUTPUT_MET=SV.OUTPUT_MET)
EXTRACT_BASE = dict(ROLE=EX.ROLE, FIELDS_SECTION=EX.FIELDS_SECTION, RUBRIC=EX.RUBRIC, ABSENT=EX.ABSENT,
                    FEWSHOT=EX.FEWSHOT, COT=EX.COT, OUTPUT_EVIDENCE=EX.OUTPUT_EVIDENCE, OUTPUT_FLAT=EX.OUTPUT_FLAT,
                    REASON_LINE="- reasoning 필드를 먼저 채우고, 그 내용에 맞춰 나머지 항목을 채운다.")


def cls_cfg(cid, P=None):
    """grid.cls_configs()와 같은 조립 규칙. P로 조각을 덮어쓴다."""
    P = {**CLS_BASE, **(P or {})}
    R_, E_, F_, M_, C_ = re.fullmatch(r"R(\d)E(\d)F(\d)M(\d)C(none|full|short)", cid).groups()
    R_, E_, F_, M_ = int(R_), int(E_), int(F_), int(M_)
    parts = [P["ROLE"], P["RUBRIC"] if R_ else P["LABEL_SIMPLE"]]
    if F_:
        parts.append(P["FEWSHOT"])
    if E_:
        parts.append(P["EMPTY"])
    if C_ == "none":
        parts.append(P["NATURAL_FORMAT"])
    else:
        parts.append(P["COT_FULL"] if C_ == "full" else P["COT_SHORT"])
        parts.append(P["FINAL_EMPTY"] if E_ else P["FINAL_NO_EMPTY"])
    return Config(task="cls", cid=cid, factors={"R": R_, "E": E_, "F": F_, "M": M_, "C": C_},
                  system=_md_or_plain(parts, bool(M_)), meta={"E": E_, "C": C_})


def scoring_cfg(cid, P=None):
    P = {**SCORING_BASE, **(P or {})}
    SEC, FEW, EVID, MD = [int(x) for x in re.fullmatch(r"CL1SEC(\d)FEW(\d)EVID(\d)M(\d)", cid).groups()]
    parts = [P["ROLE"], P["CHECKLIST"], P["RULE_BASE"] + ("\n" + P["RULE_EVIDENCE"] if EVID else "")]
    if SEC:
        parts.append(P["SECURITY"])
    if FEW:
        parts.append(P["FEWSHOT"])
    parts.append(P["OUTPUT_EVIDENCE"] if EVID else P["OUTPUT_MET"])
    return Config(task="scoring", cid=cid, factors={"CL": 1, "SEC": SEC, "FEW": FEW, "EVID": EVID, "MD": MD},
                  system=_md_or_plain(parts, bool(MD)), tool=SV.make_tool(with_evidence=bool(EVID)))


def extract_cfg(cid, P=None):
    P = {**EXTRACT_BASE, **(P or {})}
    R_, A, F_, EV, C_, M_ = [int(x) for x in re.fullmatch(r"R(\d)A(\d)F(\d)EV(\d)C(\d)M(\d)", cid).groups()]
    parts = [P["ROLE"], P["FIELDS_SECTION"]]
    if R_:
        parts.append(P["RUBRIC"])
    if A:
        parts.append(P["ABSENT"])
    if F_:
        parts.append(P["FEWSHOT"])
    if C_:
        parts.append(P["COT"])
    parts.append(P["OUTPUT_EVIDENCE"] if EV else P["OUTPUT_FLAT"])
    if C_:
        parts.append(P["REASON_LINE"])
    return Config(task="extract", cid=cid, factors={"R": R_, "A": A, "F": F_, "EV": EV, "C": C_, "M": M_},
                  system=_md_or_plain(parts, bool(M_)), tool=grid._extract_tool(EV, C_))


BUILD = {"cls": cls_cfg, "scoring": scoring_cfg, "extract": extract_cfg}


# ------------------------------------------------------------------ 예측 (점수는 출력 한도를 2048로)

MAX_TOK_TOOL = 2048


def _predict(cfg, text):
    if cfg.task == "cls":
        return R.predict_cls_multi(cfg, text)
    if cfg.task == "scoring":
        user = SV.wrap(text) if cfg.factors["SEC"] else text
        tool_input, in_tok, out_tok, latency = tool_call(cfg.system, user, cfg.tool, max_tokens=MAX_TOK_TOOL)
        met = {}
        for key in SV.KEYS:
            raw = tool_input.get(key)
            raw = raw if isinstance(raw, dict) else {}
            ok = bool(raw.get("met"))
            if cfg.factors["EVID"]:
                ev = (raw.get("evidence") or "").strip()
                ok = ok and bool(ev) and ev in text
            met[key] = ok
        return {"pred": SV.to_score(sum(met.values())), "met": met, "in_tok": in_tok, "out_tok": out_tok,
                "latency": latency, "raw": str(tool_input)}
    tool_input, in_tok, out_tok, latency = tool_call(cfg.system, text, cfg.tool, max_tokens=MAX_TOK_TOOL)
    pred = {}
    for key in EX.FIELDS:
        item = tool_input.get(key)
        if cfg.factors["EV"]:
            if not isinstance(item, dict):
                item = {"value": item} if isinstance(item, str) else {}
            value = item.get("value") or "없음"
            ev = (item.get("evidence") or "").strip()
            if value != "없음" and (not ev or ev not in text):
                value = "없음"
            pred[key] = value
        else:
            pred[key] = item or "없음"
    return {"pred": pred, "in_tok": in_tok, "out_tok": out_tok, "latency": latency, "raw": str(tool_input)}


def _safe_predict(cfg, text):
    try:
        return _predict(cfg, text)
    except Exception as e:  # 호출 오류는 ERR로 저장하고 다음에 다시 시도한다
        return {"pred": "ERR", "met": None, "in_tok": 0, "out_tok": 0, "latency": 0.0, "raw": "",
                "error": f"{type(e).__name__}: {e}"}


# ------------------------------------------------------------------ 저장소와 평가

def _store_path(task, tag, cid, split_name):
    d = os.path.join(STORE, task)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f"{tag}__{cid}__{split_name}.json")


def _load_store(path):
    return {int(k): v for k, v in json.load(open(path, encoding="utf-8")).items()} if os.path.exists(path) else {}


def _real_full_rows(task, cid):
    p = os.path.join(F.FULL, f"{task}_{cid}.json")
    if not os.path.exists(p):
        return {}
    return {r["idx"]: r for r in json.load(open(p, encoding="utf-8"))["rows"]}


def evaluate(task, cid, P, tag, items, idxs, split_name, key_ids=None):
    """idxs의 응답을 (없으면 호출해서) 채우고 rows를 돌려준다. rows[k]['idx']는 items에서의 위치.

    key_ids: 저장 키로 쓸 항목 id 목록(items와 같은 순서). 새 시험 데이터처럼 idx가 겹칠 수 있을 때 쓴다.
    """
    cfg = BUILD[task](cid, P)
    path = _store_path(task, tag, cid, split_name)
    store = _load_store(path)
    reuse = _real_full_rows(task, cid) if (tag == "base" and not split_name.startswith("fresh")) else {}  # 새 시험 데이터(fresh*)는 번호가 달라 재사용하면 안 된다
    missing = []
    for i in idxs:
        if i in store and store[i].get("pred") != "ERR":
            continue
        if i in reuse and reuse[i].get("pred") != "ERR":
            store[i] = {k: v for k, v in reuse[i].items()}
            continue
        missing.append(i)
    if missing:
        outs = parallel(lambda i: _safe_predict(cfg, items[i][0]), missing)
        for i, out in zip(missing, outs):
            store[i] = {"idx": i, "id": items[i][1]["id"], **out}
    json.dump({str(k): v for k, v in store.items()}, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    rows = []
    for i in idxs:
        r = dict(store[i])
        r["idx"] = i
        rows.append(r)
    return rows


def summarize(task, rows, items):
    m = R.METRICS[task](rows, items)
    m.update(R.cost_of(rows))
    return m


def correct_vec(task, rows, items):
    return [F.item_correct(task, r, items) for r in rows]


def paired(a, b):
    """a-b 정오 차이의 평균과 95% 구간 (같은 문항끼리 짝지어)."""
    return E.paired_ci(a, b)


# ------------------------------------------------------------------ 데이터 분리

def split_idx(task):
    """(items, DEV idx 목록, 홀드아웃 짝수 DEV 부분, 홀드아웃 홀수 TEST 후보)"""
    if task == "cls":
        items = R.load_items("cls")
        S = json.load(open(os.path.join(F.FULL, "screen_idx_cls.json"), encoding="utf-8"))
        valid = list(range(len(items)))
    else:
        items = R.load_items()
        S = json.load(open(os.path.join(F.FULL, f"screen_idx_{task}.json"), encoding="utf-8"))
        valid = E.valid_idx(items)
    sset = set(S)
    H = [i for i in valid if i not in sset]
    H_even = [i for i in H if i % 2 == 0]
    H_odd = [i for i in H if i % 2 == 1]
    return items, sorted(S + H_even), S, H_even, H_odd


def load_fresh_cls():
    """분류의 새 시험 데이터 (build_fresh_cls.py가 만든 파일). [(text, meta)]"""
    rows = [json.loads(l) for l in open(os.path.join(DATA, "cls_test.jsonl"), encoding="utf-8")]
    labels = [json.loads(l) for l in open(os.path.join(DATA, "cls_test_labels.jsonl"), encoding="utf-8")]
    return [(f"{r['summary']}\n{r['body']}", m) for r, m in zip(rows, labels)]
