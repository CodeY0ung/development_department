"""유사 예시 검색: 입력 이슈와 내용이 비슷한 과거 이슈와 그 라벨을 few-shot 예시로 골라 준다.

근거: arXiv 2603.11780에서 같은 개수(3개)의 예시라도 임베딩 유사도로 고르면 무작위로 고른 것보다 AUPRC가 0.357에서 0.468~0.476으로 올랐다(Table 7).
그 논문은 문장 임베딩(MiniLM, distilroberta, mpnet)을 썼다. 여기서는 임베딩 모델 없이 IDF 가중 TF-IDF 코사인 유사도를 쓴다(다른 점).
검색 대상 = data/vscode/pool.jsonl에서 골든셋(평가 입력)을 뺀 이슈. 평가 이슈가 예시로 새지 않는다.
라벨 균형을 맞추지 않고 유사도 순으로 고른다(같은 논문에서 클래스 균형 선택은 0.384로 나빴다).
"""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "data" / "vscode" / "pool.jsonl"
GOLDEN = ROOT / "data" / "vscode" / "golden_g1.jsonl"
SNIPPET = 360

_TOKEN = re.compile(r"[a-z][a-z0-9_.:-]{2,}")


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


@lru_cache(maxsize=1)
def _index():
    golden = {json.loads(l)["id"] for l in open(GOLDEN, encoding="utf-8")}
    docs = []
    for line in open(POOL, encoding="utf-8"):
        r = json.loads(line)
        if r["id"] in golden:
            continue
        toks = _tokens(r["summary"] + " " + r["summary"] + " " + r["body"])
        docs.append({"id": r["id"], "title": r["summary"], "snippet": " ".join(r["body"].split())[:SNIPPET],
                     "label": r["cls"], "tf": _tf(toks)})
    df: dict[str, int] = {}
    for d in docs:
        for t in d["tf"]:
            df[t] = df.get(t, 0) + 1
    n = len(docs)
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    for d in docs:
        d["vec"] = {t: (1 + math.log(c)) * idf[t] for t, c in d["tf"].items()}
        d["norm"] = math.sqrt(sum(v * v for v in d["vec"].values())) or 1.0
    return docs, idf


def _tf(tokens: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for t in tokens:
        out[t] = out.get(t, 0) + 1
    return out


def retrieve(text: str, k: int = 3) -> list[dict]:
    """text와 가장 비슷한 풀 이슈 k개: {title, snippet, label, score}."""
    docs, idf = _index()
    q = {t: (1 + math.log(c)) * idf[t] for t, c in _tf(_tokens(text)).items() if t in idf}
    qn = math.sqrt(sum(v * v for v in q.values())) or 1.0
    scored = []
    for d in docs:
        dot = sum(w * d["vec"].get(t, 0.0) for t, w in q.items())
        if dot > 0:
            scored.append((dot / (qn * d["norm"]), d))
    scored.sort(key=lambda x: -x[0])
    return [{"title": d["title"], "snippet": d["snippet"], "label": d["label"], "score": round(s, 3)} for s, d in scored[:k]]


def render_examples(text: str, k: int = 3) -> str:
    """유저 프롬프트에 넣을 <examples> 블록."""
    parts = []
    for e in retrieve(text, k):
        body = f"{e['title']}\n{e['snippet']}".replace("<", "(").replace(">", ")")
        parts.append(f"<example>\n<issue>{body}</issue>\n<label>{e['label']}</label>\n</example>")
    return "\n".join(parts)
