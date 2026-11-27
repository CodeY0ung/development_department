"""새 판정 기준의 평가. 검증셋(data/vscode/v2/validation_v3.jsonl)을 쓴다.

프롬프트는 과제마다 버전이 따로 있고(prompts/rules/{과제}_{버전}.py), 평가 실행(r0, r1, ...) 하나는 그 조합 하나를 잰다.
새 실행은 바로 앞 실행의 조합에서 시작하고 --use로 바꿀 과제만 지정한다. 여러 과제를 한 번에 바꿔도 된다.
버전이 같은 과제는 저장된 응답을 그대로 써서 다시 호출하지 않는다.

실행: python -m eval.rules_eval run r1 --use score_defect=v1 --use symptom=v1 --note "변경 내용"
      python -m eval.rules_eval report r0      (저장된 응답으로 지표와 보고서만 다시 만든다)

두 가지를 함께 잰다.
  과제별   : 정답 유형으로 갈라 부른 결과. 그 프롬프트 자체의 성능이다(증상·결함 항목은 정답 결함, 기능 항목은 정답 기능 요청).
  전체 흐름: 모델이 분류한 유형으로 갈라 부른 결과. 서비스가 내는 결과다. 두 유형이 같으면 같은 응답을 함께 쓴다.
결과: results/vscode/rules/responses/{과제}_{버전}.json, runs/{실행}/{run,summary,analysis}.json, experiments.csv(누적), reports/{실행}.html
예전 기준의 평가(eval/ladder.py)와 정답도 지표도 달라 서로 비교하지 않는다.
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import llm_config  # noqa: E402
from eval.metrics import SPEED_CAP_P95_SEC, cost_of  # noqa: E402
from service import triage_rules as T  # noqa: E402

DATA = ROOT / "data" / "vscode" / "v2"
GOLD_VERSION = "validation_v6"   # 새 평가 실행이 쓰는 검증셋 정답 (지침 분류 v5, 증상 v5, 점수 v5)
BOUNDARY = "boundary_v3"         # 약점의 경계만 모은 글. 검증셋과 섞지 않고 따로 보고한다
OUT = ROOT / "results" / "vscode" / "rules"
WORKERS = 8
CHUNK = 24
MAX_ERROR_RATE = 0.2
TYPES = ["결함", "기능 요청", "질문·도움", "판단 불가"]
SYMPTOMS = ["비정상종료", "멈춤", "성능저하", "데이터손실", "표시·안내이상", "작업실패", "다르게동작", "기타", "판단불가"]
TAGS = ["접근성", "보안"]
GOLD_ROUTE = {"symptom": "결함", "score_defect": "결함", "score_feature": "기능 요청"}


def load_gold(version: str | None = None):
    return [json.loads(line) for line in open(DATA / f"{version or GOLD_VERSION}.jsonl", encoding="utf-8") if line.strip()]


def sha(prompt: T.Prompt) -> str:
    text = prompt.system + json.dumps(prompt.schema, ensure_ascii=False) + T.REMINDER
    if prompt.upstream:  # 체이닝하지 않는 버전의 해시는 그대로 둔다
        text += ",".join(prompt.upstream) + T.UPSTREAM_BLOCK
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def call_params(task):
    """응답에 영향을 주는 호출 설정. 설정이 다르면 저장된 응답을 같은 조건으로 보지 않는다."""
    p = llm_config.params_for(task)
    return {"max_tokens": p.max_tokens, "effort": p.effort}


def response_path(task, prompts, folder="responses"):
    """체이닝하는 버전은 앞 단계 버전이 다르면 입력이 다르므로 파일을 따로 둔다."""
    ver = prompts[task]
    suffix = "".join(f"__{u}-{prompts[u]}" for u in T.load(task, ver).upstream)
    return OUT / folder / f"{task}_{ver}{suffix}.json"


def load_store(task, prompts, folder="responses"):
    path = response_path(task, prompts, folder)
    return {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["rows"]} if path.exists() else {}


# ---------------------------------------------------------------- 실행

def runs() -> list[str]:
    """평가 실행 이름(r0, r1, ...)을 번호 순서로."""
    return sorted((p.parent.name for p in (OUT / "runs").glob("*/run.json")), key=lambda r: int(r[1:]))


def read_run(run):
    return json.loads((OUT / "runs" / run / "run.json").read_text(encoding="utf-8"))


def combination(base: dict, uses: list[str]) -> dict:
    """base 조합에서 uses("과제=버전")만 바꾼다."""
    prompts = dict(base)
    for use in uses:
        task, _, ver = use.partition("=")
        if task not in T.TASKS or not re.fullmatch(r"v\d+", ver):
            raise ValueError(f"--use는 과제=v번호 형식이다: {use}")
        if not (T.PROMPT_DIR / f"{task}_{ver}.py").exists():
            raise ValueError(f"프롬프트 파일이 없다: {task}_{ver}.py")
        prompts[task] = ver
    return prompts


def check_stored(path, task, digest):
    """저장된 응답이 지금과 같은 프롬프트, 모델, 호출 설정으로 만든 것인지 확인한다."""
    if not path.exists():
        return
    saved = json.loads(path.read_text(encoding="utf-8"))
    if saved["prompt_sha"] != digest:
        sys.exit(f"{path}: 저장된 응답과 프롬프트가 다릅니다. 프롬프트를 바꿨으면 새 버전을 만드세요.")
    if (saved["model"], saved["params"]) != (llm_config.MODEL, call_params(task)):
        sys.exit(f"{path}: 모델이나 호출 설정이 저장된 응답과 다릅니다. 설정을 바꾸면 결과를 따로 저장해야 합니다.")


def upstream_of(prompt, prompts, items, folder):
    """글 id -> 앞 단계 출력(과제 -> 응답). 앞 단계 응답이 없거나 실패한 글은 None."""
    stores = {u: load_store(u, prompts, folder) for u in prompt.upstream}
    return {r["id"]: {u: s[r["id"]]["data"] for u, s in stores.items()} if all(ok(s, r["id"]) for s in stores.values()) else None
            for r in items}


def run_task(task, prompts, items, client, folder="responses"):
    """대상 글 중 이 과제 버전의 응답이 없는 것만 부른다. 부른 건수를 돌려준다."""
    ver = prompts[task]
    prompt = T.load(task, ver)
    path, digest = response_path(task, prompts, folder), sha(prompt)
    check_stored(path, task, digest)
    store = load_store(task, prompts, folder)
    previous = upstream_of(prompt, prompts, items, folder)
    changed = [r["id"] for r in items if prompt.upstream and ok(store, r["id"]) and store[r["id"]]["upstream"] != previous[r["id"]]]
    if changed:
        sys.exit(f"{path}: 저장된 응답의 앞 단계 출력이 지금과 다릅니다({' '.join(changed[:5])}). 앞 단계를 다시 불렀으면 결과를 따로 저장해야 합니다.")
    todo = [r for r in items if r["id"] not in store or store[r["id"]]["pred"] == "ERR"]
    print(f"[{task} {ver}] 대상 {len(items)}건, 새 호출 {len(todo)}건", flush=True)
    if not todo:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)

    def one(row, warmup=False):
        base = {"id": row["id"], "workers": 1 if warmup else WORKERS}
        if prompt.upstream:
            base["upstream"] = previous[row["id"]]
        fail = {**base, "pred": "ERR", "data": None, "in_tok": 0, "out_tok": 0, "cache_read_tok": 0, "cache_write_tok": 0,
                "latency": 0.0, "calls": 0}
        if prompt.upstream and previous[row["id"]] is None:
            return {**fail, "error": "앞 단계 실패"}
        try:
            r = T.call(task, row["title"], row["body"], client, ver, upstream=previous[row["id"]])
        except Exception as e:  # noqa: BLE001
            return {**fail, "error": f"{type(e).__name__}: {e}"}
        return {**base, "pred": "ok", "data": r.data, "in_tok": r.in_tok, "out_tok": r.out_tok, "cache_read_tok": r.cache_read_tok,
                "cache_write_tok": r.cache_write_tok, "latency": r.latency, "calls": 1, "stop_reason": r.stop_reason}

    def save():
        chain = {"upstream_versions": {u: prompts[u] for u in prompt.upstream}} if prompt.upstream else {}
        path.write_text(json.dumps({"task": task, "version": ver, **chain, "model": llm_config.MODEL, "params": call_params(task),
                                    "prompt_sha": digest, "system": prompt.system, "schema": prompt.schema, "workers": WORKERS,
                                    "rows": [store[i] for i in sorted(store)]}, ensure_ascii=False, indent=1), encoding="utf-8")

    done = 0
    # 첫 호출 하나를 먼저 끝내 캐시를 만든다. 그러지 않으면 동시에 시작한 호출이 모두 캐시를 놓친다.
    groups = [todo[:1]] + [todo[a:a + CHUNK] for a in range(1, len(todo), CHUNK)]
    for n, part in enumerate(g for g in groups if g):
        if n == 0:
            outs = [one(part[0], warmup=True)]
        else:
            with ThreadPoolExecutor(max_workers=WORKERS) as pool:
                outs = list(pool.map(one, part))
        for o in outs:
            store[o["id"]] = o
        save()
        done += len(part)
        bad = [o for o in outs if o["pred"] == "ERR"]
        print(f"  {done}/{len(todo)} 완료, 이번 묶음 오류 {len(bad)}건", flush=True)
        if len(bad) > MAX_ERROR_RATE * len(outs):
            sys.exit(f"오류가 {MAX_ERROR_RATE:.0%}를 넘어 중단합니다. 첫 오류: {bad[0].get('error')}")
    return len(todo)


def targets(task, gold, classified):
    """정답 유형으로 갈라 부를 글과 모델 분류로 갈라 부를 글의 합집합."""
    kind = GOLD_ROUTE[task]
    return [r for r in gold if r["labels"]["type"] == kind or pred_type(classified, r["id"]) == kind]


# ---------------------------------------------------------------- 응답 읽기

def ok(store, i):
    return i in store and store[i]["pred"] == "ok"


def pred_type(classified, i):
    return classified[i]["data"]["type"] if ok(classified, i) else None


def pred_symptoms(store, i):
    return T.normalize_symptoms([s["label"] for s in store[i]["data"]["symptoms"]]) if ok(store, i) else []


def symptom_quote(item):
    return item["evidence"] if "evidence" in item else " | ".join(item["quotes"])


def pred_items(store, i, task):
    return T.parse_items(task, store[i]["data"]) if ok(store, i) else None


def flow(stores, i):
    """모델 분류로 갈랐을 때의 최종 결과. 필요한 응답이 하나라도 실패했으면 None."""
    cls = stores["classify"]
    kind = pred_type(cls, i)
    if kind is None:
        return None
    needed = (["symptom"] if kind == "결함" else []) + ([T.SCORE_TASK[kind]] if kind in T.SCORE_TASK else [])
    if any(not ok(stores[t], i) for t in needed):
        return None
    symptoms = pred_symptoms(stores["symptom"], i) if kind == "결함" else []
    items = pred_items(stores[T.SCORE_TASK[kind]], i, T.SCORE_TASK[kind]) if kind in T.SCORE_TASK else {}
    data = cls[i]["data"]
    return {"type": kind, "tags": sorted(T.tags_of(kind, data["accessibility"], data["security"], symptoms)),
            "symptoms": sorted(symptoms), "items": items, "score": T.compute_score(kind, items), "calls": ["classify"] + needed}


def gold_final(row):
    lab = row["labels"]
    return {"type": lab["type"], "tags": sorted(T.tags_of(lab["type"], "접근성" in lab["tags"], "보안" in lab["tags"], lab["symptoms"])),
            "symptoms": sorted(lab["symptoms"]), "items": lab["items"], "score": row["score"]}


# ---------------------------------------------------------------- 지표

def wilson(k, n, z=1.96):
    if not n:
        return [0.0, 0.0]
    p = k / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [max(0.0, mid - half), min(1.0, mid + half)]


def rate(flags):
    flags = list(flags)
    k, n = sum(flags), len(flags)
    return {"k": k, "n": n, "value": k / n if n else None, "ci": wilson(k, n)}


def prf(pairs):
    """pairs: (정답이 양성인가, 예측이 양성인가). 분모가 0인 값은 None이다."""
    tp = sum(g and p for g, p in pairs)
    fp = sum((not g) and p for g, p in pairs)
    fn = sum(g and not p for g, p in pairs)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
    return {"tp": tp, "fp": fp, "fn": fn, "support": tp + fn, "precision": precision, "recall": recall, "f1": f1}


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def classify_metrics(gold, cls):
    pred = {r["id"]: pred_type(cls, r["id"]) for r in gold}
    per_type = {t: prf([(r["labels"]["type"] == t, pred[r["id"]] == t) for r in gold]) for t in TYPES}
    tags = {}
    for tag, key in zip(TAGS, ("accessibility", "security")):
        tags[tag] = prf([(tag in r["labels"]["tags"], ok(cls, r["id"]) and cls[r["id"]]["data"][key]) for r in gold])
    exact = [ok(cls, r["id"]) and pred[r["id"]] == r["labels"]["type"] and
             all((tag in r["labels"]["tags"]) == cls[r["id"]]["data"][key] for tag, key in zip(TAGS, ("accessibility", "security")))
             for r in gold]
    return {"type_accuracy": rate(pred[r["id"]] == r["labels"]["type"] for r in gold),
            "type_macro_f1": mean(per_type[t]["f1"] or 0.0 for t in TYPES), "per_type": per_type, "tags": tags,
            "type_and_tags_exact": rate(exact),
            "confusion": [[sum(r["labels"]["type"] == g and pred[r["id"]] == p for r in gold) for p in TYPES] for g in TYPES]}


def symptom_metrics(rows, preds):
    """rows: 정답 결함 글. preds: id -> 예측 증상 목록."""
    per = {s: prf([(s in r["labels"]["symptoms"], s in preds[r["id"]]) for r in rows]) for s in SYMPTOMS}
    micro = prf([(s in r["labels"]["symptoms"], s in preds[r["id"]]) for r in rows for s in SYMPTOMS])
    exact = lambda sub: rate(set(preds[r["id"]]) == set(r["labels"]["symptoms"]) for r in sub)  # noqa: E731
    return {"exact_set": exact(rows), "exact_single": exact([r for r in rows if len(r["labels"]["symptoms"]) == 1]),
            "exact_multi": exact([r for r in rows if len(r["labels"]["symptoms"]) > 1]), "micro": micro,
            "macro_f1": mean(per[s]["f1"] for s in SYMPTOMS if per[s]["support"]), "per_label": per,
            "gold_mean_count": mean(len(r["labels"]["symptoms"]) for r in rows),
            "pred_mean_count": mean(len(preds[r["id"]]) for r in rows)}


def score_metrics(task, rows, store):
    names = list(T.ITEM_NAMES[task].values())
    preds = {r["id"]: pred_items(store, r["id"], task) for r in rows}
    per = {}
    for name in names:
        have = [(r["labels"]["items"][name], preds[r["id"]][name]) for r in rows if preds[r["id"]] is not None]
        per[name] = {"accuracy": rate(preds[r["id"]] is not None and preds[r["id"]][name] == r["labels"]["items"][name] for r in rows),
                     "met": prf(have), "missing": prf([(not g, not p) for g, p in have])}
    kind = GOLD_ROUTE[task]
    scores = {r["id"]: T.compute_score(kind, preds[r["id"]]) if preds[r["id"]] is not None else None for r in rows}
    return {"per_item": per, "items_exact": rate(preds[r["id"]] == r["labels"]["items"] for r in rows),
            "score_accuracy": rate(scores[r["id"]] == r["score"] for r in rows),
            "score_mae": mean(abs(scores[r["id"]] - r["score"]) for r in rows if scores[r["id"]] is not None),
            "missing_all": prf([(not r["labels"]["items"][n], not preds[r["id"]][n]) for r in rows if preds[r["id"]] is not None for n in names]),
            "score_confusion": [[sum(r["score"] == g and scores[r["id"]] == p for r in rows) for p in (0, 1, 2)] for g in (0, 1, 2)]}


def flow_metrics(gold, stores):
    finals = {r["id"]: flow(stores, r["id"]) for r in gold}
    golds = {r["id"]: gold_final(r) for r in gold}
    same = lambda i, key: finals[i] is not None and finals[i][key] == golds[i][key]  # noqa: E731
    whole = {r["id"]: all(same(r["id"], k) for k in ("type", "tags", "symptoms", "items")) for r in gold}
    scored = [r for r in gold if r["score"] is not None]
    return {"type_accuracy": rate(same(r["id"], "type") for r in gold),
            "symptoms_exact_all": rate(same(r["id"], "symptoms") for r in gold),
            "symptoms_exact_defects": rate(same(r["id"], "symptoms") for r in gold if r["labels"]["type"] == "결함"),
            "stability_tag": prf([("성능·안정성" in golds[r["id"]]["tags"], finals[r["id"]] is not None and "성능·안정성" in finals[r["id"]]["tags"]) for r in gold]),
            "score_accuracy_scored": rate(same(r["id"], "score") for r in scored),
            "score_exact_all": rate(same(r["id"], "score") for r in gold),
            "whole_issue_exact": rate(whole.values()),
            "whole_by_difficulty": {d: rate(whole[r["id"]] for r in gold if r["difficulty"] == d)
                                    for d in dict.fromkeys(r["difficulty"] for r in gold)}}


def critical_path(parts):
    """분류가 끝나야 둘째 단계가 시작되고, 앞 단계 출력을 받는 호출은 그 호출이 끝나야 시작된다. parts: 과제 -> 응답."""
    done = {}
    for task in (t for t in T.TASKS if t in parts):
        waits = [done[u] for u in ["classify", *(parts[task].get("upstream") or {})] if u in done]
        done[task] = parts[task]["latency"] + max(waits, default=0.0)
    return max(done.values())


def cost_speed(gold, stores):
    """과제별 호출의 비용·속도와, 글 하나의 전체 흐름의 비용·속도. 흐름 시간은 기다려야 하는 호출을 이은 가장 긴 경로다."""
    per_task = {}
    for task in T.TASKS:
        rows = list(stores[task].values())
        good = [r for r in rows if r["pred"] == "ok"]
        per_task[task] = {**cost_of(rows), "n": len(rows), "errors": len(rows) - len(good),
                          "cache_write_tok": mean(r["cache_write_tok"] for r in good),
                          "cache_read_share": sum(r["cache_read_tok"] for r in good) / max(1, sum(r["in_tok"] for r in good))}
    flows = []
    for r in gold:
        final = flow(stores, r["id"])
        if final is None:
            continue
        parts = {t: stores[t][r["id"]] for t in final["calls"]}
        flows.append({"pred": "ok", **{k: sum(p[k] for p in parts.values()) for k in ("in_tok", "out_tok", "cache_read_tok", "calls")},
                      "latency": critical_path(parts), "type": final["type"]})
    out = {"per_task": per_task, "flow": {**cost_of(flows), "n": len(flows),
                                          "within_cap": rate(f["latency"] <= SPEED_CAP_P95_SEC for f in flows),
                                          "by_type": {t: cost_of([f for f in flows if f["type"] == t]) for t in TYPES if any(f["type"] == t for f in flows)}}}
    return out


def errors_of(gold, stores):
    """오답 분석용: 글마다 틀린 항목과 모델이 적은 근거."""
    out = []
    for r in gold:
        i, lab, wrong = r["id"], r["labels"], []
        cls = stores["classify"]
        if ok(cls, i):
            data = cls[i]["data"]
            if data["type"] != lab["type"]:
                wrong.append({"task": "classify", "field": "유형", "gold": lab["type"], "pred": data["type"], "evidence": data["type_evidence"]})
            for tag, key in zip(TAGS, ("accessibility", "security")):
                if (tag in lab["tags"]) != data[key]:
                    wrong.append({"task": "classify", "field": tag, "gold": tag in lab["tags"], "pred": data[key], "evidence": data[f"{key}_evidence"]})
        if lab["type"] == "결함" and ok(stores["symptom"], i):
            got = pred_symptoms(stores["symptom"], i)
            if set(got) != set(lab["symptoms"]):
                wrong.append({"task": "symptom", "field": "증상", "gold": lab["symptoms"], "pred": got,
                              "evidence": " / ".join(f"{s['label']}: {symptom_quote(s)}" for s in stores["symptom"][i]["data"]["symptoms"])})
        task = T.SCORE_TASK.get(lab["type"])
        if task and ok(stores[task], i):
            got = pred_items(stores[task], i, task)
            for key, name in T.ITEM_NAMES[task].items():
                if got[name] != lab["items"][name]:
                    detail = {k: v for k, v in stores[task][i]["data"][key].items() if k != "met"}
                    wrong.append({"task": task, "field": name, "gold": lab["items"][name], "pred": got[name],
                                  "evidence": json.dumps(detail, ensure_ascii=False)})
        if wrong:
            out.append({"id": i, "difficulty": r["difficulty"], "title": r["title"], "wrong": wrong})
    return out


def metrics_of(gold, stores):
    by_kind = lambda kind: [r for r in gold if r["labels"]["type"] == kind]  # noqa: E731
    defects = by_kind("결함")
    return {"n": len(gold),
            "classify": classify_metrics(gold, stores["classify"]),
            "symptom": symptom_metrics(defects, {r["id"]: pred_symptoms(stores["symptom"], r["id"]) for r in defects}),
            "score_defect": score_metrics("score_defect", defects, stores["score_defect"]),
            "score_feature": score_metrics("score_feature", by_kind("기능 요청"), stores["score_feature"]),
            "flow": flow_metrics(gold, stores), "cost_speed": cost_speed(gold, stores), "errors": errors_of(gold, stores)}


def stores_of(prompts, folder="responses"):
    return {t: load_store(t, prompts, folder) for t in T.TASKS}


# ---------------------------------------------------------------- 직전 실행과 글별 비교

def parsed(task, store, i):
    """응답에서 판정만 꺼낸다. 실패한 호출은 None."""
    if not ok(store, i):
        return None
    if task == "classify":
        d = store[i]["data"]
        return (d["type"], d["accessibility"], d["security"])
    if task == "symptom":
        return tuple(sorted(pred_symptoms(store, i)))
    return tuple(pred_items(store, i, task).items())


def judge(gold, stores):
    """비교 단위 -> {글 id: 맞았는가}. 과제별은 정답 유형의 글에서, flow는 모든 글에서 잰다."""
    out = {}
    out["classify"] = {r["id"]: parsed("classify", stores["classify"], r["id"]) ==
                       (r["labels"]["type"], "접근성" in r["labels"]["tags"], "보안" in r["labels"]["tags"]) for r in gold}
    defects = [r for r in gold if r["labels"]["type"] == "결함"]
    out["symptom"] = {r["id"]: parsed("symptom", stores["symptom"], r["id"]) == tuple(sorted(r["labels"]["symptoms"])) for r in defects}
    for task, kind in (("score_defect", "결함"), ("score_feature", "기능 요청")):
        rows = [r for r in gold if r["labels"]["type"] == kind]
        preds = {r["id"]: pred_items(stores[task], r["id"], task) for r in rows}
        out[task] = {r["id"]: preds[r["id"]] == r["labels"]["items"] for r in rows}
        for name in T.ITEM_NAMES[task].values():
            out[f"{task}:{name}"] = {r["id"]: preds[r["id"]] is not None and preds[r["id"]][name] == r["labels"]["items"][name] for r in rows}
    finals = {r["id"]: flow(stores, r["id"]) for r in gold}
    out["flow"] = {r["id"]: finals[r["id"]] is not None and all(finals[r["id"]][k] == gold_final(r)[k]
                                                              for k in ("type", "tags", "symptoms", "items")) for r in gold}
    return out


def exact_p(fixed: int, broken: int) -> float:
    """짝지은 정확 검정(McNemar)의 양측 p. 판정이 바뀐 글이 없으면 1."""
    n = fixed + broken
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(fixed, broken) + 1)) / 2 ** n) if n else 1.0


def compare(gold, before, after):
    """같은 글, 같은 정답으로 두 응답 묶음을 비교한다."""
    a, b = judge(gold, before), judge(gold, after)
    out = {}
    for key in b:
        fixed = [i for i in b[key] if b[key][i] and not a[key][i]]
        broken = [i for i in b[key] if a[key][i] and not b[key][i]]
        out[key] = {"n": len(b[key]), "before": sum(a[key].values()), "after": sum(b[key].values()),
                    "fixed": fixed, "broken": broken, "p": exact_p(len(fixed), len(broken))}
    return out


def summarize(run):
    meta = read_run(run)
    gold = load_gold(meta["gold_version"])
    stores = stores_of(meta["prompts"])
    summary = {"run": run, "prompts": meta["prompts"], "new_calls": meta["new_calls"], "note": meta["note"],
               "gold_version": meta["gold_version"], "model": meta["model"], "workers": meta["workers"],
               "date": meta["date"], "speed_cap_p95_sec": SPEED_CAP_P95_SEC, **metrics_of(gold, stores)}
    order = runs()
    earlier = order[:order.index(run)]
    # 비교 대상은 바로 앞 실행과 첫 실행. 앞 실행의 응답도 이번 정답으로 다시 채점한다.
    summary["compare"] = [{"against": other, "prompts": read_run(other)["prompts"],
                           "tasks": compare(gold, stores_of(read_run(other)["prompts"]), stores)}
                          for other in dict.fromkeys(earlier[-1:] + earlier[:1])]
    (OUT / "runs" / run / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary


def run_boundary(run, client):
    """이 실행의 프롬프트 조합을 경계 글에서 잰다. 응답은 검증셋과 다른 폴더에 둔다."""
    meta = read_run(run)
    gold, prompts = load_gold(BOUNDARY), meta["prompts"]
    calls = {}
    for task in T.TASKS:
        items = gold if task == "classify" else targets(task, gold, load_store("classify", prompts, "responses_boundary"))
        calls[task] = run_task(task, prompts, items, client, "responses_boundary")
    stores = stores_of(prompts, "responses_boundary")
    out = {"run": run, "prompts": prompts, "gold_version": BOUNDARY, "model": meta["model"], "new_calls": calls, **metrics_of(gold, stores)}
    earlier = [r for r in runs()[:runs().index(run)] if (OUT / "runs" / r / "boundary.json").exists()]
    out["compare"] = [{"against": other, "tasks": compare(gold, stores_of(read_run(other)["prompts"], "responses_boundary"), stores)}
                      for other in dict.fromkeys(earlier[-1:] + earlier[:1])]
    (OUT / "runs" / run / "boundary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def run_repeat(run, client):
    """같은 프롬프트로 같은 글을 한 번 더 불러, 실행마다 생기는 변동을 잰다."""
    meta = read_run(run)
    gold, prompts, folder = load_gold(meta["gold_version"]), meta["prompts"], f"variance/{run}"
    for task in T.TASKS:
        original = load_store(task, prompts)
        run_task(task, prompts, [r for r in gold if r["id"] in original], client, folder)
    return variance_summary(run)


def variance_summary(run, gold_version=None):
    meta = read_run(run)
    gold_version = gold_version or meta["gold_version"]
    gold, prompts = load_gold(gold_version), meta["prompts"]
    first, second = stores_of(prompts), stores_of(prompts, f"variance/{run}")
    changed = {}
    for task in T.TASKS:
        ids = sorted(second[task])
        changed[task] = {"n": len(ids), "changed": [i for i in ids if parsed(task, first[task], i) != parsed(task, second[task], i)]}
    out = {"run": run, "gold_version": gold_version, "changed_predictions": changed, "tasks": compare(gold, first, second)}
    (OUT / "variance" / run / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def headline(s):
    """실험 기록과 화면에 쓰는 과제별 대표 지표."""
    c, y, d, f, w = s["classify"], s["symptom"], s["score_defect"], s["score_feature"], s["flow"]
    return [("classify", "유형 정확도", c["type_accuracy"]), ("classify", "유형+태그 완전 일치", c["type_and_tags_exact"]),
            ("symptom", "증상 목록 완전 일치", y["exact_set"]),
            ("score_defect", "결함 항목 4개 완전 일치", d["items_exact"]), ("score_defect", "결함 점수 정확도", d["score_accuracy"]),
            ("score_feature", "기능 항목 3개 완전 일치", f["items_exact"]), ("score_feature", "기능 점수 정확도", f["score_accuracy"]),
            ("flow", "전체 흐름 글 단위 완전 일치", w["whole_issue_exact"])]


def append_log(s):
    path = OUT / "experiments.csv"
    is_new = not path.exists()
    rows = []
    for task, name, r in headline(s):
        c = s["cost_speed"]["flow"] if task == "flow" else s["cost_speed"]["per_task"][task]
        prompt = " ".join(f"{t}={v}" for t, v in s["prompts"].items()) if task == "flow" else s["prompts"][task]
        rows.append({"date": s["date"], "run": s["run"], "prompt": prompt, "gold": s["gold_version"], "model": s["model"], "change": s["note"],
                     "task": task, "metric": name, "value": round(r["value"], 4), "k": r["k"], "n": r["n"],
                     "ci_lo": round(r["ci"][0], 4), "ci_hi": round(r["ci"][1], 4), "usd_per_1k": round(c["usd_per_1k"], 4),
                     "latency_p50": round(c["latency_p50"], 2), "latency_p95": round(c["latency_p95"], 2), "workers": s["workers"]})
    with open(path, "a", newline="", encoding="utf-8-sig" if is_new else "utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        if is_new:
            writer.writeheader()
        writer.writerows(rows)


def show(s):
    for task, name, r in headline(s):
        print(f"[{task}] {name} {r['k']}/{r['n']} = {r['value']:.3f}  95% [{r['ci'][0]:.3f}, {r['ci'][1]:.3f}]")
    for name, c in list(s["cost_speed"]["per_task"].items()) + [("flow", s["cost_speed"]["flow"])]:
        print(f"{name:13} ${c['usd_per_1k']:.3f}/1k  in {c['in_tok']:.0f} out {c['out_tok']:.0f}  p50 {c['latency_p50']:.1f}s p95 {c['latency_p95']:.1f}s")


def show_compare(title, tasks):
    print(f"--- {title}")
    for key, c in tasks.items():
        if ":" in key and not (c["fixed"] or c["broken"]):
            continue
        print(f"{key:24} {c['before']}/{c['n']} -> {c['after']}/{c['n']}  고침 {len(c['fixed'])} {' '.join(c['fixed'])} | "
              f"새 오답 {len(c['broken'])} {' '.join(c['broken'])} | p={c['p']:.3f}")


def main(argv):
    parser = argparse.ArgumentParser(prog="python -m eval.rules_eval")
    parser.add_argument("mode", choices=["run", "report", "boundary", "repeat"])
    parser.add_argument("run", help="평가 실행 이름 (r0, r1, ...)")
    parser.add_argument("--use", action="append", default=[], metavar="과제=버전", help="앞 실행의 조합에서 바꿀 프롬프트")
    parser.add_argument("--note", help="무엇을 바꿨는지")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"r\d+", args.run):
        parser.error("실행 이름은 r0, r1, ... 형식이다")
    folder = OUT / "runs" / args.run
    logged = (folder / "summary.json").exists()  # 이미 끝난 실행은 experiments.csv에 다시 적지 않는다
    if args.mode in ("boundary", "repeat"):
        if not (folder / "run.json").exists():
            parser.error(f"{args.run} 실행이 없다")
        if args.mode == "repeat":
            v = run_repeat(args.run, llm_config.get_client())
            for task, c in v["changed_predictions"].items():
                print(f"{task:13} 판정이 달라진 글 {len(c['changed'])}/{c['n']}: {' '.join(c['changed'])}")
            show_compare("다시 실행 vs 처음", v["tasks"])
        else:
            b = run_boundary(args.run, llm_config.get_client())
            show(b)
            for c in b["compare"]:
                show_compare(f"경계 글: {args.run} vs {c['against']}", c["tasks"])
        return
    if args.mode == "run":
        if (folder / "run.json").exists():  # 중단된 실행 이어 하기: 조합은 기록된 것을 쓴다
            meta = read_run(args.run)
            if args.use and combination(meta["prompts"], args.use) != meta["prompts"]:
                parser.error(f"{args.run}은 다른 조합으로 이미 기록됐다. 새 실행 이름을 쓴다")
        else:
            if not args.note:
                parser.error("--note가 필요하다")
            previous = runs()
            try:
                prompts = combination(read_run(previous[-1])["prompts"] if previous else T.CURRENT, args.use)
            except ValueError as e:
                parser.error(str(e))
            meta = {"run": args.run, "date": datetime.datetime.now().isoformat(timespec="seconds"), "note": args.note,
                    "model": llm_config.MODEL, "gold_version": GOLD_VERSION, "workers": WORKERS, "prompts": prompts, "new_calls": {}}

        def save_meta():
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

        save_meta()
        gold, client = load_gold(meta["gold_version"]), llm_config.get_client()
        for task in T.TASKS:
            items = gold if task == "classify" else targets(task, gold, load_store("classify", meta["prompts"]))
            meta["new_calls"][task] = meta["new_calls"].get(task, 0) + run_task(task, meta["prompts"], items, client)
            save_meta()
    s = summarize(args.run)
    if args.mode == "run" and not logged:
        append_log(s)
    show(s)
    for c in s["compare"]:
        show_compare(f"{args.run} vs {c['against']} (정답 {s['gold_version']})", c["tasks"])
    from eval import rules_report
    print("report:", rules_report.build(args.run))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
