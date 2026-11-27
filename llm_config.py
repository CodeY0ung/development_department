"""LLM 설정의 단일 출처.

- 호출은 Claude Code 헤드리스 모드(`claude -p`)로 한다. API 키를 쓰지 않고, 로그인된 Claude Code 계정으로 인증한다.
- 기본 모델은 MODEL이다. 다른 Claude 모델은 `call(..., model=...)`로 지정할 수 있다(Claude가 아닌 모델은 오류).
  모델 ID는 이 파일에만 둔다.
- 프로젝트의 모든 LLM 호출은 `get_client()`가 돌려준 클라이언트를 사용해야 한다.
- 클라이언트는 `client.messages.create(...)`를 Anthropic SDK와 같은 모양으로 제공하므로 호출 코드는 그대로 쓴다.
  지원하는 것: system, messages(user 텍스트), 강제 도구 호출(tool_choice로 지정한 도구 하나).
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, replace
from types import SimpleNamespace

MODEL = "claude-haiku-5-5"
# MODEL의 정가(USD / 100만 토큰, 프롬프트 10만 토큰 이하 구간). 비용 환산에만 쓴다.
# 출처: https://platform.claude.com/docs/en/about-claude/pricing (2026-11-26 확인)
PRICE_USD_PER_MTOK = {"input": 0.10, "output": 0.50}
TIMEOUT_SEC = 300


@dataclass(frozen=True)
class CallParams:
    """호출 파라미터. 헤드리스 `claude -p`가 지원하는 것만 둔다.

    - max_tokens: 출력 토큰 상한 (CLAUDE_CODE_MAX_OUTPUT_TOKENS)
    - effort: 추론 강도 low|medium|high|None(기본값). 기법 비교에서는 같은 값으로 고정한다.
    - timeout_sec: 호출 하나의 제한 시간
    - retries: 실패(호출 오류, 구조화 출력 누락) 시 다시 시도하는 횟수
    temperature, top_p는 헤드리스 모드가 받지 않으므로 파라미터로 두지 않는다(요청하면 오류).
    """
    max_tokens: int = 1024
    effort: str | None = None
    timeout_sec: int = 120
    retries: int = 1


# 과제별 호출 파라미터의 단일 출처. 다른 파일에 max_tokens 같은 값을 흩어 두지 않는다.
TASK_PARAMS = {
    "classify": CallParams(max_tokens=3000),
    "score": CallParams(max_tokens=3000),
    "extract": CallParams(max_tokens=2500),
    "symptom": CallParams(max_tokens=3000),         # 새 기준: 증상 목록(멀티 라벨)
    "score_defect": CallParams(max_tokens=3000),    # 새 기준: 결함 정보 항목
    "score_defect_low": CallParams(max_tokens=3000, effort="low"),  # 실험: 추론 강도를 낮춘 결함 정보 항목(채택 전)
    "score_feature": CallParams(max_tokens=3000),   # 새 기준: 기능 요청 정보 항목
    "triage": CallParams(max_tokens=4000),          # 분류+점수+추출 합친 호출
    "analyze": CallParams(max_tokens=3000),         # 연쇄(Chaining) 1단계 분석
    "agent_step": CallParams(max_tokens=2500),      # 도구 호출 루프의 한 턴
    "answer": CallParams(max_tokens=2500),
    "default": CallParams(),
}


def params_for(task: str) -> CallParams:
    return TASK_PARAMS.get(task, TASK_PARAMS["default"])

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
        model = kwargs.get("model") or MODEL
        if not model.startswith("claude-"):
            raise ValueError(f"헤드리스 클라이언트는 Claude 모델만 호출합니다. 요청 모델: {model}")

        tools = kwargs.get("tools") or []
        choice = kwargs.get("tool_choice") or {}
        tool = None
        if tools:
            if choice.get("type") != "tool":
                raise NotImplementedError("헤드리스 클라이언트는 tool_choice로 도구 하나를 강제하는 호출만 지원합니다.")
            tool = next((t for t in tools if t["name"] == choice["name"]), None)
            if tool is None:
                raise ValueError(f"tool_choice가 가리키는 도구가 없습니다: {choice['name']}")

        cmd = [_claude_bin(), "-p", "--model", model, "--output-format", "stream-json", "--verbose",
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
            if kwargs.get("effort"):
                cmd += ["--effort", kwargs["effort"]]
            if kwargs.get("max_tokens"):
                env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(kwargs["max_tokens"])
            proc = subprocess.run(cmd, input=_prompt_of(kwargs["messages"]), capture_output=True, text=True,
                                  encoding="utf-8", timeout=kwargs.get("timeout") or TIMEOUT_SEC, cwd=_NEUTRAL_CWD, env=env)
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
        usage = SimpleNamespace(input_tokens=in_tok, output_tokens=u.get("output_tokens", 0),
                                cache_read_tokens=u.get("cache_read_input_tokens", 0),
                                cache_write_tokens=u.get("cache_creation_input_tokens", 0))
        if tool is not None:
            if out.get("structured_output") is None:
                raise RuntimeError("구조화 출력이 없습니다: " + str(out.get("result"))[:300])
            block = SimpleNamespace(type="tool_use", name=tool["name"], input=out["structured_output"])
        else:
            block = SimpleNamespace(type="text", text="".join(texts) or out.get("result", ""))
        return SimpleNamespace(content=[block], usage=usage, stop_reason=out.get("stop_reason"))


@dataclass
class LLMResult:
    """call()의 결과. data는 schema를 줬을 때 구조화 출력(dict), 안 줬을 때 None. text는 평문 응답."""
    data: dict | None
    text: str
    in_tok: int
    out_tok: int
    cache_read_tok: int
    cache_write_tok: int
    latency: float
    stop_reason: str | None = None


class HeadlessClient:
    """Anthropic SDK의 `client.messages.create`와 같은 모양을 제공하는 Claude Code 헤드리스 클라이언트.

    `call()`은 이 프로젝트의 표준 진입점이다: 시스템 프롬프트와 유저 프롬프트를 분리해서 받고,
    JSON Schema를 주면 구조화 출력으로 강제하며, 과제별 CallParams를 적용한다.
    """

    def __init__(self):
        self.messages = _Messages()

    def call(self, system: str, user: str, schema: dict | None = None, task: str = "default",
             params: CallParams | None = None, schema_name: str = "submit", model: str | None = None) -> LLMResult:
        p = params or params_for(task)
        kwargs = {"model": model or MODEL, "max_tokens": p.max_tokens, "effort": p.effort, "timeout": p.timeout_sec,
                  "system": system, "messages": [{"role": "user", "content": user}]}
        if schema is not None:
            tool = {"name": schema_name, "description": "결과를 이 스키마대로 제출한다.", "input_schema": schema}
            kwargs.update(tools=[tool], tool_choice={"type": "tool", "name": schema_name})
        last = None
        for attempt in range(p.retries + 1):
            t0 = time.time()
            try:
                r = self.messages.create(**kwargs)
            except Exception as e:  # noqa: BLE001  (재시도 대상: 호출 오류, 구조화 출력 누락)
                last = e
                continue
            block = r.content[0]
            return LLMResult(
                data=block.input if block.type == "tool_use" else None,
                text=getattr(block, "text", "") if block.type == "text" else "",
                in_tok=r.usage.input_tokens, out_tok=r.usage.output_tokens,
                cache_read_tok=r.usage.cache_read_tokens, cache_write_tok=r.usage.cache_write_tokens,
                latency=time.time() - t0, stop_reason=r.stop_reason)
        raise RuntimeError(f"LLM 호출 실패({task}, 재시도 {p.retries}회): {last}")


def get_client() -> HeadlessClient:
    """기본 모델이 MODEL인 헤드리스 클라이언트를 만든다."""
    return HeadlessClient()
