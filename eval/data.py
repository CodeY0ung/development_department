"""평가 데이터 로더: 골든셋 G1 200건과 점수·추출 라벨을 합쳐 (본문, 메타) 목록으로 돌려준다.

입력 글과 분류 정답은 data/vscode/golden_g1.jsonl(이슈 라벨에서 온 cls), 점수·추출 정답은 data/vscode/labels_g1.jsonl(직접 라벨링한 bits, os, symptom)이다.
세 과제가 같은 200건을 쓴다. 스크리닝 60건(클래스당 12건)은 results/vscode/screen_idx.json에 고정돼 있어 다시 뽑지 않는다.
"""
import json
import os
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "vscode"
RESULTS = ROOT / "results" / "vscode"
SCREEN_IDX = RESULTS / "screen_idx.json"
LABELS = ["결함", "개선 요청", "성능·안정성", "접근성", "보안"]
# 정답 버전. g1은 원본 파일 그대로다. g2는 corrections_g2.jsonl을, g3(기본)는 그 위에 corrections_g3.jsonl을 덧씌운다.
# 원본 파일과 지난 버전의 수정 파일은 고치지 않는다. GOLD_VERSION=g1 또는 g2로 예전 정답을 재현한다.
# 정답 버전이 다른 결과끼리는 직접 비교하지 않는다.
CORRECTIONS = DATA / "corrections_g2.jsonl"
GOLD_VERSIONS = ("g1", "g2", "g3")
GOLD_VERSION = os.environ.get("GOLD_VERSION", "g3")


def apply_corrections(metas: dict[int, dict], gold_version: str) -> None:
    """gold_version까지의 수정 파일을 차례로 덧씌운다. old가 직전 값과 다르면 멈춘다."""
    for layer in GOLD_VERSIONS[1:GOLD_VERSIONS.index(gold_version) + 1]:
        with open(DATA / f"corrections_{layer}.jsonl", encoding="utf-8") as f:
            for line in f:
                c = json.loads(line)
                meta = metas[c["idx"]]
                if meta["id"] != c["id"] or meta[c["field"]] != c["old"]:
                    raise ValueError(f"정답 수정 {layer} #{c['idx']} {c['field']}: 직전 정답과 맞지 않는다")
                meta[c["field"]] = c["new"]


def load_items(gold_version: str | None = None) -> list[tuple[str, dict]]:
    version = gold_version or GOLD_VERSION
    if version not in GOLD_VERSIONS:
        raise ValueError(f"알 수 없는 정답 버전: {version}")
    gold ={json.loads(l)["idx"]: json.loads(l) for l in open(DATA / "golden_g1.jsonl", encoding="utf-8")}
    lab = {json.loads(l)["idx"]: json.loads(l) for l in open(DATA / "labels_g1.jsonl", encoding="utf-8")}
    items = []
    for i in sorted(gold):
        g, l = gold[i], lab[i]
        meta = {"idx": i, "id": g["id"], "cls": g["cls"], "bits": l["bits"], "os": l["os"],
                "symptom": l["symptom"], "synthetic": bool(g.get("synthetic"))}
        items.append((f"{g['summary']}\n{g['body']}", meta))
    apply_corrections({m["idx"]: m for _, m in items}, version)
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
