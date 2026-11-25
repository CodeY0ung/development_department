"""추출 라운드 2 (v3): v2의 OS 규칙 오류 수정. DEV(175건) 선정 조합 기준.

DEV에서 v2의 OS 정확도가 v1 95.4% -> 78.9%로 떨어졌고(증상은 80.0% -> 86.3%로 개선), OS 오답 37건 중 35건이
'정답 OS가 있는데 없음으로 답함'이다. 원인: v2 규칙이 'User Agent 줄에만 있는 OS, 여러 OS 나열은 없음'이라고 했는데
라벨링 가이드(3장)는 '본문에 명시된 OS'(User Agent 줄 포함)를 정답으로 하고 'Firefox for Android는 Android'로 본다.
증상 오답(화면오류->기타 8건 등)은 v2의 화면오류 정의가 좁았던 탓.
"""

PARENT = "v2"
ROUND = 2
REASON = ("DEV: v2의 OS 정확도 95.4% -> 78.9% 하락 확인. 원인은 User Agent 줄과 제품명(Firefox for Android)의 OS를 인정하지 않은 v2 규칙이 "
          "라벨링 가이드와 어긋난 것. OS 규칙을 가이드에 맞게 되돌리되 앱·패키지 이름만으로 짐작하는 것은 계속 금지. "
          "증상은 화면오류 정의를 넓히고 증상 없는 개발 작업은 없음으로 유지.")

FIELDS_SECTION_V3 = """## 추출 항목

- asset_id: 자산 번호 (AST-숫자 형식). 없으면 없음.
- os: Windows / macOS / Linux / Android / iOS / 기타 / 없음. 본문(User Agent 줄 포함)에 OS가 직접 나타난 경우에 채운다.
- symptom: 크래시 / 응답없음 / 화면오류 / 연결문제 / 기타 / 없음. 사용자가 겪는 증상을 고른다."""

RUBRIC_V3 = """## 항목 기준

### os
- 본문 어디든 OS를 직접 알 수 있는 표기가 있으면 그 OS를 고른다. 제목, 본문, 재현 환경, User Agent 줄을 모두 본다.
  - Windows: "Windows 10", "Windows NT 10.0"
  - macOS: "macOS", "Mac OS X", "Macintosh", "Mac M1", "MacBook"
  - Linux: "Linux", "X11; Linux x86_64", Ubuntu·Fedora·Arch 같은 배포판
  - Android: "Android", "Firefox for Android", 스택트레이스의 android.* 패키지
  - iOS: iPhone, iPad, iOS
  - 기타: ChromeOS 등 위에 없는 OS
- 제목이나 본문이 말하는 OS와 User Agent 줄의 OS가 다르면 제목·본문이 말하는 OS를 고른다 (예: User Agent는 Linux인데 "Firefox for Android"라고 쓰여 있으면 Android).
- 영향받는(Affected) 플랫폼으로 같은 OS의 여러 버전만 적혀 있으면 그 OS다. 영향받는 OS가 서로 다른 둘 이상이면 없음이다. 영향받지 않는(Unaffected) 플랫폼에 적힌 OS는 세지 않는다.
- OS 이름이 한 번도 나오지 않고 앱·패키지·제품 이름(Fenix, Flatpak 등)에서 짐작해야만 하면 없음이다.

### symptom
- 크래시: 앱이 꺼지거나 강제 종료되거나 튕김
- 응답없음: 앱이나 창이 멈추고 입력에 반응하지 않음(프리즈, 무반응, 무한 로딩). 특정 버튼·메뉴만 동작하지 않는 것은 기타
- 화면오류: 화면에 보이는 모양이 틀림. 깨짐, 겹침, 잘림, 색·대비·위치 이상, 깜빡임, 있어야 할 요소가 안 보임, 잘못된 아이콘·글꼴·크기
- 연결문제: 서버·네트워크 연결 실패, 타임아웃, 동기화 실패, 로그인·계정 연결 실패, 인증서 오류
- 기타: 사용자가 겪는 증상이 있지만 위 넷에 해당하지 않음 (기능 오동작, 잘못된 결과·값, 느림, 설정이 반영되지 않음 등)
- 없음: 사용자가 겪는 증상이 없다. 빌드·린트·테스트·메타파일 정비 같은 개발 작업, 기능 요청, 질문"""

ABSENT_V3 = """## 없음 규칙

- 문의에 명시되지 않은 항목은 추측하지 않고 없음으로 둔다.
- os는 본문에 OS를 알 수 있는 표기(User Agent 줄 포함)가 있으면 채운다. 앱 이름이나 패키지 이름만으로 짐작하지는 않는다.
- 증상이 없는 개발 작업이면 symptom은 기타가 아니라 없음이다.
- asset_id는 AST-숫자 형식이 문장에 있을 때만 채운다."""

OVERRIDES = {"FIELDS_SECTION": FIELDS_SECTION_V3, "RUBRIC": RUBRIC_V3, "ABSENT": ABSENT_V3}
