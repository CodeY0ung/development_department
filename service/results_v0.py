"""v0(기법을 모두 끈 기본 시스템 프롬프트) 결과 화면 데이터. 저장된 응답만 읽고 모델은 호출하지 않는다.

GET /results/v0   화면 (service/static/results_v0.html)
GET /api/results/v0   과제별 지표, 혼동 행렬, 클래스별 정밀도·재현율, 오답 유형, 기법 추천(추론 과정)

기법 추천은 이번 v0 결과, v0 시스템 프롬프트, 오답 이슈 본문만 근거로 쓴다. 이전 평가의 수치는 쓰지 않는다.
추천 글(ADVICE)은 2026-11-26 실행 기준이다. v0를 다시 실행하면 글을 다시 검토해야 한다.
"""
import json
import random
from collections import Counter
from pathlib import Path

from eval import data as D
from eval import metrics as M
from llm_config import MODEL
from service import prompts as P

ROOT = Path(__file__).resolve().parent.parent
V1 = ROOT / "results" / "vscode" / "v1"
V0_ID = "R0F0D0P0C0A0M0"
LABELS = ["결함", "개선 요청", "성능·안정성", "접근성", "보안"]
SYMPTOMS = ["크래시", "응답없음", "화면오류", "연결문제", "기타", "없음"]
OSES = ["Windows", "macOS", "Linux", "Android", "iOS", "기타", "없음"]
TITLES = {"classify": "분류", "score": "점수", "extract": "추출"}

def _rows(path: Path):
    if not path.exists():
        return None
    st = {r["idx"]: r for r in json.loads(path.read_text(encoding="utf-8"))["rows"]}
    if len(st) != 200 or any(r["pred"] == "ERR" for r in st.values()):
        return None
    return [st[i] for i in range(200)]


def _pred(task, row, key=None):
    p = row["pred"]
    if task == "extract":
        return str((p or {}).get(key, "?")) if isinstance(p, dict) else "?"
    return "빈값" if p == "" else str(p)


def _gold(task, meta, key=None):
    if task == "classify":
        return meta["cls"]
    if task == "score":
        return str(M.gold_score(meta))
    return meta[key]


def _matrix(name, labels, pairs):
    extras = sorted({p for _, p in pairs if p not in labels})
    cols = labels + extras
    count = Counter(pairs)
    per = []
    for lab in labels:
        tp = count[(lab, lab)]
        n_gold = sum(v for (g, _), v in count.items() if g == lab)
        n_pred = sum(v for (_, p), v in count.items() if p == lab)
        rec = tp / n_gold if n_gold else None
        pre = tp / n_pred if n_pred else None
        f1 = 2 * tp / (n_gold + n_pred) if n_gold + n_pred else None
        per.append({"label": lab, "gold": n_gold, "pred": n_pred, "precision": pre, "recall": rec, "f1": f1})
    return {"name": name, "rows": labels, "cols": cols, "cells": [[count[(g, p)] for p in cols] for g in labels], "per_class": per}


def _ci(vals, n=2000, seed=7):
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(n))
    return [means[int(0.025 * n)], means[int(0.975 * n)]]


def _summary(task, rows, metas):
    m = M.METRICS[task](rows, metas)
    return {k: (None if isinstance(v, float) and v != v else v) for k, v in m.items()}


# 기법 추천. 원인과 효과는 시험하지 않은 가설이다.
def _chain(title, tag, observe, cause, alternative, recommend, risk, check):
    steps = [["관찰", observe], ["원인 추론", cause], ["대안 비교", alternative], ["추천", recommend],
             ["부작용 위험", risk], ["확인 방법", check]]
    return {"title": title, "tag": tag, "steps": [x for x in steps if x[1]]}


ADVICE = {
    "classify": {
        "read": "읽은 범위: 오답 27건 전부의 본문 앞부분(각 420자)과 이슈 라벨.",
        "chains": [
            _chain("접근성을 놓침 (접근성 → 개선 요청 7건, 결함 3건)", "1순위",
                   "접근성 정밀도는 100%, 재현율은 75%다. 접근성이라고 하면 맞지만 덜 고른다. 놓친 글에는 키보드 포커스 이동(#6, #55, #81, #153), 스크린 리더(#111), 음성 입력(#75), 애니메이션 끄기(#74), 포커스를 빼앗김(#10) 같은 내용이 있고, 문장 형식은 '추가해 달라' 또는 '동작하지 않는다'다.",
                   "v0 프롬프트에는 라벨 이름과 우선순위만 있고 접근성의 정의가 없다. 접근성이 결함·개선 요청보다 앞선다는 순서는 적혀 있으므로, 순서를 어겼다기보다 그 글을 접근성으로 보지 않은 것 같다. 요청인지 고장인지라는 글의 형식이 먼저 작용했을 수 있다.",
                   "CoT는 생각을 적게 할 뿐 접근성의 범위를 알려 주지 않는다. Few-shot은 범위를 간접적으로만 알려 준다. 빠진 것이 정의이므로 루브릭이 가장 직접적이다. 분해(접근성 측면이 있는지 따로 묻기)는 글의 형식에 끌리는 것을 막는 두 번째 수단이다.",
                   "R 루브릭. 키보드 조작, 포커스, 스크린 리더, 음성 입력, 움직임·대비, 알림 신호에 관한 글은 요청 형식이어도 접근성이라고 적는다. 부족하면 D 분해를 더한다.",
                   "범위를 넓히면 일반 단축키·사용성 요청까지 접근성으로 갈 수 있다. #24, #153은 읽은 부분의 접근성 단서가 약해 사람도 갈릴 수 있다.",
                   "접근성 재현율이 오를 때 정밀도가 얼마나 내려가는지 함께 본다."),
            _chain("보안 경계 (놓침 4건, 잘못 넣음 3건)", "2순위",
                   "놓친 글은 권한·신뢰 제안(#11, #180), 정책 헤더 설정(#32), 입력 정제 결함(#79)이다. 샌드박스 설정(#177), 사용자·관리자 제한 유지(#42), 작업 신뢰 상태 처리(#134)는 정답이 보안이 아닌데 보안이라고 했다.",
                   "보안의 경계가 정의돼 있지 않다. 오류가 두 방향이므로 범위를 넓히기만 해서는 해결되지 않는다.",
                   "",
                   "R 루브릭에 해당 조건과 제외 조건을 함께 적는다.",
                   "#42, #177, #134는 모델의 판단도 타당해 보인다. 팀이 보안 라벨을 붙이지 않은 이유는 읽은 본문만으로 알기 어렵다.",
                   "놓친 수와 잘못 넣은 수를 따로 센다. 한쪽만 줄고 다른 쪽이 늘면 개선이 아니다."),
            _chain("성능·안정성으로 잘못 판정 (6건, 이 중 5건은 느림에 관한 글)", "효과 제한",
                   "#31, #96은 느림이 핵심인데 정답은 결함이다. #13, #99, #154는 느림을 줄여 달라는 글인데 정답은 개선 요청이다. #136은 재시작 후 항목이 사라지는 문제다. 성능·안정성의 재현율은 100%다.",
                   "정답은 팀이 성능 관련 라벨을 붙였는지로 정해진다. 느림이 적혀 있어도 라벨이 없으면 다른 클래스이고, 그 판단 기준은 본문에 없다. #136은 '안정성'의 범위가 정의되지 않아 생겼을 수 있다.",
                   "",
                   "R 루브릭에서 안정성의 범위(크래시, 멈춤, 누수)를 적는다. 느림 5건은 프롬프트로 해결될 것으로 기대하지 않는다.",
                   "느림 글을 성능에서 빼도록 강하게 쓰면 지금 40건을 모두 맞히는 성능 문항을 놓칠 수 있다.",
                   "성능·안정성 재현율이 떨어지지 않는지 먼저 본다."),
        ],
        "skip": [["A 정보 부족 처리", "골든셋에 빈값 정답이 없어 이 데이터로는 효과를 평가할 수 없다. 필요 없다는 뜻은 아니다."],
                 ["CoT (단독)", "정의가 없는 상태에서 추론 단계만 늘리면 새 기준이 생기지 않고 출력 비용이 늘어난다."],
                 ["P 체이닝", "문항당 호출이 2번이 된다. 루브릭으로 해결되지 않는 오답이 남을 때 검토한다."]],
    },
    "score": {
        "read": "읽은 범위: 충족 항목 분포는 주요 오답 유형(0→1, 0→2, 1→2, 2→1, 1→0) 전부를 셌고, 본문은 표본 21건(0→1 8건, 0→2 4건, 2→1 5건, 1→2 4건)의 앞부분만 읽었다.",
        "chains": [
            _chain("개수 규칙이 없어 점수를 어림으로 매긴 것으로 추정", "1순위",
                   "정답 0점 107건 중 80건에 1점이나 2점을 줬다. 0→1 71건 중 52건은 충족 항목이 하나도 없고, 71건은 개선 요청 27, 보안 19, 접근성 14, 성능·안정성 8, 결함 3건이다. 반대로 #156은 정답이 5개 항목 모두 충족인데 1점을 줬다. 1점 정밀도는 18.3%다.",
                   "v0 프롬프트는 '정보가 충분할수록 높은 점수'라고만 하고 몇 개를 충족하면 몇 점인지 알려 주지 않는다. 항목 이름은 있지만 총점과 연결되지 않는다. 글의 길이와 자세함으로 점수를 정했을 수 있다. 항목이 없는 상세한 제안에 점수를 주고 항목을 갖춘 제보를 낮게 본 사례가 이 설명과 맞지만, v0는 판단 과정을 출력하지 않아 확인할 수 없다.",
                   "개수 규칙만 알려 줘도 일부는 나아질 수 있다. 그래도 모델이 속으로 세면 어느 항목에서 틀렸는지 볼 수 없다. CoT는 세는 과정을 적게 하지만 합산을 틀릴 수 있다. 합산을 코드가 하면 그 오류는 없어진다.",
                   "D 분해(5개 항목을 따로 판정하고 점수는 코드가 계산)와 R 루브릭(항목별 충족 기준)을 함께 쓴다. 분해는 합산을, 루브릭은 항목 판정 기준을 맡는다.",
                   "항목을 따로 물으면 약한 단서도 충족으로 보는 과충족이 생길 수 있다. v0에는 항목 판정이 없어 지금은 알 수 없다.",
                   "R만, D만, R+D를 나눠 보고 항목별 과충족과 놓침을 센다."),
            _chain("기술 분석이 긴 글에 2점 (0→2 9건, 1→2 11건)", "2순위",
                   "0→2 9건 중 7건은 정답 충족 항목이 환경 정보 하나뿐이고, 9건의 평균 본문 길이는 1,840자다. 읽은 표본 중 #26, #70은 측정 수치와 원인 분석이 길다. 1→2 11건은 모두 정답이 2개 충족인 경계 문항이다.",
                   "측정값, 코드 위치, 원인 분석을 재현 절차나 오류 로그로 센 것으로 추정한다. 프롬프트에는 무엇이 해당 항목이 아닌지가 없다.",
                   "",
                   "R 루브릭에 아닌 경우를 적는다. 예: 성능 수치와 코드 링크는 오류 문구가 아니고, 원인 분석은 재현 절차가 아니다.",
                   "제외 조건이 지나치면 실제 로그를 담은 글을 놓친다.",
                   "항목 판정이 생긴 뒤 steps와 error의 과충족을 본다."),
            _chain("2점을 1점으로 낮게 판정 (18건)", "2순위",
                   "18건 중 14건은 정답이 정확히 3개 충족이다. 정답에서 env는 18건 모두, steps는 15건, expected는 12건이 충족이다.",
                   "3개 이상이면 2점이라는 경계를 모른다. 경계에 있는 글은 항목 하나로 점수가 갈린다.",
                   "",
                   "위의 D와 R로 함께 줄 가능성이 있어 따로 추가할 기법은 없다.",
                   "",
                   "2점 재현율(v0 70.0%)이 오르는지 본다."),
        ],
        "skip": [["F Few-shot (먼저 쓰지 않음)", "예시로 규칙을 짐작하게 하는 것보다 규칙을 직접 적는 편이 원인에 맞다. R+D 뒤에 남는 경계 오류에서 확인한다."],
                 ["A 정보 부족 처리", "'근거가 없으면 미충족'은 과대 평가를 줄일 수 있지만 개수 규칙을 주지 않고, 루브릭과 역할이 겹친다."],
                 ["CoT, P 체이닝", "점수 규칙과 항목 기준이 없는 것이 먼저 풀 문제이고, 두 기법은 비용을 늘린다."]],
    },
    "extract": {
        "read": "읽은 범위: 증상 오답은 표본의 본문 앞부분(없음→기타 39건 중 12건, 기타→화면오류 12건 중 6건, 기타→응답없음 9건 중 5건). OS 오답 9건은 제목과 OS 단서 문장 검색 결과를 확인했다.",
        "chains": [
            _chain("'없음'과 '기타'를 구분하지 못함 (39건)", "1순위, 정답 기준 확인 필요",
                   "증상 오답 73건 중 39건이다. 39건 중 32건이 보안, 5건이 개선 요청이다. 39건 중 18건은 합성 데이터이고 실제 이슈는 21건이다(합성 22건 중 18건이 이 오답에 들어간다). 읽은 표본은 대부분 취약점 설명이나 제안이다. '없음' 재현율은 32.8%다.",
                   "v0 프롬프트는 증상이라는 말만 쓰고 '없음'이 언제인지 정의하지 않는다. 문제를 말하는 글이면 증상이 있다고 보고 '기타'를 고른 것 같다.",
                   "A(없으면 없음)는 방향은 맞지만 취약점 설명을 증상이 없는 글로 볼지는 알려 주지 않는다. Few-shot은 예시와 비슷한 글에만 통할 수 있다.",
                   "R 루브릭에 '없음'과 '기타'의 경계를 적는다. 단, 문구를 쓰기 전에 아래 위험의 정답 기준을 먼저 확정한다.",
                   "표본의 합성 문항 #189(승인 없이 명령 실행), #190(토큰이 주소창에 남음)은 겪은 동작을 적었는데 정답은 '없음'이다. 모델의 '기타'가 맞을 수 있다. 정답에 맞춰 프롬프트만 고치면 잘못된 기준을 학습시키게 된다.",
                   "해당 문항의 정답을 사람이 먼저 검토한다. 그 뒤 '없음→기타'와 '기타→없음'(v0 2건)을 합성과 실제로 나눠 함께 센다."),
            _chain("'기타'를 화면오류·응답없음으로 판정 (화면오류 12건, 응답없음 9건)", "2순위",
                   "화면오류로 간 표본에는 오래된 내용 표시(#63, #109), 잘못된 비교 결과(#108), 기능이 나타나지 않음(#44)이 있다. 응답없음으로 간 표본에는 느림과 높은 CPU 사용(#13, #34, #122)이 있다. 응답없음 정밀도는 28.6%다.",
                   "각 증상의 범위가 없다. 화면에서 보이는 잘못은 화면오류로, 느린 것은 응답없음으로 넓게 해석한 것 같다.",
                   "",
                   "R 루브릭. 화면오류는 그리기·배치·색처럼 보이는 모양의 문제로, 응답없음은 멈춤과 무반응으로 한정하고, 잘못된 결과와 단순한 느림은 기타라고 적는다.",
                   "화면에 있어야 할 것이 안 보이는 문제나 15초 멈춤을 적은 #70은 사람도 갈릴 수 있다. 좁게 쓰면 화면오류 재현율(v0 91.3%)이 떨어질 수 있다.",
                   "화면오류와 응답없음의 정밀도와 재현율을 함께 본다."),
            _chain("OS 정답이 '없음'인데 채움 (9건)", "3순위, 라벨 확인 먼저",
                   "단축키(#55 Cmd+Shift+H, #92 Cmd+Q), 기기 줄임말(#21 mbp), 특정 OS 기술 이름(#65 UIAutomation), 링크 속 경로(#67)에서 OS를 추정한 것으로 보인다. #127은 추정 근거를 확인하지 못했다. #165는 OS가 두 개다. #33과 #164는 본문에 Windows 11이 적혀 있어 정답 '없음'이 라벨 오류로 보인다.",
                   "무엇을 OS의 근거로 인정할지와 두 개일 때의 처리가 v0 프롬프트에 없다. 9건 중 2건은 모델이 아니라 정답의 문제로 보인다.",
                   "",
                   "라벨을 먼저 확인한다. 그다음 R 루브릭에 'OS 이름이 직접 적힌 경우만 인정하고 단축키·API·경로로 추정하지 않으며, 둘 이상이면 없음'을 적는다.",
                   "기기 이름(mbp, iPad)을 근거로 인정할지 기준을 정해야 한다.",
                   "라벨 확인 후 OS 오답을 다시 센다."),
        ],
        "skip": [["CoT, P 체이닝", "원인이 값의 정의가 없는 것이므로 정의를 먼저 준다."],
                 ["D 분해 (먼저 쓰지 않음)", "단서 문장을 적게 하면 근거 없는 OS 추정이 줄 수 있지만, '없음'과 '기타'의 기준은 주지 못한다."]],
    },
}


def _task(task, items):
    metas = [m for _, m in items]
    rows = _rows(V1 / f"{task}_{V0_ID}.json")
    if rows is None:
        return {"id": task, "title": TITLES[task], "ready": False}
    spec = P.make_spec(task, P.factor_dict())
    correct = [M.item_correct(task, r, m) for r, m in zip(rows, metas)]
    real = [i for i, m in enumerate(metas) if not m.get("synthetic")]
    if task == "classify":
        mats = [_matrix("분류 라벨", LABELS, [(m["cls"], _pred(task, r)) for r, m in zip(rows, metas)])]
        keys = [None]
    elif task == "score":
        mats = [_matrix("점수 (0~2)", ["0", "1", "2"], [(_gold(task, m), _pred(task, r)) for r, m in zip(rows, metas)])]
        keys = [None]
    else:
        mats = [_matrix("증상", SYMPTOMS, [(m["symptom"], _pred(task, r, "symptom")) for r, m in zip(rows, metas)]),
                _matrix("OS", OSES, [(m["os"], _pred(task, r, "os")) for r, m in zip(rows, metas)])]
        keys = ["symptom", "os"]

    errors = []
    for k, mat in zip(keys, mats):
        pairs = [(_gold(task, m, k), _pred(task, r, k), i) for i, (r, m) in enumerate(zip(rows, metas))]
        top = Counter((g, p) for g, p, _ in pairs if g != p).most_common(8)
        for (g, p), n in top:
            ex = [{"idx": i, "title": items[i][0].split("\n", 1)[0][:140], "synthetic": bool(metas[i].get("synthetic"))}
                  for gg, pp, i in pairs if gg == g and pp == p][:4]
            errors.append({"field": mat["name"], "gold": g, "pred": p, "n": n, "examples": ex})

    return {"id": task, "title": TITLES[task], "ready": True, "system": spec.system, "metrics": _summary(task, rows, metas),
            "metrics_real": _summary(task, [rows[i] for i in real], [metas[i] for i in real]), "n_real": len(real),
            "primary_ci": _ci(correct), "wrong": int(len(correct) - sum(correct)),
            "cost": M.cost_of(rows), "matrices": mats, "errors": errors, "advice": ADVICE[task]}


def build() -> dict:
    items = D.load_items()
    return {"model": MODEL, "n": len(items), "config_id": V0_ID, "tasks": [_task(t, items) for t in P.TASKS]}
