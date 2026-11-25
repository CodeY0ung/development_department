"""여러 LLM 과제를 조합하는 파이프라인과 상태 관리.

TriageState 하나가 이슈를 들고 단계마다 결과를 채운다.
모드(분류·점수·추출을 어떻게 묶을지):
  separate  세 과제를 각자 호출한다(병렬). 호출 3번, 각 프롬프트가 한 가지에 집중한다.
  merged    세 과제를 한 번의 호출로 한다. 호출 1번, 이슈 본문 입력을 한 번만 낸다.
  gated     분류를 먼저 하고, 결함·성능·안정성·접근성일 때만 점수·추출을 한다(개선 요청·보안·빈값은 건너뜀).
그다음 단계: 연결·답변(agent.py의 function calling 루프). 점수에서 빠진 항목을 request_missing_info에 넘긴다.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field

from llm_config import get_client
from service import config, store
from service.agent import AgentResult, run_agent
from service.tasks import run_task

MODES = ["separate", "merged", "gated"]
GATE_LABELS = {"결함", "성능·안정성", "접근성"}
ITEM_TO_FIELDS = {"env": ["os", "version"], "steps": ["steps"], "expected": ["expected"], "timing": ["timing"], "error": ["error"]}


@dataclass
class TriageState:
    issue: str
    mode: str
    classify: str | None = None
    score: int | None = None
    extract: dict | None = None
    met: dict | None = None
    missing_fields: list | None = None
    skipped: list = field(default_factory=list)
    answer: str | None = None
    cited_issues: list = field(default_factory=list)
    stats: dict = field(default_factory=lambda: {"llm_calls": 0, "in_tok": 0, "out_tok": 0, "cache_read_tok": 0, "latency": 0.0})
    trace: list = field(default_factory=list)

    def add(self, name: str, r) -> None:
        s = self.stats
        s["llm_calls"] += (r.tool_calls + 1) if isinstance(r, AgentResult) else r.calls
        s["in_tok"] += r.in_tok
        s["out_tok"] += r.out_tok
        s["cache_read_tok"] += r.cache_read_tok
        s["latency"] = round(s["latency"] + r.latency, 2)
        self.trace.append(name)


def missing_from(met: dict | None) -> list | None:
    """점수 체크리스트에서 미충족인 항목을 제보자에게 물을 정보 항목으로 바꾼다. 항목별 판정이 없으면 None."""
    if met is None:
        return None
    out: list = []
    for item, ok in met.items():
        if not ok:
            out += [f for f in ITEM_TO_FIELDS.get(item, []) if f not in out]
    return out


def triage(issue: str, mode: str = "separate", cfg: dict | None = None, client=None) -> TriageState:
    if mode not in MODES:
        raise ValueError(f"알 수 없는 모드: {mode}")
    client = client or get_client()
    cfg = cfg or config.load()
    st = TriageState(issue=issue, mode=mode)

    def spec(t):
        return config.spec_for(t, cfg)

    if mode == "merged":
        r = run_task(spec("merged"), issue, client)
        st.add("merged", r)
        st.classify, st.score, st.extract, st.met = r.pred["classify"], r.pred["score"], r.pred["extract"], r.met
    elif mode == "separate":
        with ThreadPoolExecutor(max_workers=3) as ex:
            futs = {t: ex.submit(run_task, spec(t), issue, client) for t in ("classify", "score", "extract")}
            res = {t: f.result() for t, f in futs.items()}
        for t, r in res.items():
            st.add(t, r)
        st.classify, st.score, st.extract, st.met = res["classify"].pred, res["score"].pred, res["extract"].pred, res["score"].met
    else:  # gated
        rc = run_task(spec("classify"), issue, client)
        st.add("classify", rc)
        st.classify = rc.pred
        if rc.pred in GATE_LABELS:
            with ThreadPoolExecutor(max_workers=2) as ex:
                fs = ex.submit(run_task, spec("score"), issue, client)
                fe = ex.submit(run_task, spec("extract"), issue, client)
                rs, re_ = fs.result(), fe.result()
            st.add("score", rs)
            st.add("extract", re_)
            st.score, st.met, st.extract = rs.pred, rs.met, re_.pred
        else:
            st.skipped = ["score", "extract"]
    st.missing_fields = missing_from(st.met)
    return st


def run_pipeline(issue: str, mode: str = "separate", link: bool = True, client=None, save: bool = False) -> TriageState:
    client = client or get_client()
    store.init_db()
    st = triage(issue, mode, client=client)
    if link:
        summary = {"classify": st.classify, "score": st.score, "extract": st.extract, "missing_fields": st.missing_fields}
        ar = run_agent(issue, summary, client)
        st.add("agent", ar)
        st.answer, st.cited_issues = ar.answer, ar.cited_issues
        st.trace += [f"tool:{t['action']}" for t in ar.trace]
    if save:
        store.save_inquiry(issue, asdict(st))
    return st
