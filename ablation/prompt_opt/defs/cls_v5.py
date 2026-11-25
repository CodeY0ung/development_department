"""분류 라운드 4 (v5): v4에서 한 묶음만 고친다. DEV(197건) 선정 조합 기준.

v4 오답 27건은 한쪽으로 몰리지 않고 흩어져 있고(개선 요청->작업 8, 작업->결함 6, 개선 요청->결함 5, 작업->개선 요청 5, 결함->개선 요청 3),
라벨 자체가 애매한 항목이 많다. 그래서 이번에는 가장 일관된 묶음 하나만 고친다.
작업->결함 6건(#72, #193, #230, #280, #284, #300)은 모두 개발 환경·빌드 도구·내부 코드 정비를 문제처럼 적은 글이다.
v3, v4에서 규칙을 크게 옮기며 오답이 반대편으로 쏠린 경험이 있어, 다른 규칙과 예시는 v4 그대로 둔다.
"""
import importlib.util
import os

_spec = importlib.util.spec_from_file_location("cls_v4", os.path.join(os.path.dirname(__file__), "cls_v4.py"))
_v4 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_v4)

PARENT = "v4"
ROUND = 4
REASON = ("DEV: v4 오답 27건이 흩어져 있어 큰 규칙 변경은 피하고, 가장 일관된 작업->결함 6건 묶음만 수정. "
          "개발 환경·빌드 도구·내부 코드 정비는 문제처럼 적혀 있어도 사용자가 겪는 증상이 없으면 작업이라는 문장과 예시 하나를 추가.")

_R_OLD = "- 제목에 Port bug, wpt-sync, [spike], Land strings가 있으면 본문이 오류처럼 보여도 작업이다"
assert _R_OLD in _v4.RUBRIC_V4
RUBRIC_V5 = _v4.RUBRIC_V4.replace(
    _R_OLD,
    _R_OLD + "\n- 개발 환경·빌드 도구·스토리북·패키지 설정·내부 코드 정비(반환값 검사 누락, 중복 제거, 번들 방식 변경)는 문제처럼 적혀 있어도 제품 사용자가 겪는 증상이 없으면 작업이다")

_F_OLD = '- "번역이 끝났으니 최종 문구로 화면의 문자열을 모두 맞춘다." → 작업'
assert _F_OLD in _v4.FEWSHOT_V4
FEWSHOT_V5 = _v4.FEWSHOT_V4.replace(
    _F_OLD,
    _F_OLD + '\n- "새 npm 버전에서 개발용 도구의 설치 스크립트가 막혀 개발 환경 설치가 안 된다. 허용 목록에 추가한다." → 작업')

OVERRIDES = {"RUBRIC": RUBRIC_V5, "FEWSHOT": FEWSHOT_V5}
