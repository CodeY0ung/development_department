"""자동 채움: microsoft/vscode의 실제 이슈를 GitHub REST API로 가져온다(HTML을 긁지 않는다).

- 한 번 가져온 페이지는 10분 동안 메모리에 둔다(요청 한도 60회/시간, 토큰 없을 때 기준).
- 실패하면 저장된 샘플(풀에서 골든셋 제외)을 쓰고, source를 saved_sample로 알려 준다.
- 이메일과 @멘션은 가린다. 작성자 정보는 저장하지 않는다.
"""
import json
import logging
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from service.store import _golden_ids

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
POOL_PATH = ROOT / "data" / "vscode" / "pool.jsonl"
API = "https://api.github.com/repos/microsoft/vscode/issues"
MIN_BODY = 200
MAX_BODY = 8000
CACHE_SEC = 600
PAGES = 3
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
MENTION = re.compile(r"(?<![\w`])@[A-Za-z0-9][A-Za-z0-9-]{0,38}")

_cache: dict[int, tuple[float, list]] = {}


class Unavailable(Exception):
    pass


def scrub(text: str | None) -> str:
    return MENTION.sub("@user", EMAIL.sub("user@example.com", text or ""))[:MAX_BODY]


def _page(n: int) -> list:
    hit = _cache.get(n)
    if hit and time.time() - hit[0] < CACHE_SEC:
        return hit[1]
    query = urllib.parse.urlencode({"state": "all", "per_page": 50, "page": n, "sort": "created", "direction": "desc"})
    headers = {"User-Agent": "vscode-triage-demo", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{API}?{query}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.load(r)
    except (urllib.error.URLError, TimeoutError, ValueError) as e:  # HTTPError는 URLError의 하위 클래스
        raise Unavailable(f"GitHub 요청 실패: {e}") from e
    _cache[n] = (time.time(), data)
    return data


def saved_sample(reason: str | None = None) -> dict:
    golden = _golden_ids()
    rows = [json.loads(line) for line in open(POOL_PATH, encoding="utf-8")]
    cands = [r for r in rows if r["id"] not in golden and len(r.get("body") or "") >= MIN_BODY]
    if reason:
        log.info("저장된 샘플을 사용합니다: %s", reason)
    r = random.choice(cands)
    return {"source": "saved_sample", "number": r["id"], "title": r["summary"],
            "body": scrub(r["body"]), "url": r["url"]}


def sample() -> dict:
    """자동 채움용 이슈 하나. GitHub에서 무작위로 고르고, 안 되면 저장된 샘플을 준다."""
    golden = _golden_ids()
    try:
        cands = []
        for page in random.sample(range(1, PAGES + 1), 1):
            cands += [i for i in _page(page)
                      if "pull_request" not in i and i["number"] not in golden and len(i.get("body") or "") >= MIN_BODY]
        if not cands:
            raise Unavailable("조건에 맞는 이슈가 없습니다")
        i = random.choice(cands)
        return {"source": "github", "number": i["number"], "title": i["title"],
                "body": scrub(i["body"]), "url": i["html_url"]}
    except Unavailable as e:
        return saved_sample(reason=str(e))
