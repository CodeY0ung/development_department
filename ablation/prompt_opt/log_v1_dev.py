"""원래 프롬프트(v1)의 DEV 결과를 로그에 기록한다(캐시된 응답 사용). 선정 조합과 후보 5개."""
import rr
import versions as V
for task in ("cls", "scoring", "extract"):
    res = rr.dev(task, "v1", allc=True)
    V.log_result(task, "v1", 0, "dev_result", res, "원래 프롬프트 후보 5개 (개발용 데이터)")
V.render_md()
print("v1 기록 완료")
