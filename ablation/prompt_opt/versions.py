"""프롬프트 조각 버전 관리.

- 원본은 코드가 아니라 `ablation/prompt_versions/{task}/{version}/{조각이름}.txt` 스냅샷이다.
- 버전 폴더는 한 번 만들면 수정하지 않는다(파일은 읽기 전용으로 만든다). 새 변경은 새 버전으로 만든다.
- 각 버전 폴더에는 조각 전체가 들어 있고(자기완결), manifest.json에 부모 버전, 바뀐 조각, 조각별 sha256, 만든 시각을 적는다.
- `prompt_versions/log.jsonl`은 추가만 한다(한 줄에 JSON 하나). `VERSIONS.md`는 이 로그와 manifest에서 다시 만든다.
"""
import hashlib
import json
import os
import stat
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.dirname(HERE)
ROOT_V = os.path.join(AB, "prompt_versions")
LOG = os.path.join(ROOT_V, "log.jsonl")
MD = os.path.join(ROOT_V, "VERSIONS.md")


def _now():
    return datetime.now().isoformat(timespec="seconds")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def vdir(task, version):
    return os.path.join(ROOT_V, task, version)


def exists(task, version) -> bool:
    return os.path.exists(os.path.join(vdir(task, version), "manifest.json"))


def full_pieces(task, version) -> dict:
    """스냅샷에서 조각 전체를 읽는다."""
    d = vdir(task, version)
    man = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
    return {name: open(os.path.join(d, f"{name}.txt"), encoding="utf-8", newline="").read() for name in man["sha256"]}


def manifest(task, version) -> dict:
    return json.load(open(os.path.join(vdir(task, version), "manifest.json"), encoding="utf-8"))


def append_log(**kw):
    """로그에 한 줄을 덧붙인다. 기존 줄은 건드리지 않는다."""
    os.makedirs(ROOT_V, exist_ok=True)
    rec = {"시각": _now(), **kw}
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_log():
    return [json.loads(l) for l in open(LOG, encoding="utf-8")] if os.path.exists(LOG) else []


def create_version(task, version, pieces: dict, parent, round_no, reason, note="", dev_before=None):
    """새 버전 폴더를 만든다. 이미 있으면 오류(불변). pieces는 조각 전체."""
    d = vdir(task, version)
    if exists(task, version):
        raise FileExistsError(f"{task}/{version}은 이미 있다. 버전 폴더는 수정하지 않는다.")
    os.makedirs(d, exist_ok=True)
    prev = full_pieces(task, parent) if parent else {}
    shas = {}
    for name, text in pieces.items():
        p = os.path.join(d, f"{name}.txt")
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.chmod(p, stat.S_IREAD)
        shas[name] = sha(text)
    changed = sorted(n for n in pieces if (n not in prev) or sha(prev[n]) != shas[n]) if parent else sorted(pieces)
    man = {"task": task, "version": version, "parent": parent, "round": round_no, "created": _now(),
           "changed": changed, "sha256": shas, "reason": reason}
    mp = os.path.join(d, "manifest.json")
    json.dump(man, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.chmod(mp, stat.S_IREAD)
    append_log(과제=task, 라운드=round_no, 버전=version, 부모=parent, 이벤트="create", 바뀐조각=changed, 변경이유=reason,
               DEV결과=dev_before, TEST결과=None, 비고=note)
    return man


def overlay(task, parent, overrides: dict) -> dict:
    """부모 버전의 조각 전체에 overrides를 덮어쓴 조각 전체."""
    return {**full_pieces(task, parent), **overrides}


def log_result(task, version, round_no, kind, result, note=""):
    """DEV/TEST 결과나 선택 기록을 로그에 덧붙인다. kind: dev_result | select | test_result | note"""
    man = manifest(task, version)
    append_log(과제=task, 라운드=round_no, 버전=version, 부모=man["parent"], 이벤트=kind, 바뀐조각=man["changed"], 변경이유=None,
               DEV결과=result if kind in ("dev_result", "select") else None,
               TEST결과=result if kind == "test_result" else None, 비고=note)


def render_md():
    """log.jsonl과 manifest에서 VERSIONS.md를 다시 만든다(파생 파일)."""
    log = read_log()
    lines = ["# 프롬프트 조각 버전 기록", "",
             "원본은 `ablation/prompt_versions/{과제}/{버전}/{조각}.txt` 스냅샷이다(불변). 이 파일은 `log.jsonl`에서 다시 만든다.", ""]
    for task in ("cls", "scoring", "extract"):
        lines += [f"## {task}", ""]
        vers = []
        for rec in log:
            if rec["과제"] == task and rec["버전"] not in vers:
                vers.append(rec["버전"])
        lines += ["| 버전 | 부모 | 라운드 | 바뀐 조각 | 만든 시각 |", "|---|---|---|---|---|"]
        for v in vers:
            man = manifest(task, v)
            lines.append(f"| {v} | {man['parent'] or '-'} | {man['round']} | {', '.join(man['changed']) if man['parent'] else '(전체)'} | {man['created']} |")
        lines.append("")
        for v in vers:
            man = manifest(task, v)
            lines += [f"### {task} {v}", "", f"- 부모: {man['parent'] or '-'}, 라운드 {man['round']}", f"- 변경 이유: {man['reason']}", ""]
            for rec in log:
                if rec["과제"] != task or rec["버전"] != v or rec["이벤트"] == "create":
                    continue
                res = rec["DEV결과"] if rec["DEV결과"] is not None else rec["TEST결과"]
                tag = {"dev_result": "DEV", "select": "선택", "test_result": "TEST", "note": "비고"}.get(rec["이벤트"], rec["이벤트"])
                lines.append(f"- [{tag}] {rec['시각']} {rec['비고']}")
                if isinstance(res, dict):
                    for k, val in res.items():
                        lines.append(f"  - {k}: {val}")
            lines.append("")
    open(MD, "w", encoding="utf-8").write("\n".join(lines))
