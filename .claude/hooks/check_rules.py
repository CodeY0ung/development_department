"""PostToolUse hook: 파이썬 파일을 고칠 때 CLAUDE.md의 LLM 호출 규칙을 어겼는지 바로 알려 준다.

규칙(llm_config.py 밖에서 금지):
  1. 모델 ID 하드코딩("claude-haiku-5-5" 등)
  2. anthropic SDK 직접 사용(import anthropic, anthropic.Anthropic())
  3. `claude` 명령을 subprocess로 직접 실행
  4. max_tokens 숫자를 직접 적기 (호출 파라미터는 llm_config.TASK_PARAMS가 단일 출처)
위반이면 종료 코드 2와 설명을 내보내 Claude가 바로 고치게 한다.
"""
import json
import re
import sys

RULES = [
    (re.compile(r"claude-(haiku|sonnet|opus|fable)-\d"), "모델 ID를 하드코딩하지 않는다. 모델은 llm_config.MODEL에만 둔다."),
    (re.compile(r"^\s*(import anthropic|from anthropic import)|anthropic\.Anthropic\(", re.M), "anthropic SDK를 직접 쓰지 않는다. llm_config.get_client()를 쓴다."),
    (re.compile(r"subprocess\.[a-z_]+\(\s*\[\s*[\"']claude[\"']"), "claude 명령을 직접 실행하지 않는다. llm_config.get_client()를 쓴다."),
    (re.compile(r"max_tokens\s*=\s*\d+"), "max_tokens를 직접 적지 않는다. llm_config.TASK_PARAMS에서 과제별로 정한다."),
]


def main() -> int:
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    path = (payload.get("tool_input") or {}).get("file_path", "")
    norm = path.replace("\\", "/")
    if not norm.endswith(".py") or norm.endswith("llm_config.py") or "/.claude/" in norm:
        return 0
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return 0
    # 문서 링크(URL) 안의 문자열(예: .../prompting-claude-haiku-5-5)은 모델 지정이 아니므로 검사에서 뺀다. 글자 수는 유지해 줄 번호가 맞게 한다.
    text = re.sub(r"https?://[^\s\"')]+", lambda m: " " * len(m.group(0)), text)
    problems = []
    for rx, msg in RULES:
        for m in rx.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            problems.append(f"{norm}:{line}: {msg}")
    if problems:
        print("LLM 호출 규칙 위반 (CLAUDE.md):\n" + "\n".join(problems), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
