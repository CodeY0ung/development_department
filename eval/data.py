"""평가 데이터 로더: 골든셋 G1 200건과 점수·추출 라벨을 합쳐 (본문, 메타) 목록으로 돌려준다.

입력 글과 분류 정답은 data/vscode/golden_g1.jsonl(이슈 라벨에서 온 cls), 점수·추출 정답은 data/vscode/labels_g1.jsonl(직접 라벨링한 bits, os, symptom)이다.
세 과제가 같은 200건을 쓴다. 스크리닝 60건(클래스당 12건)은 results/vscode/screen_idx.json에 고정돼 있어 다시 뽑지 않는다.
"""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "vscode"
RESULTS = ROOT / "results" / "vscode"
SCREEN_IDX = RESULTS / "screen_idx.json"
LABELS = ["결함", "개선 요청", "성능·안정성", "접근성", "보안"]


def load_items() -> list[tuple[str, dict]]:
    gold = {json.loads(l)["idx"]: json.loads(l) for l in open(DATA / "golden_g1.jsonl", encoding="utf-8")}
    lab = {json.loads(l)["idx"]: json.loads(l) for l in open(DATA / "labels_g1.jsonl", encoding="utf-8")}
    items = []
    for i in sorted(gold):
        g, l = gold[i], lab[i]
        meta = {"idx": i, "id": g["id"], "cls": g["cls"], "bits": l["bits"], "os": l["os"],
                "symptom": l["symptom"], "synthetic": bool(g.get("synthetic"))}
        items.append((f"{g['summary']}\n{g['body']}", meta))
    return items


def screen_indices(items, n_per_class: int = 12, seed: int = 20261126) -> list[int]:
    """고정된 스크리닝 번호를 읽는다. 파일이 없을 때만 새로 뽑아 저장한다(바꾸면 저장된 응답과 어긋난다)."""
    if SCREEN_IDX.exists():
        return json.loads(SCREEN_IDX.read_text(encoding="utf-8"))
    rng = random.Random(seed)
    groups: dict[str, list[int]] = {}
    for i, (_, m) in enumerate(items):
        groups.setdefault(m["cls"], []).append(i)
    chosen = []
    for c in LABELS:
        pool = groups[c][:]
        rng.shuffle(pool)
        chosen += pool[:n_per_class]
    chosen = sorted(chosen)
    SCREEN_IDX.parent.mkdir(parents=True, exist_ok=True)
    SCREEN_IDX.write_text(json.dumps(chosen), encoding="utf-8")
    return chosen
