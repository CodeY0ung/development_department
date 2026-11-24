"""LLM 설정의 단일 출처.

- API 키는 프로젝트 루트의 `.env`에서만 읽는다. 시스템 환경변수에 다른 키가 있어도 `.env`가 우선한다.
- 호출 모델은 항상 `claude-haiku-5-5`로 고정한다. 다른 모델을 요청하면 오류를 낸다.
- 프로젝트의 모든 LLM 호출은 `get_client()`가 돌려준 클라이언트를 사용해야 한다.
"""
import os
from pathlib import Path

import anthropic
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / ".env"

# 시스템 환경변수보다 .env를 우선한다.
load_dotenv(ENV_PATH, override=True)

MODEL = "claude-haiku-5-5"


def _api_key() -> str:
    key = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    if not key or "여기에" in key:
        raise RuntimeError(f"{ENV_PATH}에 ANTHROPIC_API_KEY를 설정하세요.")
    return key


def get_client() -> anthropic.Anthropic:
    """.env 키를 쓰고, 항상 MODEL로만 호출하는 클라이언트를 만든다."""
    client = anthropic.Anthropic(api_key=_api_key())
    original_create = client.messages.create

    def create(*args, **kwargs):
        requested = kwargs.get("model")
        if requested is not None and requested != MODEL:
            raise ValueError(f"이 프로젝트는 {MODEL}만 호출할 수 있습니다. 요청 모델: {requested}")
        kwargs["model"] = MODEL
        return original_create(*args, **kwargs)

    client.messages.create = create
    return client
