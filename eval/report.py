"""평가 한 번의 보고서(HTML 한 장). 저장된 요약과 experiments.csv만 읽고 모델을 호출하지 않는다.

실행: python -m eval.report guide
결과: results/vscode/ladder/reports/{버전}.html  (이 파일을 아티팩트로 올린다)
"""
import csv
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eval import ladder as L  # noqa: E402

NAMES = {"classify": "분류", "extract": "추출", "score": "점수"}
PRIMARY_LABEL = {"acc": "정확도", "qwk": "QWK", "acc_os_and_symptom": "OS+증상 동시"}


def _rows(ver):
    path = L.OUT / "experiments.csv"
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if r["version"] == ver]


def _f(v, d=3):
    try:
        return f"{float(v):.{d}f}"
    except (TypeError, ValueError):
        return "-"


def build(ver: str) -> Path:
    summary_path = L.OUT / f"{ver}_summary.json"
    if not summary_path.exists():
        sys.exit(f"{ver} 결과가 없습니다. 먼저 python -m eval.ladder run {ver} --note \"...\" 를 실행하세요.")
    s = json.loads(summary_path.read_text(encoding="utf-8"))
    csv_rows = _rows(ver)
    latest = {}
    for r in csv_rows:  # 같은 과제는 마지막 실행의 줄을 쓴다
        latest[r["task"]] = r
    change = next(iter(latest.values()))["change"] if latest else ""
    date = next(iter(latest.values()))["date"] if latest else ""

    task_rows = []
    for task in ("classify", "extract", "score"):
        t = s["tasks"][task]
        key = t["primary"]
        c = t["cost_new"]
        ci = "재사용" if t["reused_v0"] else f"[{t['diff_ci'][0]:+.3f}, {t['diff_ci'][1]:+.3f}]"
        task_rows.append(
            f"<tr><td>{NAMES[task]}</td><td>{PRIMARY_LABEL.get(key, key)}</td>"
            f"<td class='n'>{_f(t['v0'][key])}</td><td class='n'>{_f(t['new'][key])}</td>"
            f"<td class='n'>{t['diff']:+.3f}</td><td class='n'>{ci}</td>"
            f"<td class='n'>{len(t['fixed'])}</td><td class='n'>{len(t['broken'])}</td>"
            f"<td class='n'>{t['errors']}</td><td class='n'>${c['usd_per_1k']:.3f}</td>"
            f"<td class='n'>{c['latency_p50']:.1f}</td><td class='n'>{c['latency_p95']:.1f}</td></tr>"
        )
    flow = s["flow_new"]
    cap = "충족" if s["speed_cap_met"] else "초과"
    doc = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>평가 보고서 · {html.escape(ver)}</title>
<style>
body {{ margin: 0; padding: 32px 16px 56px; background: #f6f5f1; color: #1b1d21; font: 15px/1.6 Pretendard, "Malgun Gothic", system-ui, sans-serif; }}
main {{ max-width: 980px; margin: 0 auto; }}
h1 {{ font-size: 26px; margin: 0 0 6px; letter-spacing: -0.02em; }}
h2 {{ font-size: 17px; margin: 28px 0 10px; }}
.meta {{ color: #5b6068; font-size: 14px; }}
.box {{ background: #fff; border: 1px solid #e3e0d8; border-radius: 10px; padding: 16px 18px; margin-top: 14px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
th, td {{ padding: 8px 10px; border-top: 1px solid #ebe8e0; text-align: left; }}
th {{ color: #5b6068; font-weight: 600; font-size: 13px; }}
td.n, th.n {{ text-align: right; font-variant-numeric: tabular-nums; }}
.note {{ color: #5b6068; font-size: 13px; }}
</style></head>
<body><main>
<p class="meta">평가 보고서 · {html.escape(date)}</p>
<h1>버전 {html.escape(ver)} 평가 결과</h1>
<p class="meta">{html.escape(change)}</p>
<p class="meta">모델 {html.escape(s.get('model', 'claude-haiku-5-5'))} · 골든셋 200건(합성 22건 포함) · 정답 버전 {html.escape(s.get('gold_version', 'g1'))} · 기준 v0(기법 없음)과 같은 200건에서 짝지어 비교</p>

<div class="box">
<h2>과제별 결과</h2>
<table>
<thead><tr><th>과제</th><th>대표 지표</th><th class="n">v0</th><th class="n">{html.escape(ver)}</th><th class="n">차이</th><th class="n">95% 구간</th>
<th class="n">고침</th><th class="n">새 오답</th><th class="n">오류</th><th class="n">1,000건 비용</th><th class="n">p50 (초)</th><th class="n">p95 (초)</th></tr></thead>
<tbody>{''.join(task_rows)}</tbody>
</table>
<p class="note">구간은 문항을 바꿔 뽑을 때의 흔들림만 반영한다. 다시 실행했을 때의 변동은 반영하지 않으므로, 구간이 0을 벗어나도 효과로 단정하지 않는다.</p>
</div>

<div class="box">
<h2>전체 흐름 (세 단계 합)</h2>
<table>
<thead><tr><th class="n">1,000건 비용 (정가 환산)</th><th class="n">p50 (초)</th><th class="n">p95 (초)</th><th>속도 상한 {s['speed_cap_p95_sec']}초</th></tr></thead>
<tbody><tr><td class="n">${flow['usd_per_1k']:.3f}</td><td class="n">{flow['latency_p50']:.1f}</td><td class="n">{flow['latency_p95']:.1f}</td><td>{cap}</td></tr></tbody>
</table>
</div>

<div class="box">
<h2>실험 기록 (experiments.csv)</h2>
<p class="note">같은 버전을 다시 실행하면 줄이 추가된다. 아래는 이 버전의 기록 {len(csv_rows)}줄이다.</p>
<table>
<thead><tr><th>날짜</th><th>정답</th><th>과제</th><th>변경 내용</th><th class="n">대표 값</th><th class="n">차이</th><th class="n">오류</th></tr></thead>
<tbody>{''.join(f"<tr><td>{html.escape(r['date'])}</td><td>{html.escape(r.get('gold') or 'g1')}</td><td>{NAMES.get(r['task'], r['task'])}</td><td>{html.escape(r['change'])}</td><td class='n'>{_f(r['value'])}</td><td class='n'>{_f(r['diff'])}</td><td class='n'>{html.escape(r['errors'])}</td></tr>" for r in csv_rows)}</tbody>
</table>
</div>
</main></body></html>
"""
    out = L.OUT / "reports" / f"{ver}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("사용법: python -m eval.report <버전>")
    print(build(sys.argv[1]))
