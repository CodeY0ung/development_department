"""결함 점수의 체이닝을 풀기 전(score_defect v3)과 후(v1)의 비교 보고서. 숫자는 저장된 응답에서 계산한다. 모델 호출 없음.

실행: python tools/data_build/v2/build_unchain_report.py
결과: results/vscode/rules/reports/unchain_score_defect.html
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from eval import rules_eval as E  # noqa: E402
from eval import rules_report as R  # noqa: E402
from service import triage_rules as T  # noqa: E402

TASK = "score_defect"
P = {v: {"classify": "v1", "symptom": "v2", TASK: v, "score_feature": "v4"} for v in ("v3", "v1")}
NAMES = list(T.ITEM_NAMES[TASK].values())
SETS = (("검증셋", E.GOLD_VERSION, "responses"), ("경계 글", E.BOUNDARY, "responses_boundary"))
YN = lambda v: "있음" if v else "없음"  # noqa: E731


def collect():
    acc, items, diffs, tokens = [], [], [], []
    for label, gold_name, folder in SETS:
        gold = [r for r in E.load_gold(gold_name) if r["labels"]["type"] == "결함"]
        stores = {v: E.load_store(TASK, P[v], folder) for v in P}
        pred = {v: {r["id"]: E.pred_items(stores[v], r["id"], TASK) for r in gold} for v in P}
        count = lambda v, ok: sum(ok(v, r) for r in gold)  # noqa: E731
        exact = lambda v, r: pred[v][r["id"]] == r["labels"]["items"]  # noqa: E731
        score = lambda v, r: T.compute_score("결함", pred[v][r["id"]]) == r["score"]  # noqa: E731
        acc.append([f"{label} 결함 {len(gold)}건", count("v3", exact), count("v1", exact), count("v3", score), count("v1", score)])
        for name in NAMES:
            items.append([label, name] + [sum(pred[v][r["id"]][name] == r["labels"]["items"][name] for r in gold) for v in ("v3", "v1")])
        for r in gold:
            for name in NAMES:
                a, b, g = pred["v3"][r["id"]][name], pred["v1"][r["id"]][name], r["labels"]["items"][name]
                if a != b:
                    diffs.append([r["id"], name, YN(g), YN(a), YN(b), "v3" if a == g else "v1"])
        for v in ("v3", "v1"):
            rows = [stores[v][r["id"]] for r in gold]
            tokens.append([label, v, f"{st.mean(x['in_tok'] for x in rows):.0f}", f"{st.mean(x['out_tok'] for x in rows):.0f}"])
    return acc, items, diffs, tokens


def latency():
    """같은 응답 시간(체이닝 조합 r11)으로, 결함 점수가 증상을 기다릴 때와 아닐 때의 글 1건 시간."""
    stores = E.stores_of(E.read_run("r11")["prompts"])
    out = []
    for label, wait in (("순차 (풀기 전의 순서)", True), ("병렬 (푼 후의 순서)", False)):
        rows = []
        for r in E.load_gold():
            final = E.flow(stores, r["id"])
            parts = {t: dict(stores[t][r["id"]]) for t in final["calls"]}
            if not wait and TASK in parts:
                parts[TASK]["upstream"] = {k: v for k, v in parts[TASK]["upstream"].items() if k != "symptom"}
            rows.append((final["type"], E.critical_path(parts)))
        for kind, name in (("결함", "결함 글"), ("전체", "전체 글")):
            values = sorted(x for t, x in rows if kind in ("전체", t))
            out.append([label, f"{name} {len(values)}건", f"{st.median(values):.1f}", f"{values[int(0.95 * (len(values) - 1))]:.1f}"])
    return out


def node(x, y, w, title, sub=""):
    text = f'<rect x="{x}" y="{y}" width="{w}" height="44" rx="6" fill="none" stroke="currentColor"/>'
    text += f'<text x="{x + w / 2}" y="{y + (19 if sub else 27)}" text-anchor="middle" font-size="13" font-weight="700" fill="currentColor">{title}</text>'
    return text + (f'<text x="{x + w / 2}" y="{y + 35}" text-anchor="middle" font-size="11" fill="currentColor" opacity="0.75">{sub}</text>' if sub else "")


def edge(x1, y1, x2, y2, label, lx, ly, accent=False, anchor="middle"):
    color = "var(--accent)" if accent else "currentColor"
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{2.5 if accent else 1.3}" marker-end="url(#{"hot" if accent else "arr"})"/>'
            f'<text x="{lx}" y="{ly}" text-anchor="{anchor}" font-size="11" fill="{color}" font-weight="{700 if accent else 400}">{label}</text>')


DEFS = ('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="currentColor"/></marker>'
        '<marker id="hot" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" style="fill:var(--accent)"/></marker></defs>')


def figure(svg, height, caption, aria):
    return (f'<figure><svg viewBox="0 0 760 {height}" role="img" aria-label="{aria}" style="max-width:100%;height:auto">{svg}</svg>'
            f'<figcaption class="sub">{caption}</figcaption></figure>')


def diagrams():
    before = DEFS + node(10, 40, 90, "글") + node(160, 40, 120, "① 분류", "모델") + node(370, 40, 130, "② 증상 추출", "모델") + node(600, 40, 150, "③ 결함 점수", "모델")
    before += edge(100, 62, 158, 62, "", 0, 0) + edge(280, 62, 368, 62, "결함 + 분류 결과", 325, 52) + edge(500, 62, 598, 62, "증상 결과", 550, 52, accent=True)
    before += '<path d="M220 84 C 300 128, 540 128, 640 86" fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#arr)"/><text x="430" y="135" text-anchor="middle" font-size="11" fill="currentColor">분류 결과</text>'
    after = DEFS + node(10, 70, 90, "글") + node(160, 70, 120, "① 분류", "모델") + node(430, 14, 150, "② 증상 추출", "모델") + node(430, 126, 150, "③ 결함 점수", "모델") + node(650, 70, 100, "코드", "합치기·점수")
    after += edge(100, 92, 158, 92, "", 0, 0) + edge(280, 82, 428, 40, "결함이면 + 분류 결과", 342, 42) + edge(280, 102, 428, 146, "결함이면 (글만)", 338, 150)
    after += edge(580, 40, 662, 68, "", 0, 0) + edge(580, 146, 662, 116, "", 0, 0)
    return (figure(before, 145, "풀기 전: ③은 ②가 끝나야 시작한다. 강조한 화살표가 이번에 끊은 연결이다. ③은 분류 결과도 함께 받았다.",
                   "풀기 전에는 분류, 증상 추출, 결함 점수를 차례로 부르고 결함 점수가 증상 결과를 입력으로 받는다")
            + figure(after, 185, "푼 후: 분류가 결함이면 ②와 ③을 동시에 부른다. ③은 글만 받는다. 코드는 증상으로 태그를, 항목으로 점수를 만든다.",
                     "푼 후에는 분류 다음에 증상 추출과 결함 점수를 동시에 부르고 결함 점수는 글만 받는다"))


def measured():
    """실제 실행 측정(eval/chain_timing.py)이 있으면 그 구역을 만든다."""
    path = E.OUT / "variance" / "chain_timing" / "timing_summary.json"
    if not path.exists():
        return ""
    m = json.loads(path.read_text(encoding="utf-8"))
    a, b, d = m["arms"]["before"], m["arms"]["after"], m["wall_diff_after_minus_before"]
    n = m["n_posts"]
    rows = [["평균 초", f"{a['wall_mean']:.1f}", f"{b['wall_mean']:.1f}"], ["p50 초", f"{a['wall_p50']:.1f}", f"{b['wall_p50']:.1f}"],
            [f"p95 초 ({n}건이라 참고)", f"{a['wall_p95']:.1f}", f"{b['wall_p95']:.1f}"], ["가장 느린 글 초", f"{a['wall_max']:.1f}", f"{b['wall_max']:.1f}"],
            ["10초 안에 끝난 글", f"{a['within_10s']}/{n}", f"{b['within_10s']}/{n}"],
            ["글 1건 입력 토큰", f"{a['in_tok']:.0f}", f"{b['in_tok']:.0f}"], ["글 1건 출력 토큰", f"{a['out_tok']:.0f}", f"{b['out_tok']:.0f}"],
            ["1,000건 비용 (정가 환산)", f"${a['usd_per_1k']:.3f}", f"${b['usd_per_1k']:.3f}"],
            ["증상 목록 일치", f"{a['symptoms_exact']}/{n}", f"{b['symptoms_exact']}/{n}"],
            ["결함 항목 4개 일치", f"{a['defect_items_exact']}/{n}", f"{b['defect_items_exact']}/{n}"]]
    posts = [[p["id"], f"{p['before']:.1f}", f"{p['after']:.1f}", f"{p['after'] - p['before']:+.1f}"] for p in m["per_post"]]
    return "".join([
        "<h2>실제 실행 측정</h2>",
        f"<p><b>{n}건 가운데 {d['after_faster']}건에서 푼 후가 빨랐고, 글 1건 평균이 {-d['mean']:.1f}초 줄었다</b> "
        f"(95% 구간 {-d['ci'][1]:.1f}~{-d['ci'][0]:.1f}초).</p>",
        f"<p class='sub'>검증셋의 결함 글에서 무작위로 고른 {n}건(시드 31)을 서비스 함수 triage()로 두 방식 모두 실행했다. 글은 한 번에 하나씩, 글마다 먼저 실행하는 방식을 바꿨다. "
        f"캐시 준비 실행은 뺐다. 분류 호출을 포함해 본 측정 {m['calls']}번. 한 PC에서 한 시점에 잰 값이고 헤드리스 프로그램 시작 시간이 들어간다.</p>",
        R.table(["지표", "풀기 전 (순차)", "푼 후 (병렬)"], rows),
        "<p class='sub'>정확도는 글마다 한 번 실행한 값이라 차이를 해석하지 않는다. 앞의 저장 응답 비교에서는 푼 쪽이 조금 높았고, 이번 20건에서는 한 건 낮았다.</p>",
        "<details><summary>글별 시간(초)</summary>", R.table(["글", "풀기 전", "푼 후", "차이"], posts), "</details>"])


def build():
    acc, items, diffs, tokens = collect()
    wins = {v: sum(d[5] == v for d in diffs) for v in ("v3", "v1")}
    page = "".join([
        "<meta charset='utf-8'>",
        "<title>결함 점수 체이닝 해제 비교</title>",
        "<link rel='stylesheet' href='https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;600;700&display=swap'>",
        f"<style>{R.STYLE}figure{{margin:12px 0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}}figcaption{{margin-top:6px}}</style><main>",
        "<h1>결함 점수의 체이닝 해제: 전후 비교와 이유</h1>",
        "<p><b>결함 점수는 증상 결과를 받을 때 더 낫다는 근거가 없었고, 받으려면 증상 호출을 기다려야 했다. 그래서 연결을 끊고 두 호출을 동시에 한다.</b> "
        "정확도가 좋아졌다는 결론은 아니다. 각 버전을 한 번씩만 쟀다.</p>",
        "<h2>무엇이 바뀌었나</h2>", diagrams(),
        R.table(["", "풀기 전 (score_defect v3)", "푼 후 (score_defect v1)"],
                [["결함 점수의 입력", "글 + 분류 결과 + 증상 결과", "글"],
                 ["시스템 프롬프트", "v1의 문장 + '앞 단계 결과' 안내 문단", "v1"],
                 ["판정 기준, 출력 형식", "같음", "같음"],
                 ["호출 순서", "분류 → 증상 → 결함 점수", "분류 → (증상, 결함 점수 동시)"]]),
        "<p class='sub'>분류 결과로 어떤 프롬프트를 부를지 정하는 갈림길은 그대로다. 증상과 기능 점수는 분류 결과를 계속 받는다.</p>",
        "<h2>풀었던 이유</h2>",
        "<h3>1. 판정하는 데 증상 값이 필요하지 않다</h3>",
        R.table(["결함 점수 항목", "판정에 보는 것"],
                [["환경", "버전과 운영체제가 글에 둘 다 있는가"], ["재현 절차", "따라 해야 하는 행동이 두 단계 이상 적혀 있는가"],
                 ["기대 대 실제", "기대한 동작을 글에 직접 적었는가"], ["근거 자료", "오류 문구, 로그, 코드, 첨부가 있는가"]]),
        "<p>네 항목 모두 글에 무엇이 적혀 있는지를 본다. 지침 v4에는 증상 값을 써서 판정하라는 규칙이 없다. 풀기 전 프롬프트도 앞 단계 결과를 '참고 자료'라고만 하고 어디에 쓰라고는 하지 않았다.</p>",
        "<h3>2. 점수 계산에 증상이 들어가지 않는다</h3>",
        "<p>점수는 모델이 아니라 코드가 네 항목으로 계산한다. 재현 절차가 있고 3개 이상이면 2점, 2개 이상이면 1점, 그 외 0점이다. 증상 값은 성능·안정성 태그를 붙이는 데에만 쓴다.</p>",
        "<h3>3. 측정에서 도움이 된 근거가 없다</h3>",
        R.table(["글", "항목 4개 일치: v3(받음)", "v1(안 받음)", "점수 일치: v3", "v1"], acc),
        f"<p>판정이 달라진 항목 {len(diffs)}개 가운데 v1이 {wins['v1']}개, v3가 {wins['v3']}개를 맞혔다.</p>",
        "<h3>4. 받으면 기다려야 한다</h3>",
        R.table(["순서", "글", "p50 초", "p95 초"], latency()),
        "<p class='sub'>같은 응답 시간 기록(체이닝 조합 r11)으로 순서만 바꿔 계산한 값이다. 실제로 실행해 잰 값은 아래 '실제 실행 측정'에 있다. 계산에 쓴 시간은 여러 시점의 기록이라 실제 값과 크기가 다르다.</p>",
        "<h2>실험 비교</h2><h3>항목별 맞은 수</h3>", R.table(["글", "항목", "v3(받음)", "v1(안 받음)"], items),
        "<h3>판정이 달라진 항목</h3>", R.table(["글", "항목", "정답", "v3(받음)", "v1(안 받음)", "맞은 쪽"], diffs),
        "<ul><li><b>B032</b> (서로 다른 문제 두 개가 적힌 글): v3는 두 문제의 행동을 이어 두 단계로 셌고, v1은 행동 하나만 적었다. 증상 두 개를 받은 영향일 수 있으나 확인하지 않은 추정이다.</li>",
        "<li><b>B027</b> 기대 대 실제: v3가 근거로 든 문장은 앞 단계가 증상 근거로 넘긴 문장의 일부였다. 한 건이라 앞 단계의 영향이라고 확정하지 않는다.</li>",
        "<li><b>B009, B019</b> 재현 절차: 반대로 v3가 맞혔다. v1은 컴퓨터 재시작이나 평소의 작업 상태를 행동에 넣었다. 두 글은 다른 항목의 오답이 있어 두 버전 모두 글 전체는 틀렸다.</li></ul>",
        "<h3>토큰</h3>", R.table(["글", "버전", "호출당 입력", "호출당 출력"], tokens),
        "<p class='sub'>호출 하나의 시간은 비교하지 않는다. 두 버전의 응답은 서로 다른 시점(v1은 다른 PC)에 만들었다.</p>",
        measured(),
        "<h2>이 결론이 말하지 않는 것</h2><ul>",
        "<li><b>저장 응답의 정확도 비교는 한 쌍뿐이다.</b> 앞서 체이닝을 넣을 때(r4)의 비교와 풀 때(r13)의 비교는 같은 저장 응답 두 개를 쓴 것이라, 서로 독립인 증거 두 개가 아니다.</li>",
        "<li>V084처럼 같은 프롬프트에서도 실행마다 맞고 틀리는 글이 있다. 3건의 차이는 실행 변동과 구분되지 않는다. 차이를 확인하려면 버전마다 표본 3개가 필요하다(새 호출 348건).</li>",
        "<li>'증상 결과는 쓸모없다'가 아니다. 시험한 것은 쓰는 규칙 없이 참고 자료로 넘기는 방식이다.</li>",
        "<li>글은 합성이고 정답은 대부분 모델이 달았다. 처음 보는 실제 글의 성능이 아니다.</li></ul>",
        "<h2>다시 검토할 조건</h2>",
        R.table(["조건", "그때 할 일"],
                [["증상이 둘인 글의 재현 단계를 증상별로 세기로 정한다", "증상 결과를 받고, 어떻게 쓰는지 규칙을 적은 새 버전을 평가한다"],
                 ["평가셋(실제 글)에서 두 증상 글의 오답이 보인다", "평가셋을 고치는 데 쓰지 않고, 검증 글을 새로 만들어 확인한다"],
                 ["속도보다 실습의 순차 구조를 보여 주는 것이 목표가 된다", "순차 구조로 되돌리고 지연이 늘어남을 함께 보고한다"]]),
        "<p class='sub'>웹의 문의 서비스는 아직 예전 방식이다. 위 구조는 평가 코드와 service/triage_rules.py의 처리 함수에 적용돼 있다.</p></main>"])
    out = E.OUT / "reports" / "unchain_score_defect.html"
    out.write_text(page, encoding="utf-8")
    print(out)
    print("정확도", acc, "| 달라진 항목", len(diffs), wins)
    for row in latency():
        print("  ", row)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
