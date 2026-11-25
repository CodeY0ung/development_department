"""분류 라운드 6 (v7): v5·v6의 few-shot 예시가 개발용 문항을 베낀 것이어서 일반 예시로 교체한다. 규칙 문장은 v6 그대로.

v6 DEV 90.9%는 신뢰할 수 없다. 추가한 예시 '트리 뷰에 모두 펼치기·모두 접기 함수를 추가한다'가 DEV #224와 거의 같은 문장이고,
v5의 'npm 버전에서 개발용 도구 설치 스크립트가 막혀…'도 DEV #280과 같은 유형이다. 개발용 문항을 예시로 옮기면 개발용 점수만 오른다.
v7은 두 예시를 개발용 문항과 겹치지 않는 일반 예시로 바꿔 규칙 문장만의 효과를 본다.
"""
import importlib.util
import os

_spec = importlib.util.spec_from_file_location("cls_v6", os.path.join(os.path.dirname(__file__), "cls_v6.py"))
_v6 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_v6)

PARENT = "v6"
ROUND = 6
REASON = ("정정: v5(npm 예시)와 v6(트리 뷰 예시)의 few-shot이 DEV 문항 #280, #224와 거의 같아 DEV 점수가 부풀려졌다. "
          "두 예시를 DEV와 겹치지 않는 일반 예시로 교체하고 규칙 문장은 v6 그대로 유지해 규칙의 효과만 측정.")

FEWSHOT_V7 = _v6.FEWSHOT_V6
_old1 = '- "새 npm 버전에서 개발용 도구의 설치 스크립트가 막혀 개발 환경 설치가 안 된다. 허용 목록에 추가한다." → 작업'
_old2 = '- "트리 뷰에 모두 펼치기·모두 접기 함수를 추가한다." → 개선 요청'
assert _old1 in FEWSHOT_V7 and _old2 in FEWSHOT_V7
FEWSHOT_V7 = FEWSHOT_V7.replace(_old1, '- "린트 설정을 새 규칙에 맞게 바꾸면서 개발용 설정 파일의 옛 항목을 정리한다." → 작업')
FEWSHOT_V7 = FEWSHOT_V7.replace(_old2, '- "확장 프로그램이 읽을 수 있는 새 설정 값 조회 함수를 추가한다." → 개선 요청')

OVERRIDES = {"RUBRIC": _v6.RUBRIC_V6, "FEWSHOT": FEWSHOT_V7}
