"""새 판정 기준 평가의 보고서(HTML). 숫자는 summary.json에서만 가져온다.

실행: python -m eval.rules_report r0  ->  results/vscode/rules/reports/r0.html
"""
import html
import json
import sys
from pathlib import Path

from eval import rules_eval as E

NAMES = {"classify": "분류", "symptom": "증상", "score_defect": "결함 정보 항목", "score_feature": "기능 요청 정보 항목"}

STYLE = """
:root{--bg:#f6f7f9;--card:#fff;--fg:#1b2130;--sub:#5b6477;--line:#dde1ea;--accent:#2f5bd0;--hit:#e3ebff;--miss:#fdecec;--missfg:#a1261f}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#12151c;--card:#1a1f29;--fg:#e8ebf2;--sub:#9aa4b8;--line:#2c3342;--accent:#8aa8ff;--hit:#243257;--miss:#46222a;--missfg:#ffb4ae;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#12151c;--card:#1a1f29;--fg:#e8ebf2;--sub:#9aa4b8;--line:#2c3342;--accent:#8aa8ff;--hit:#243257;--miss:#46222a;--missfg:#ffb4ae;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font:14px/1.6 "Noto Sans KR",system-ui,sans-serif}
main{max-width:960px;margin:0 auto;padding-block:28px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
h1{font-size:24px;margin:0 0 4px;text-wrap:balance}h2{font-size:18px;margin:36px 0 8px}h3{font-size:14px;margin:18px 0 6px}
p,li{max-width:70ch}.sub{color:var(--sub);margin:0 0 6px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin-top:16px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px}
.tile b{display:block;font-size:26px;font-variant-numeric:tabular-nums;color:var(--accent)}
.tile span{display:block;color:var(--sub);font-size:12.5px}
.scroll{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:7px 12px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}tr:last-child td{border-bottom:0}
th{font-weight:600;color:var(--sub);font-size:12.5px}td.hit{background:var(--hit);font-weight:600}td.miss{background:var(--miss);color:var(--missfg)}
details{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 14px;margin:6px 0}
summary{cursor:pointer}details ul{padding-left:18px}.ev{color:var(--sub);font-size:12.5px;overflow-wrap:anywhere}
"""


def esc(v):
    return html.escape(str(v))


def num(v, d=3):
    return "–" if v is None else f"{v:.{d}f}"


def pct(r):
    return "–" if r["value"] is None else f"{100 * r['value']:.1f}%"


def ci(r):
    return f"{100 * r['ci'][0]:.1f}~{100 * r['ci'][1]:.1f}%"


def table(head, rows):
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(c if str(c).startswith("<td") else f"<td>{esc(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def matrix(labels, m, corner="정답 \\ 예측"):
    rows = []
    for i, name in enumerate(labels):
        cells = [f'<td class="hit">{v}</td>' if i == j else (f'<td class="miss">{v}</td>' if v else "<td>0</td>") for j, v in enumerate(m[i])]
        rows.append([name] + cells)
    return table([corner] + labels, rows)


def prf_rows(items):
    return [[name, v["support"], v["tp"], v["fp"], v["fn"], num(v["precision"]), num(v["recall"]), num(v["f1"])] for name, v in items]


PRF_HEAD = ["보기", "정답 수", "맞힘", "잘못 붙임", "놓침", "precision", "recall", "F1"]


def rate_rows(items):
    return [[name, f"{r['k']}/{r['n']}", pct(r), ci(r)] for name, r in items]


RATE_HEAD = ["지표", "맞은 건수", "비율", "95% 구간"]


def score_section(title, s, m):
    names = list(m["per_item"])
    out = [f"<h2>{esc(title)}</h2>",
           table(RATE_HEAD, rate_rows([("항목 모두 일치", m["items_exact"]), ("점수 일치", m["score_accuracy"])] +
                                      [(f"{n} 일치", m["per_item"][n]["accuracy"]) for n in names])),
           "<h3>없는 항목을 찾아내는 성능 (되물을 항목)</h3>",
           "<p class='sub'>precision은 없다고 한 것 중 실제로 없는 비율, recall은 실제로 없는 것 중 찾아낸 비율이다.</p>",
           table(["항목", "정답상 없음", "맞힘", "있는데 없다 함", "없는데 있다 함", "precision", "recall", "F1"],
                 prf_rows([(n, m["per_item"][n]["missing"]) for n in names] + [("전체", m["missing_all"])])),
           "<h3>점수 혼동 행렬</h3>", matrix(["0점", "1점", "2점"], m["score_confusion"])]
    return "".join(out)


def render(s):
    c, y, f, cs = s["classify"], s["symptom"], s["flow"], s["cost_speed"]
    flow = cs["flow"]
    tiles = [("분류 유형 정확도", pct(c["type_accuracy"]), f"{c['type_accuracy']['n']}건"),
             ("증상 목록 완전 일치", pct(y["exact_set"]), f"정답 결함 {y['exact_set']['n']}건"),
             ("결함 점수 정확도", pct(s["score_defect"]["score_accuracy"]), f"정답 결함 {s['score_defect']['score_accuracy']['n']}건"),
             ("기능 점수 정확도", pct(s["score_feature"]["score_accuracy"]), f"정답 기능 요청 {s['score_feature']['score_accuracy']['n']}건"),
             ("전체 흐름 글 단위 완전 일치", pct(f["whole_issue_exact"]), "유형·태그·증상·항목이 모두 맞음"),
             ("글 1건 p95 시간", f"{flow['latency_p95']:.1f}초", f"{s['speed_cap_p95_sec']:.0f}초 이내 {pct(flow['within_cap'])}"),
             ("1,000건 비용(정가)", f"${flow['usd_per_1k']:.2f}", f"글당 호출 {flow['calls']:.2f}번")]
    parts = [f"<title>{s['run']} 평가 결과</title>",
             "<link rel='stylesheet' href='https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;600;700&display=swap'>",
             f"<style>{STYLE}</style><main>", f"<h1>{esc(s['run'])} 평가 결과</h1>",
             f"<p class='sub'>검증셋 {s['n']}건({esc(s['gold_version'])}) · 모델 {esc(s['model'])} · 동시 호출 {s['workers']} · {esc(s['date'][:16].replace('T', ' '))}</p>",
             table(["과제", "프롬프트 파일", "이번 실행의 새 호출"],
                   [[NAMES[t], f"{t}_{v}", s["new_calls"].get(t, 0)] for t, v in s["prompts"].items()]),
             f"<p class='sub'>변경: {esc(s['note'])}. 새 호출이 0인 과제는 앞 실행의 응답을 그대로 쓰므로 비용과 시간도 그때 잰 값이다.</p>",
             "<p><b>이 수치는 검증셋 결과이며, 처음 보는 글에 대한 성능이 아닙니다.</b> 검증셋은 합성 글이고, 정답은 Sonnet이 이 프롬프트의 바탕이 된 것과 "
             "같은 지침으로 달았으며 사람이 확인하지 않았습니다. 그래서 '모델이 지침을 정답 작성 모델처럼 적용하는 정도'에 가깝고, 실제 글보다 높게 나올 수 있습니다.</p>",
             "<div class='tiles'>" + "".join(f"<div class='tile'><span>{esc(a)}</span><b>{esc(b)}</b><span>{esc(d)}</span></div>" for a, b, d in tiles) + "</div>",
             "<h2>대표 지표와 95% 구간</h2>",
             table(["과제"] + RATE_HEAD, [[NAMES.get(t, "전체 흐름")] + rate_rows([(n, r)])[0] for t, n, r in E.headline(s)]),
             "<h2>분류</h2><h3>유형 혼동 행렬</h3>", matrix(E.TYPES, c["confusion"]),
             f"<p class='sub'>macro-F1 {num(c['type_macro_f1'])}</p><h3>유형별</h3>", table(PRF_HEAD, prf_rows(c["per_type"].items())),
             "<h3>태그</h3>", table(PRF_HEAD, prf_rows(c["tags"].items())),
             "<h2>증상 (정답 결함, 멀티 라벨)</h2>",
             table(RATE_HEAD, rate_rows([("목록 완전 일치", y["exact_set"]), ("증상 1개인 글", y["exact_single"]), ("증상 2개 이상인 글", y["exact_multi"])])),
             f"<p class='sub'>글당 증상 수: 정답 {num(y['gold_mean_count'], 2)}, 예측 {num(y['pred_mean_count'], 2)} · 전체 precision {num(y['micro']['precision'])}, "
             f"recall {num(y['micro']['recall'])} · macro-F1 {num(y['macro_f1'])}</p><h3>보기별</h3>",
             table(PRF_HEAD, prf_rows([(k, v) for k, v in y["per_label"].items() if v["support"] or v["fp"]])),
             score_section("결함 정보 항목 (정답 결함)", s, s["score_defect"]),
             score_section("기능 요청 정보 항목 (정답 기능 요청)", s, s["score_feature"]),
             "<h2>전체 흐름 (모델 분류로 갈라 부른 결과)</h2>",
             table(RATE_HEAD, rate_rows([("유형 일치", f["type_accuracy"]), ("증상 목록 일치 (정답 결함)", f["symptoms_exact_defects"]),
                                         ("증상 목록 일치 (전체)", f["symptoms_exact_all"]), ("점수 일치 (점수가 있는 글)", f["score_accuracy_scored"]),
                                         ("점수 일치 (전체, 점수 없음 포함)", f["score_exact_all"]), ("글 단위 완전 일치", f["whole_issue_exact"])] +
                                        [(f"글 단위 완전 일치: 난이도 {d}", r) for d, r in f["whole_by_difficulty"].items()])),
             "<h3>성능·안정성 태그 (코드가 증상에서 붙임)</h3>", table(PRF_HEAD, prf_rows([("성능·안정성", f["stability_tag"])])),
             "<h2>비용과 속도</h2>",
             "<p class='sub'>비용은 캐시 할인과 쓰기 할증 없이 정가로 환산한 1,000건 값이다. 시간은 헤드리스 호출 하나가 끝날 때까지이며 프로그램 시작 시간이 들어간다. "
             "전체 흐름 시간은 기다려야 하는 호출(분류 다음에 둘째 단계, 앞 단계 출력을 받는 호출은 그 호출 다음)의 시간을 이은 "
             "가장 긴 경로를 더한 계산값이다(실제로 이어서 실행해 잰 값이 아니다).</p>",
             table(["호출", "건수", "오류", "입력 토큰", "캐시에서 읽은 비율", "캐시에 쓴 토큰", "출력 토큰", "$/1,000", "p50 초", "p95 초", "평균 초"],
                   [[NAMES[t], v["n"], v["errors"], f"{v['in_tok']:.0f}", f"{100 * v['cache_read_share']:.0f}%", f"{v['cache_write_tok']:.0f}",
                     f"{v['out_tok']:.0f}", f"{v['usd_per_1k']:.3f}", f"{v['latency_p50']:.1f}", f"{v['latency_p95']:.1f}", f"{v['latency']:.1f}"]
                    for t, v in cs["per_task"].items()]),
             "<h3>글 1건의 전체 흐름</h3>",
             table(["모델 분류", "$/1,000", "호출 수", "p50 초", "p95 초", "평균 초"],
                   [[name, f"{v['usd_per_1k']:.3f}", f"{v['calls']:.2f}", f"{v['latency_p50']:.1f}", f"{v['latency_p95']:.1f}", f"{v['latency']:.1f}"]
                    for name, v in [("전체", flow)] + list(flow["by_type"].items())]),
             f"<h2>오답 {len(s['errors'])}건</h2><p class='sub'>과제별 평가(정답 유형으로 갈라 부름) 기준. 근거는 모델이 적은 것이다. 정답이 틀렸을 가능성도 함께 본다.</p>"]
    for e in s["errors"]:
        lines = "".join(f"<li><b>{esc(w['field'])}</b>: 정답 {esc(show_value(w['gold']))} → 예측 {esc(show_value(w['pred']))}"
                        f"<div class='ev'>{esc(w['evidence'])}</div></li>" for w in e["wrong"])
        fields = ", ".join(w["field"] for w in e["wrong"])
        parts.append(f"<details><summary>{esc(e['id'])} · {esc(e['difficulty'])} · {esc(fields)} — {esc(e['title'])}</summary><ul>{lines}</ul></details>")
    parts.append("</main>")
    return "".join(parts)


def show_value(v):
    if isinstance(v, bool):
        return "있음" if v else "없음"
    return ", ".join(v) if isinstance(v, list) else v


KEY_NAMES = {"classify": "분류 (유형+태그)", "symptom": "증상 목록", "score_defect": "결함 항목 4개", "score_feature": "기능 항목 3개",
             "flow": "글 단위 (전체 흐름)"}


def key_name(key):
    task, _, item = key.partition(":")
    return f"└ {item}" if item else KEY_NAMES[task]


def compare_table(tasks):
    rows = [[key_name(k), c["n"], c["before"], c["after"], len(c["fixed"]), len(c["broken"]), f"{c['p']:.3f}",
             " ".join(c["fixed"]) or "–", " ".join(c["broken"]) or "–"]
            for k, c in tasks.items() if ":" not in k or c["fixed"] or c["broken"]]
    return table(["비교 단위", "글 수", "이전 정답", "이번 정답", "고침", "새 오답", "p", "고친 글", "새로 틀린 글"], rows)


def extra_sections(s):
    """직전 실행과의 비교, 경계 글, 변동. 파일이 없는 구역은 넣지 않는다."""
    out = []
    for c in s.get("compare", []):
        out.append(f"<h2>{esc(c['against'])}와 글별 비교</h2><p class='sub'>같은 글을 같은 정답({esc(s['gold_version'])})으로 채점했다. p는 짝지은 정확 검정의 양측 값이다. "
                   "고친 대상은 앞 실행의 오답을 보고 정했으므로, 같은 글의 개선은 새 글에서의 효과보다 크게 나올 수 있다.</p>" + compare_table(c["tasks"]))
    path = E.OUT / "runs" / s["run"] / "boundary.json"
    if path.exists():
        b = json.loads(path.read_text(encoding="utf-8"))
        out.append(f"<h2>경계 글 {b['n']}건</h2><p class='sub'>약점의 경계만 모은 새 합성 글({esc(b['gold_version'])})이다. 실제 비율이 아니고 검증셋과 합치지 않는다.</p>")
        out.append(table(["과제"] + RATE_HEAD, [[NAMES.get(t, "전체 흐름")] + rate_rows([(n, r)])[0] for t, n, r in E.headline(b)]))
        for c in b.get("compare", []):
            out.append(f"<h3>경계 글에서 {esc(c['against'])}와 비교</h3>" + compare_table(c["tasks"]))
    for path in sorted((E.OUT / "variance").glob("*/summary.json")):
        v = json.loads(path.read_text(encoding="utf-8"))
        rows = [[NAMES[t], x["n"], len(x["changed"]), " ".join(x["changed"]) or "–"] for t, x in v["changed_predictions"].items()]
        out.append(f"<h2>변동 측정: {esc(v['run'])} 조합을 한 번 더 실행</h2><p class='sub'>프롬프트를 바꾸지 않아도 판정이 달라진 글이다. 한 번만 잰 값이다.</p>" +
                   table(["과제", "다시 부른 글", "판정이 달라진 글", "글"], rows) + compare_table(v["tasks"]))
    return "".join(out)


def analysis_section(run):
    """사람이 읽고 쓴 오답 분석(analysis.json)이 있으면 넣는다. 숫자 계산과 섞지 않게 파일을 따로 둔다."""
    path = E.OUT / "runs" / run / "analysis.json"
    if not path.exists():
        return ""
    a = json.loads(path.read_text(encoding="utf-8"))
    rows = [[g["title"], g["count"], g["kind"], ", ".join(g["ids"])] for g in a["groups"]]
    notes = "".join(f"<li><b>{esc(g['title'])}</b>: {esc(g['detail'])}</li>" for g in a["groups"])
    total = f" (틀린 판정 {a['total_wrong_judgments']}개)" if a.get("total_wrong_judgments") else " (검증셋과 경계 글의 남은 오답)"
    return (f"<h2>오답 분석{total}</h2><p class='sub'>{esc(a['by'])}</p>" +
            table(["오답 유형", "건수", "구분", "글"], rows) + f"<ul>{notes}</ul>")


def notes_section(run):
    path = E.OUT / "runs" / run / "analysis.json"
    notes = json.loads(path.read_text(encoding="utf-8")).get("notes") if path.exists() else None
    return "<h2>읽기 전에</h2><ul>" + "".join(f"<li>{esc(n)}</li>" for n in notes) + "</ul>" if notes else ""


def build(run):
    summary = json.loads((E.OUT / "runs" / run / "summary.json").read_text(encoding="utf-8"))
    out = E.OUT / "reports" / f"{run}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    page = render(summary).replace("<h2>대표 지표와 95% 구간</h2>", notes_section(run) + "<h2>대표 지표와 95% 구간</h2>", 1).replace("<h2>분류</h2>", extra_sections(summary) + analysis_section(run) + "<h2>분류</h2>", 1)
    out.write_text(page, encoding="utf-8")
    return out


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else E.runs()[-1]))
