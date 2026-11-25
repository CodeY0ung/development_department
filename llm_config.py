"""LLM 설정의 단일 출처.

- 호출은 Claude Code 헤드리스 모드(`claude -p`)로 한다. API 키를 쓰지 않고, 로그인된 Claude Code 계정으로 인증한다.
- 호출 모델은 항상 `claude-haiku-5-5`로 고정한다. 다른 모델을 요청하면 오류를 낸다.
- 프로젝트의 모든 LLM 호출은 `get_client()`가 돌려준 클라이언트를 사용해야 한다.
- 클라이언트는 `client.messages.create(...)`를 Anthropic SDK와 같은 모양으로 제공하므로 호출 코드는 그대로 쓴다.
  지원하는 것: system, messages(user 텍스트), 강제 도구 호출(tool_choice로 지정한 도구 하나).
"""
import json
import os
import shutil
import subprocess
import tempfile
from types import SimpleNamespace

MODEL = "claude-haiku-5-5"
TIMEOUT_SEC = 300

# 헤드리스 호출을 계정 로그인으로만 하도록, 키 환경변수는 자식 프로세스에 넘기지 않는다.
_STRIP_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
_NEUTRAL_CWD = tempfile.mkdtemp(prefix="claude_headless_")  # 프로젝트의 CLAUDE.md가 읽히지 않게 빈 폴더에서 실행한다.


def _claude_bin() -> str:
    path = shutil.which("claude")
    if not path:
        raise RuntimeError("claude 명령을 찾을 수 없습니다. Claude Code를 설치하고 로그인하세요 (claude 실행 후 /login).")
    return path


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") if isinstance(b, dict) else getattr(b, "text", "") for b in content)


def _system_of(system) -> str:
    if system is None:
        return ""
    return system if isinstance(system, str) else _text_of(system)


def _prompt_of(messages) -> str:
    if len(messages) == 1 and messages[0].get("role") == "user":
        return _text_of(messages[0]["content"])
    return "\n\n".join(f"[{m['role']}]\n{_text_of(m['content'])}" for m in messages)


class _Messages:
    def create(self, *args, **kwargs):
        requested = kwargs.get("model")
        if requested is not None and requested != MODEL:
            raise ValueError(f"이 프로젝트는 {MODEL}만 호출할 수 있습니다. 요청 모델: {requested}")

        tools = kwargs.get("tools") or []
        choice = kwargs.get("tool_choice") or {}
        tool = None
        if tools:
            if choice.get("type") != "tool":
                raise NotImplementedError("헤드리스 클라이언트는 tool_choice로 도구 하나를 강제하는 호출만 지원합니다.")
            tool = next((t for t in tools if t["name"] == choice["name"]), None)
            if tool is None:
                raise ValueError(f"tool_choice가 가리키는 도구가 없습니다: {choice['name']}")

        cmd = [_claude_bin(), "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose",
               "--tools", "", "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence"]
        sys_file = None
        system = _system_of(kwargs.get("system"))
        try:
            if system:
                # 긴 시스템 프롬프트가 명령줄 길이 제한에 걸리지 않게 파일로 넘긴다.
                with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
                    f.write(system)
                    sys_file = f.name
                cmd += ["--system-prompt-file", sys_file]
            if tool is not None:
                cmd += ["--json-schema", json.dumps(tool["input_schema"], ensure_ascii=False)]
            env = {k: v for k, v in os.environ.items() if k not in _STRIP_ENV}
            if kwargs.get("max_tokens"):
                env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(kwargs["max_tokens"])
            proc = subprocess.run(cmd, input=_prompt_of(kwargs["messages"]), capture_output=True, text=True,
                                  encoding="utf-8", timeout=TIMEOUT_SEC, cwd=_NEUTRAL_CWD, env=env)
        finally:
            if sys_file:
                try:
                    os.unlink(sys_file)
                except OSError:
                    pass

        # stream-json: 응답 텍스트가 사고 블록 때문에 여러 조각으로 나뉘면 마지막 조각만 `result`에 담기므로,
        # assistant 메시지의 텍스트 블록을 순서대로 모두 이어 붙인다.
        out, texts = None, []
        for line in proc.stdout.splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "assistant":
                texts += [b.get("text", "") for b in ev.get("message", {}).get("content", []) if b.get("type") == "text"]
            elif ev.get("type") == "result":
                out = ev
        if out is None:
            raise RuntimeError(f"claude 헤드리스 호출 실패(종료코드 {proc.returncode}): {(proc.stderr or proc.stdout)[:500]}")
        if out.get("is_error"):
            raise RuntimeError(f"claude 헤드리스 오류: {out.get('result') or out.get('subtype')}")

        u = out.get("usage", {})
        # 캐시로 읽거나 만든 입력 토큰도 입력으로 센다.
        in_tok = (u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0))
        usage = SimpleNamespace(input_tokens=in_tok, output_tokens=u.get("output_tokens", 0))
        if tool is not None:
            if out.get("structured_output") is None:
                raise RuntimeError("구조화 출력이 없습니다: " + str(out.get("result"))[:300])
            block = SimpleNamespace(type="tool_use", name=tool["name"], input=out["structured_output"])
        else:
            block = SimpleNamespace(type="text", text="".join(texts) or out.get("result", ""))
        return SimpleNamespace(content=[block], usage=usage, stop_reason=out.get("stop_reason"))


class HeadlessClient:
    """Anthropic SDK의 `client.messages.create`와 같은 모양을 제공하는 Claude Code 헤드리스 클라이언트."""

    def __init__(self):
        self.messages = _Messages()


def get_client() -> HeadlessClient:
    """항상 MODEL로만 호출하는 헤드리스 클라이언트를 만든다."""
    return HeadlessClient()
