"""조합 ID -> 버전 이름 / 읽기 쉬운 조합 설명.

version_name: 이전에 만든 누적 버전(v1~v6, s1~s6, e1~e8)과 대응되는 조합이면 그 이름. 없으면 빈 문자열.
combo_label : 켜진 기법을 한글로 나열한 설명. 모든 조합에 붙는다.

주의: 누적 버전을 만든 뒤 프롬프트 문구(정의 통일, 복수 라벨 안내 등)를 수정했으므로
버전 이름은 '같은 기법 구성'이라는 뜻이고 프롬프트 문장까지 같다는 뜻은 아니다.
"""

# 분류: cls_ladder.py (v2~v6). v1은 기법 조합 격자에 없는 기존 llm_cls.py
CLS_VERSIONS = {
    "R0E0F0M0Cnone": "v1 유사 (기준 없음)",
    "R1E1F0M0Cnone": "v2 (루브릭+빈값 규칙)",
    "R1E1F1M0Cnone": "v3 (+Few-shot)",
    "R1E1F1M1Cnone": "v4 (+마크다운)",
    "R1E1F1M1Cfull": "v5 (+CoT 4단계) · llm_cls_v2.py와 동일 구성",
    "R1E1F1M1Cshort": "v6 (압축 CoT)",
}
# 점수: scoring_ladder.py (s1~s6). llm_scoring_v2.py는 s6과 같은 구성
SCORING_VERSIONS = {
    "base": "s1 (기준선, 체크리스트 없음)",
    "CL1SEC0FEW0EVID0M0": "s2 (체크리스트)",
    "CL1SEC1FEW0EVID0M0": "s3 (+인젝션 방어)",
    "CL1SEC1FEW1EVID0M0": "s4 (+Few-shot)",
    "CL1SEC1FEW1EVID1M0": "s5 (+근거 인용)",
    "CL1SEC1FEW1EVID1M1": "s6 (+마크다운) · llm_scoring_v2.py와 동일 구성",
}
# 추출: extract_ladder.py (e2~e8). e1은 기법 조합 격자에 없는 기존 llm_extract.py(자연어)
EXTRACT_VERSIONS = {
    "R0A0F0EV0C0M0": "e2 (구조화 출력)",
    "R1A0F0EV0C0M0": "e3 (+항목 기준)",
    "R1A1F0EV0C0M0": "e4 (+없음 규칙)",
    "R1A1F1EV0C0M0": "e5 (+Few-shot)",
    "R1A1F1EV1C0M0": "e6 (+근거 인용)",
    "R1A1F1EV1C1M0": "e7 (+추론 단계)",
    "R1A1F1EV1C1M1": "e8 (+마크다운)",
}
VERSIONS = {"cls": CLS_VERSIONS, "scoring": SCORING_VERSIONS, "extract": EXTRACT_VERSIONS}

FACTOR_KEYS = {
    "cls": ["R", "E", "F", "M", "C"],
    "scoring": ["CL", "SEC", "FEW", "EVID", "MD"],
    "extract": ["R", "A", "F", "EV", "C", "M"],
}


def _on(v) -> bool:
    return str(v) not in ("0", "none", "", "False")


def combo_label(task: str, f: dict) -> str:
    """f: 요인 이름 -> 값(문자열 또는 숫자)."""
    parts = []
    if task == "cls":
        if _on(f["R"]): parts.append("루브릭")
        if _on(f["E"]): parts.append("빈값 규칙")
        if _on(f["F"]): parts.append("Few-shot")
        if _on(f["M"]): parts.append("마크다운")
        if _on(f["C"]): parts.append("CoT(전체)" if str(f["C"]) == "full" else "CoT(압축)")
        return " + ".join(parts) if parts else "기법 없음"
    if task == "scoring":
        if not _on(f["CL"]):
            return "체크리스트 없음 (기준선)"
        parts.append("체크리스트")
        if _on(f["SEC"]): parts.append("인젝션 방어")
        if _on(f["FEW"]): parts.append("Few-shot")
        if _on(f["EVID"]): parts.append("근거 인용")
        if _on(f["MD"]): parts.append("마크다운")
        return " + ".join(parts)
    parts.append("구조화 출력")
    if _on(f["R"]): parts.append("루브릭")
    if _on(f["A"]): parts.append("없음 규칙")
    if _on(f["F"]): parts.append("Few-shot")
    if _on(f["EV"]): parts.append("근거 인용")
    if _on(f["C"]): parts.append("추론 단계")
    if _on(f["M"]): parts.append("마크다운")
    return " + ".join(parts)


def version_name(task: str, cid: str) -> str:
    return VERSIONS[task].get(cid, "")


# ---------------------------------------------------------------- 모든 조합의 버전 ID
# 켜진 기법 수가 적은 조합부터 번호를 매긴다. (같은 수끼리는 기법 켜짐 패턴 순)
# 분류 C01~C48, 점수 S01~S17, 추출 E01~E64. 이름 없는 조합도 모두 ID를 가진다.
import itertools as _it

_PREFIX = {"cls": "C", "scoring": "S", "extract": "E"}
_C_LEVELS = ["none", "short", "full"]
_ID_CACHE = {}


def _all_combos(task):
    out = []  # (조합 ID, 켜진 기법 수, 정렬 키)
    if task == "cls":
        for R, E, F, M in _it.product([0, 1], repeat=4):
            for C in _C_LEVELS:
                n = R + E + F + M + (0 if C == "none" else 1)
                out.append((f"R{R}E{E}F{F}M{M}C{C}", n, (R, E, F, M, _C_LEVELS.index(C))))
    elif task == "scoring":
        out.append(("base", 0, ()))
        for S, F, V, M in _it.product([0, 1], repeat=4):
            out.append((f"CL1SEC{S}FEW{F}EVID{V}M{M}", 1 + S + F + V + M, (S, F, V, M)))
    else:
        for R, A, F, EV, C, M in _it.product([0, 1], repeat=6):
            out.append((f"R{R}A{A}F{F}EV{EV}C{C}M{M}", R + A + F + EV + C + M, (R, A, F, EV, C, M)))
    return out


def version_ids(task):
    if task not in _ID_CACHE:
        combos = sorted(_all_combos(task), key=lambda x: (x[1], x[2]))
        _ID_CACHE[task] = {cid: f"{_PREFIX[task]}{i:02d}" for i, (cid, _, _) in enumerate(combos, 1)}
    return _ID_CACHE[task]


def version_id(task, cid):
    return version_ids(task).get(cid, "")


def factors_from_cid(task: str, cid: str) -> dict:
    """조합 ID에서 요인 값을 복원한다(CSV의 숫자 열을 쓰지 않아 0.0 같은 표기 문제가 없다)."""
    import re
    if task == "scoring" and cid == "base":
        return {"CL": "0", "SEC": "0", "FEW": "0", "EVID": "0", "MD": "0"}
    rx = {"cls": r"R(\d)E(\d)F(\d)M(\d)C(none|full|short)",
          "scoring": r"CL(\d)SEC(\d)FEW(\d)EVID(\d)M(\d)",
          "extract": r"R(\d)A(\d)F(\d)EV(\d)C(\d)M(\d)"}[task]
    return dict(zip(FACTOR_KEYS[task], re.fullmatch(rx, cid).groups()))
