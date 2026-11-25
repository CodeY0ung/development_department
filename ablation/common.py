"""ablation 실험 공통 유틸: API 호출과 병렬 실행."""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from llm_config import MODEL, get_client  # noqa: E402


_client = None


def client():
    global _client
    if _client is None:
        _client = get_client()
    return _client


def text_call(system: str, user: str, max_tokens: int = 2048):
    t0 = time.time()
    r = client().messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(getattr(b, "text", "") or "" for b in r.content)
    return text, r.usage.input_tokens, r.usage.output_tokens, time.time() - t0


def tool_call(system: str, user: str, tool: dict, max_tokens: int = 1024):
    t0 = time.time()
    r = client().messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        tools=[tool],
        tool_choice={"type": "tool", "name": tool["name"]},
        messages=[{"role": "user", "content": user}],
    )
    use = next((b for b in r.content if b.type == "tool_use"), None)
    if use is None:
        raise RuntimeError("tool_use 블록이 없습니다.")
    return use.input, r.usage.input_tokens, r.usage.output_tokens, time.time() - t0


def parallel(fn, items, workers: int = 0):
    workers = workers or int(os.environ.get("EVAL_WORKERS", "24"))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, items))
