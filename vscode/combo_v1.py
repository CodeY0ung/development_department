"""VS Code 트랙 v1: 프롬프트 엔지니어링 기법 7개의 전수 조합(2^7 = 128개 x 3과제 = 384개).

기법(요인) 7개 — 세 과제(분류·점수·추출) 모두 같은 7개를 켜고 끈다.
  M  마크다운 프롬프트 템플릿 (끄면 같은 내용을 마크다운 기호 없이 평문으로)
  F  Few-shot 예시
  D  Decomposition (하위 질문으로 쪼개어 답한 뒤 종합)
  P  Prompt Chaining (호출 2번: 1단계 분석 -> 2단계 판정, 1단계 결과를 2단계 입력으로 잇는다)
  C  CoT (최종 답 전에 단계별 추론을 적게 함)
  R  Rubric (라벨·항목별 해당/제외 기준표)
  A  정보 부족 시 답변 불가 처리 (분류: 빈값, 점수: 근거 없으면 미충족, 추출: 없음)

과제별 D의 의미
  분류: 5개 라벨 각각에 대한 예/아니오 하위 질문 -> 종합. (P와 함께 켜면 하위 질문은 1단계 호출에서 답한다)
  점수: D=1이면 체크리스트 5개 항목을 각각 충족 판정(점수는 코드가 충족 개수로 계산), D=0이면 한 번에 0~2점을 직접 매긴다.
  추출: 단서 문장 찾기(OS 단서, 증상 단서)를 먼저 채우고 값을 정한다.
점수·추출 예시와 기준은 VS Code 이슈에 맞춰 새로 썼고 골든셋 문항에서 가져오지 않았다.
점수 항목은 asset을 뺀 5개(env, steps, expected, timing, error). 추출은 os, symptom만(asset_id는 VS Code 데이터에 없음).
"""
import itertools
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ablation"))
sys.path.insert(0, os.path.dirname(HERE))

from common import text_call, tool_call  # noqa: E402
from grid import Config  # noqa: E402
from llm_scoring_v2 import to_score  # noqa: E402

LABELS = ["결함", "개선 요청", "성능·안정성", "접근성", "보안"]
ITEMS = ["env", "steps", "expected", "timing", "error"]
OS_ENUM = ["Windows", "macOS", "Linux", "Android", "iOS", "기타", "없음"]
SYMPTOM_ENUM = ["크래시", "응답없음", "화면오류", "연결문제", "기타", "없음"]
FACTORS = ["R", "F", "D", "P", "C", "A", "M"]


def plain(md: str) -> str:
    out = []
    for line in md.splitlines():
        s = line.strip()
        if re.fullmatch(r"-{3,}", s):
            continue
        out.append(re.sub(r"^#+\s*", "", s).replace("**", "").replace("`", ""))
    return "\n".join(out)


def build(parts, md):
    text = "\n\n".join(p for p in parts if p)
    return text if md else plain(text)


# =============================================================== 분류

CLS_ROLE = """# 역할

너는 VS Code 저장소에 올라온 GitHub 이슈를 5개 라벨(결함, 개선 요청, 성능·안정성, 접근성, 보안) 중 정확히 하나로 분류하는 분류기다.
이슈 본문에 적힌 내용만 근거로 판단한다."""

CLS_LABEL_SIMPLE = "## 라벨\n\n라벨은 결함, 개선 요청, 성능·안정성, 접근성, 보안 중 하나다. 여러 라벨에 걸치면 보안 > 성능·안정성 > 접근성 > 결함 > 개선 요청 순으로 앞의 것을 고른다."

CLS_RUBRIC = """## 라벨 기준 (Rubric)

여러 라벨에 걸치면 보안 > 성능·안정성 > 접근성 > 결함 > 개선 요청 순서로 앞의 라벨을 고른다.

### 보안
- 해당: 취약점, Workspace Trust(신뢰) 우회, 자격 증명·토큰 노출, 임의 코드 실행, 권한 상승, 악성 저장소·확장으로 인한 위험, 보안 수정 공지
- 제외: 보안과 무관한 오류는 결함, 단순 기능 제안은 개선 요청

### 성능·안정성
- 해당: 느림, 지연, 높은 CPU·메모리 사용, 메모리 누수, 멈춤(freeze), 크래시, 확장 호스트·렌더러 비정상 종료처럼 속도와 안정성이 핵심
- 제외: 기능이 틀린 결과를 내는 문제는 결함, 보안 문제는 보안

### 접근성
- 해당: 스크린 리더, 키보드 탐색, 포커스 표시, 색 대비, ARIA, 고대비 모드, 알림·음성 안내 등 보조기술 사용에 관한 문제나 제안
- 제외: 접근성과 무관한 일반 오류는 결함, 일반 기능 제안은 개선 요청

### 결함
- 해당: 이미 있는 기능이 기대와 다르게 동작한다는 보고. 오류, 잘못된 결과·표시, 회귀(이전 버전에서는 됐는데 안 됨)
- 제외: 없는 기능을 새로 원하는 글은 개선 요청, 위의 특수 라벨에 해당하면 그 라벨

### 개선 요청
- 해당: 새 기능, 새 옵션, 동작·화면 변경, API 추가를 원하는 제안. 현재 동작이 의도된 것이어도 바꾸자는 글이면 포함
- 제외: 깨진 동작을 고치는 글은 결함, 위의 특수 라벨에 해당하면 그 라벨"""

CLS_FEWSHOT = """## 예시 (Few-shot)

### 결함
- "설정을 저장하고 다시 열면 값이 이전으로 돌아가 있어요." → 결함
- "탭을 닫으면 다른 파일의 변경 내용이 사라집니다." → 결함
- "1.90부터 검색 결과 개수가 실제 결과와 다르게 표시돼요." → 결함

### 개선 요청
- "터미널 탭 색을 사용자가 정할 수 있으면 좋겠어요." → 개선 요청
- "탐색기에서 최근에 연 파일만 보는 필터를 추가해 주세요." → 개선 요청
- "확장 API에 선택 영역 변경 이벤트를 추가해 주세요." → 개선 요청

### 성능·안정성
- "아주 큰 로그 파일을 열면 편집기가 몇 초씩 멈춰요." → 성능·안정성
- "확장 호스트가 시작하자마자 계속 종료됩니다." → 성능·안정성
- "채팅을 오래 쓰면 메모리 사용량이 계속 늘어납니다." → 성능·안정성

### 접근성
- "스크린 리더가 사이드바 항목이 접혔는지 펼쳐졌는지 읽어 주지 않아요." → 접근성
- "Tab 키로 이동할 때 현재 포커스가 어디인지 보이지 않습니다." → 접근성
- "고대비 테마에서 버튼 글자가 배경에 묻혀 보입니다." → 접근성

### 보안
- "신뢰하지 않는 폴더에서 설정 파일만으로 명령이 실행됩니다." → 보안
- "디버그 로그에 인증 토큰이 그대로 기록됩니다." → 보안
- "확장 이름에 넣은 마크다운 링크로 명령을 실행할 수 있습니다." → 보안"""

CLS_D = """## 하위 질문 (Decomposition)

이슈를 아래 하위 질문으로 쪼개어 각각 예/아니오와 근거 한 줄로 답한 뒤 종합한다.

- Q1. 보안 문제(취약점, 신뢰 우회, 자격 증명 노출, 임의 코드 실행)를 다루는가?
- Q2. 성능·안정성 문제(느림, 높은 자원 사용, 누수, 멈춤, 크래시)를 다루는가?
- Q3. 접근성(스크린 리더, 키보드, 포커스, 대비 등 보조기술) 문제를 다루는가?
- Q4. 이미 있는 기능이 기대와 다르게 동작한다는 보고인가?
- Q5. 새 기능이나 동작 변경을 요청하는 글인가?
- 종합: "예"인 질문 중 우선순위(보안 > 성능·안정성 > 접근성 > 결함 > 개선 요청)가 가장 높은 라벨을 고른다."""

CLS_COT = """## 추론 절차 (CoT)

답하기 전에 다음 순서로 단계별로 생각을 적는다.

1. 요지: 이슈가 무엇을 말하는지 한 문장으로 요약한다.
2. 대조: 요지를 5개 라벨의 기준에 하나씩 대조한다.
3. 선택: 우선순위를 고려해 가장 잘 맞는 라벨을 고르고, 근거가 되는 문장을 이슈에서 인용한다."""

CLS_A = """## 정보 부족 처리

- 이슈에서 무슨 내용인지 알 수 없거나 5개 라벨 중 어느 것인지 근거가 없으면 추측하지 말고 라벨을 빈값으로 답한다.
- 예: "이상해요."처럼 내용이 없는 글은 빈값이다. 애매하더라도 근거 문장이 있으면 라벨을 고른다."""

CLS_CHAIN_NOTE = """## 1단계 분석 결과 사용

이슈 원문과 함께 1단계 분석 결과가 주어진다. 분석 결과를 참고하되 원문과 어긋나면 원문을 따른다."""

CLS_S1_ROLE = """# 역할

너는 GitHub 이슈를 분류하기 전에 핵심 정보를 정리하는 분석가다. 분류는 하지 않는다."""

CLS_S1_FREE = """## 할 일

다음을 각각 한두 문장으로 정리한다.

1. 이슈가 말하는 문제나 요청
2. 사용자가 겪는 현상(오류, 느림, 멈춤, 보조기술 문제, 보안 위험 등)과 있다면 그 영향
3. 새 기능·동작 변경을 원하는지 여부"""


def cls_output(single_line):
    names = ", ".join(f"`{x}`" for x in LABELS)
    if single_line:
        return f"""## 출력 형식

- 설명 없이 `최종 라벨: <라벨 이름>` 한 줄만 답한다.
- 라벨 이름은 {names} 중 정확히 하나다."""
    return f"""## 출력 형식

- 위 절차의 내용을 자연어로 작성한다.
- 마지막 줄은 반드시 `최종 라벨: <라벨 이름>` 으로 끝낸다.
- 라벨 이름은 {names} 중 정확히 하나다."""


def cls_output_a(single_line):
    return cls_output(single_line) + "\n- 정보 부족 처리에 해당하면 `최종 라벨: 빈값` 으로 끝낸다."


def parse_final(text):
    for line in reversed(text.strip().splitlines()):
        s = line.replace("*", "").replace("`", "").strip()
        if s.startswith("최종 라벨:"):
            v = s.split(":", 1)[1].strip()
            if v in ("", "빈값"):
                return ""
            return v if v in LABELS else "?"
    return "?"


def cls_main_system(f):
    d_in_main = f["D"] and not f["P"]
    parts = [CLS_ROLE, CLS_RUBRIC if f["R"] else CLS_LABEL_SIMPLE]
    if f["F"]:
        parts.append(CLS_FEWSHOT)
    if d_in_main:
        parts.append(CLS_D)
    if f["C"]:
        parts.append(CLS_COT)
    if f["A"]:
        parts.append(CLS_A)
    if f["P"]:
        parts.append(CLS_CHAIN_NOTE)
    verbose = bool(f["C"] or d_in_main)
    parts.append(cls_output_a(not verbose) if f["A"] else cls_output(not verbose))
    return build(parts, f["M"])


def cls_stage1_system(f):
    return build([CLS_S1_ROLE, CLS_D if f["D"] else CLS_S1_FREE], f["M"])


# =============================================================== 점수

SC_ROLE = """# 역할

너는 VS Code 저장소 이슈의 정보 완성도를 판정하는 검수자다. 이슈가 개발자가 바로 조사할 수 있을 만큼 정보를 갖췄는지 0~2점으로 평가한다.
이슈 본문에 적힌 내용만 근거로 판단한다."""

SC_ITEMS_SIMPLE = """## 체크리스트 항목

- env: 환경 정보 (OS, 기기, VS Code 버전 등)
- steps: 재현 절차
- expected: 기대 동작과 실제 동작
- timing: 발생 시점이나 빈도
- error: 오류 문구나 로그"""

SC_RUBRIC = """## 체크리스트 기준 (Rubric)

- env: OS, 기기, VS Code·앱 버전 중 하나 이상이 구체적으로 적혀 있다. Insiders·Stable 같은 채널 이름만으로는 부족하다. OS가 있으면 충족으로 본다.
- steps: 문제를 재현하는 행동의 순서가 적혀 있다. 한 줄짜리 "열면 안 됨" 같은 서술은 충족이 아니다.
- expected: 기대한 정상 동작과 실제 동작의 대비가 드러난다. "Expected/Actual" 표기, "should", 이전 버전이나 다른 환경에서는 정상이었다는 서술이 해당한다. "동작하지 않는다"만 쓰면 충족이 아니다.
- timing: 언제부터(예: 1.90부터, 어제부터), 또는 얼마나 자주(항상, 가끔) 일어나는지 시간·빈도 표현이 있다. 단순 버전 번호만으로는 부족하다.
- error: 오류 문구, 오류 코드, 로그, 스택트레이스가 직접 적혀 있다. 증상 설명만으로는 부족하다.

## 점수 규칙

- 충족 3개 이상: 2점
- 충족 2개: 1점
- 충족 0~1개: 0점
- 기능 요청처럼 재현 정보가 필요 없는 글도 같은 기준으로 센다. 충족되는 항목이 없으면 0점이다."""

SC_FEWSHOT = """## 예시 (Few-shot)

- 이슈: "탭이 이상해요." → 충족 0개, 0점
- 이슈: "Windows 11, VS Code 1.95에서 파일을 저장하면 창이 꺼집니다." → env만 충족, 충족 1개, 0점
- 이슈: "macOS 14에서 터미널을 두 번 열면 입력이 안 됩니다. 1.93 업데이트 후부터 생겼어요." → env, timing 충족, 충족 2개, 1점
- 이슈: "Ubuntu 22.04, 1.96. 1) 폴더를 연다 2) 검색창에 정규식을 입력한다. Expected: 결과 표시, Actual: 아무것도 안 나옴. 오류: `Maximum call stack size exceeded`" → env, steps, expected, error 충족, 충족 4개, 2점
- 이슈: "탐색기 아이콘 크기를 설정에서 바꿀 수 있으면 좋겠습니다." → 충족 0개, 0점"""

SC_D_SIMPLE = """## 하위 질문 (Decomposition)

체크리스트 5개 항목을 각각 독립된 질문으로 보고 충족 여부와 근거를 판정한다. 점수는 직접 매기지 않고 충족 개수로 정해진다(3개 이상 2점, 2개 1점, 0~1개 0점)."""

SC_A = """## 정보 부족 처리

- 문의에 명시되지 않은 정보는 추측하지 않는다. 판단할 정보가 부족하면 충족이 아니라 미충족으로 둔다.
- 이슈 내용이 거의 없어 평가할 수 없으면 0점이다."""

SC_CHAIN_NOTE = """## 1단계 분석 결과 사용

이슈 원문과 함께 1단계 분석 결과가 주어진다. 분석 결과를 참고하되 원문과 어긋나면 원문을 따른다."""

SC_COT = """## 추론 절차 (CoT)

답하기 전에 단계별로 생각을 적는다.

1. 이슈에서 환경, 재현 절차, 기대/실제 대비, 시점·빈도, 오류 문구에 해당하는 문장을 찾는다.
2. 각 항목이 기준을 충족하는지 따진다.
3. 충족 개수를 센 뒤 점수 규칙에 맞춰 결론을 낸다."""

SC_S1_ROLE = """# 역할

너는 GitHub 이슈의 정보 완성도를 평가하기 전에 단서를 정리하는 분석가다. 점수는 매기지 않는다."""

SC_S1_FREE = """## 할 일

이슈에서 다음 단서를 찾아 문장 그대로 인용하며 정리한다. 없으면 "없음"이라고 적는다.

1. 환경(OS, 기기, 버전)
2. 재현 절차
3. 기대 동작과 실제 동작
4. 발생 시점이나 빈도
5. 오류 문구, 코드, 로그"""

SC_OUT_HOLISTIC_PLAIN = """## 출력 형식

- 설명 없이 마지막 줄에 `최종 점수: <0, 1, 2 중 하나>` 만 답한다."""

SC_OUT_HOLISTIC_VERBOSE = """## 출력 형식

- 위 절차의 내용을 자연어로 작성한다.
- 마지막 줄은 반드시 `최종 점수: <0, 1, 2 중 하나>` 로 끝낸다."""

SC_OUT_TOOL = """## 출력 형식

- submit_score 도구를 정확히 한 번 호출한다.
- 5개 항목 각각에 충족 여부(met)를 채운다."""


def make_score_tool(with_reasoning):
    props = {}
    if with_reasoning:
        props["reasoning"] = {"type": "string", "description": "항목별 판단 근거를 먼저 적는다."}
    for k in ITEMS:
        props[k] = {"type": "object", "properties": {"met": {"type": "boolean"}}, "required": ["met"]}
    return {"name": "submit_score", "description": "이슈의 체크리스트 5개 항목 판정 결과를 제출한다.",
            "input_schema": {"type": "object", "properties": props, "required": list(props)}}


def score_main_system(f):
    d = f["D"]
    d_in_main = d and not f["P"]
    parts = [SC_ROLE]
    if f["R"]:
        parts.append(SC_RUBRIC)
    else:
        parts.append(SC_ITEMS_SIMPLE + ("\n\n점수는 충족 개수로 정한다: 3개 이상 2점, 2개 1점, 0~1개 0점." if d else "\n\n정보가 충분할수록 높은 점수다. 점수는 0, 1, 2 중 하나다."))
    if d_in_main:
        parts.append(SC_D_SIMPLE)
    if f["F"]:
        parts.append(SC_FEWSHOT)
    if f["C"]:
        parts.append(SC_COT)
    if f["A"]:
        parts.append(SC_A)
    if f["P"]:
        parts.append(SC_CHAIN_NOTE)
    if d:
        parts.append(SC_OUT_TOOL + ("\n- reasoning 필드를 먼저 채운 뒤 항목을 판정한다." if f["C"] else ""))
    else:
        parts.append(SC_OUT_HOLISTIC_VERBOSE if f["C"] else SC_OUT_HOLISTIC_PLAIN)
    return build(parts, f["M"])


def score_stage1_system(f):
    body = SC_S1_FREE
    if f["D"]:
        body = SC_S1_FREE.replace("## 할 일", "## 하위 질문 (Decomposition)").replace(
            "이슈에서 다음 단서를 찾아", "5개 항목을 각각 독립된 질문으로 보고 이슈에서 단서를 찾아")
    return build([SC_S1_ROLE, body], f["M"])


def parse_score(text):
    m = re.findall(r"최종 점수\s*[:：]\s*\**\s*([012])", text)
    if m:
        return int(m[-1])
    m = re.search(r"(?<![~\d])([012])\s*점", text)
    return int(m.group(1)) if m else -1


# =============================================================== 추출

EX_ROLE = """# 역할

너는 VS Code 저장소 GitHub 이슈에서 사용 환경(os)과 사용자가 겪는 증상(symptom)을 추출하는 추출기다.
추출 결과는 submit_extract 도구로 제출한다. 이슈 본문에 적힌 내용만 근거로 한다."""

EX_FIELDS_SIMPLE = """## 추출 항목

- os: Windows / macOS / Linux / Android / iOS / 기타 / 없음
- symptom: 크래시 / 응답없음 / 화면오류 / 연결문제 / 기타 / 없음"""

EX_RUBRIC = """## 추출 기준 (Rubric)

### os
- 본문에 명시된 OS 한 가지만 쓴다. Windows / macOS / Linux / Android / iOS / 기타 / 없음.
- `Darwin`은 macOS다. Ubuntu, Fedora, Debian, Arch 같은 배포판과 WSL은 Linux다. iPhone·iPad·iPadOS는 iOS다. ChromeOS는 기타다.
- OS가 둘 이상 병기되어 있거나(예: Windows와 macOS 모두에서 발생) 본문에 OS가 없으면 없음이다.
- "VS Code Web", 브라우저 이름만 있고 OS가 없으면 없음이다.

### symptom
- 사용자가 겪는 증상 한 가지를 고른다.
- 크래시: 앱·창·프로세스가 꺼지거나 강제 종료되거나 비정상 종료한다
- 응답없음: 멈춤, 무한 로딩, 버튼·입력에 반응이 없다
- 화면오류: 화면이 깨지거나 비어 보이고, 글자·아이콘·색·레이아웃이 잘못 표시된다
- 연결문제: 서버·네트워크·원격 연결 실패, 타임아웃, 동기화 실패
- 기타: 위 네 가지는 아니지만 사용자가 겪는 문제(잘못된 동작, 오류 메시지, 느림 등)가 있다
- 없음: 겪는 증상이 없다. 새 기능 제안이나 보안 설명처럼 관찰된 증상이 없는 글이다"""

EX_A = """## 정보 부족 처리

- 본문에 명시되지 않은 항목은 추측하지 말고 없음으로 답한다.
- OS는 "VS Code를 쓰니까 Windows일 것"처럼 짐작하지 않는다. 본문에 OS나 기기 이름이 있을 때만 채운다."""

EX_FEWSHOT = """## 예시 (Few-shot)

- "Windows 11, VS Code 1.95. 파일을 저장하면 창이 갑자기 꺼집니다." → os Windows, symptom 크래시
- "Ubuntu 22.04에서 원격 SSH 연결이 계속 타임아웃으로 실패해요." → os Linux, symptom 연결문제
- "macOS Sonoma 14.5에서 사이드바 아이콘이 깨져 보입니다." → os macOS, symptom 화면오류
- "Ctrl+P를 누르면 검색창이 뜨지 않고 에디터가 먹통이 됩니다. (OS는 적혀 있지 않음)" → os 없음, symptom 응답없음
- "Windows와 macOS 둘 다에서 같은 설정이 저장되지 않아요." → os 없음(둘 이상 병기), symptom 기타
- "Linux에서 터미널 글꼴 크기를 따로 지정하는 옵션이 있으면 좋겠어요." → os Linux, symptom 없음"""

EX_D = """## 하위 질문 (Decomposition)

값을 정하기 전에 두 가지 하위 질문에 먼저 답한다.

- Q1. 사용 환경(OS·기기)을 알려 주는 문장이 있는가? 있다면 그 문장을 적는다. (os_clue)
- Q2. 사용자가 겪는 증상을 말하는 문장이 있는가? 있다면 그 문장을 적는다. (symptom_clue)
- 종합: 단서 문장을 바탕으로 os와 symptom 값을 정한다. 단서가 없으면 없음이다."""

EX_COT = """## 추론 절차 (CoT)

- reasoning 필드에 OS 단서, 증상 단서, 두 값을 정한 이유를 단계별로 적은 뒤 값을 채운다."""

EX_CHAIN_NOTE = """## 1단계 분석 결과 사용

이슈 원문과 함께 1단계 분석 결과가 주어진다. 분석 결과를 참고하되 원문과 어긋나면 원문을 따른다."""

EX_OUT = """## 출력 형식

- submit_extract 도구를 정확히 한 번 호출한다.
- os와 symptom을 모두 채운다."""

EX_S1_ROLE = """# 역할

너는 GitHub 이슈에서 추출에 필요한 단서를 정리하는 분석가다. 최종 값은 정하지 않는다."""

EX_S1_FREE = """## 할 일

다음을 문장 그대로 인용하며 정리한다. 없으면 "없음"이라고 적는다.

1. 사용 환경(OS, 기기, 버전)을 알려 주는 문장
2. 사용자가 겪는 증상(꺼짐, 멈춤, 화면 깨짐, 연결 실패, 기타 문제)을 말하는 문장"""


def make_extract_tool(D, C):
    props = {}
    if C:
        props["reasoning"] = {"type": "string"}
    if D:
        props["os_clue"] = {"type": "string", "description": "OS·기기 단서 문장. 없으면 없음"}
        props["symptom_clue"] = {"type": "string", "description": "증상 단서 문장. 없으면 없음"}
    props["os"] = {"type": "string", "enum": OS_ENUM}
    props["symptom"] = {"type": "string", "enum": SYMPTOM_ENUM}
    return {"name": "submit_extract", "description": "이슈에서 os와 symptom을 추출해 제출한다.",
            "input_schema": {"type": "object", "properties": props, "required": list(props)}}


def extract_main_system(f):
    d_in_main = f["D"] and not f["P"]
    parts = [EX_ROLE, EX_RUBRIC if f["R"] else EX_FIELDS_SIMPLE]
    if f["F"]:
        parts.append(EX_FEWSHOT)
    if d_in_main:
        parts.append(EX_D)
    if f["C"]:
        parts.append(EX_COT)
    if f["A"]:
        parts.append(EX_A)
    if f["P"]:
        parts.append(EX_CHAIN_NOTE)
    out = EX_OUT
    if f["C"]:
        out += "\n- reasoning 필드를 먼저 채운 뒤 나머지를 채운다."
    parts.append(out)
    return build(parts, f["M"])


def extract_stage1_system(f):
    return build([EX_S1_ROLE, EX_D.replace("두 가지 하위 질문에 먼저 답한다.", "두 가지 하위 질문에 답한다.") if f["D"] else EX_S1_FREE], f["M"])


# =============================================================== 조합 생성과 예측

def _cid(f):
    return "".join(f"{k}{f[k]}" for k in FACTORS)


def make_configs(task):
    cfgs = []
    for bits in itertools.product([0, 1], repeat=len(FACTORS)):
        f = dict(zip(FACTORS, bits))
        if task == "cls":
            main, s1, tool = cls_main_system(f), cls_stage1_system(f), None
        elif task == "scoring":
            main, s1 = score_main_system(f), score_stage1_system(f)
            tool = make_score_tool(bool(f["C"])) if f["D"] else None
        else:
            main, s1 = extract_main_system(f), extract_stage1_system(f)
            tool = make_extract_tool(bool(f["D"]), bool(f["C"]))
        cfgs.append(Config(task=task, cid=_cid(f), factors=f, system=main, tool=tool, meta={"stage1": s1}))
    return cfgs


def _stage1(cfg, inquiry):
    text, i, o, lat = text_call(cfg.meta["stage1"], inquiry, max_tokens=1200)
    user = f"## 이슈 원문\n\n{inquiry}\n\n## 1단계 분석 결과\n\n{text}"
    return user, i, o, lat


def _prep(cfg, inquiry):
    if cfg.factors["P"]:
        return _stage1(cfg, inquiry)
    return inquiry, 0, 0, 0.0


def predict_cls(cfg, inquiry):
    user, i1, o1, l1 = _prep(cfg, inquiry)
    text, i2, o2, l2 = text_call(cfg.system, user, max_tokens=2048)
    p = parse_final(text)
    pred = "?" if p == "?" else ([] if p == "" else [p])
    return {"pred": pred, "in_tok": i1 + i2, "out_tok": o1 + o2, "latency": l1 + l2, "raw": text}


def predict_scoring(cfg, inquiry):
    user, i1, o1, l1 = _prep(cfg, inquiry)
    f = cfg.factors
    if not f["D"]:
        text, i2, o2, l2 = text_call(cfg.system, user, max_tokens=2048)
        return {"pred": parse_score(text), "met": None, "in_tok": i1 + i2, "out_tok": o1 + o2,
                "latency": l1 + l2, "raw": text}
    ti, i2, o2, l2 = tool_call(cfg.system, user, cfg.tool, max_tokens=1500)
    met = {}
    for k in ITEMS:
        raw = ti.get(k)
        met[k] = bool(raw.get("met")) if isinstance(raw, dict) else bool(raw)
    return {"pred": to_score(sum(met.values())), "met": met, "in_tok": i1 + i2, "out_tok": o1 + o2,
            "latency": l1 + l2, "raw": str(ti)}


def predict_extract(cfg, inquiry):
    user, i1, o1, l1 = _prep(cfg, inquiry)
    ti, i2, o2, l2 = tool_call(cfg.system, user, cfg.tool, max_tokens=1500)
    pred = {"os": ti.get("os") or "없음", "symptom": ti.get("symptom") or "없음"}
    return {"pred": pred, "in_tok": i1 + i2, "out_tok": o1 + o2, "latency": l1 + l2, "raw": str(ti)}


PREDICT = {"cls": predict_cls, "scoring": predict_scoring, "extract": predict_extract}


if __name__ == "__main__":
    for t in ("cls", "scoring", "extract"):
        c = make_configs(t)
        print(t, len(c))
    c = [x for x in make_configs("cls") if x.cid == "R1F1D1P1C1A1M1"][0]
    print(c.system, "\n=====\n", c.meta["stage1"])
