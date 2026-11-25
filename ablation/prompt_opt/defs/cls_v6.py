"""분류 라운드 5 (v6): v5에서 한 묶음만 고친다. DEV(197건) 선정 조합 기준.

v5 오답 26건 중 개선 요청->작업이 10건으로 최다. 이 중 4건(#12, #224, #278, #296)은 개발자나 확장용 API·함수·pref·설정을 새로 추가하는 글이다.
모델이 '개발자용이라 사용자에게 안 보인다'고 읽어 작업으로 내렸지만, 새 기능·옵션·API는 대상이 개발자여도 개선 요청이다(v4 규칙 문장과 일치).
v5에서 추가한 '개발 환경·내부 코드 정비는 작업' 문장과 구분되도록, 새 호출 지점(함수·pref·API)을 추가하는 것은 개선 요청이라고 명시한다.
"""
import importlib.util
import os

_spec = importlib.util.spec_from_file_location("cls_v5", os.path.join(os.path.dirname(__file__), "cls_v5.py"))
_v5 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_v5)

PARENT = "v5"
ROUND = 5
REASON = ("DEV: v5 오답 중 개선 요청->작업 10건, 그중 4건이 개발자용 API·함수·pref 추가. 새 함수·pref·API·설정을 추가하는 글은 "
          "대상이 개발자여도 개선 요청이라는 문장 한 줄과 예시 하나를 추가. 내부 정비(작업)와의 경계를 '새로 쓸 수 있는 것이 생기는가'로 둠.")

_R_OLD = "- Figma나 Tech spec 링크가 있어도"
assert _R_OLD in _v5.RUBRIC_V5
RUBRIC_V6 = _v5.RUBRIC_V5.replace(
    _R_OLD,
    "- 개발자나 확장 프로그램이 새로 쓸 수 있는 함수·API·pref·설정을 추가하는 글은 대상이 개발자여도 개선 요청이다 (내부 코드만 정리하고 새로 쓸 수 있는 것이 생기지 않으면 작업)\n" + _R_OLD)

_F_OLD = '- "여러 타일을 보여 주는 새 선택 화면을 지원하도록 템플릿을 확장한다." → 개선 요청'
assert _F_OLD in _v5.FEWSHOT_V5
FEWSHOT_V6 = _v5.FEWSHOT_V5.replace(
    _F_OLD,
    _F_OLD + '\n- "트리 뷰에 모두 펼치기·모두 접기 함수를 추가한다." → 개선 요청')

OVERRIDES = {"RUBRIC": RUBRIC_V6, "FEWSHOT": FEWSHOT_V6}
