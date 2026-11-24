"""실데이터 250건의 한국어 번역본 + 정답 라벨을 읽기 좋게 묶는다.

출력:
  ablation/data_raw/dataset_ko.html            단일 HTML (검색·필터·원문 토글). 서버의 /dataset 에서도 열린다.
  ablation/data_raw/bugzilla_eval_250_ko.csv   번역 + 라벨 표 (엑셀에서 열기 좋게 UTF-8 BOM)
실행: python ablation/build_dataset_viewer.py
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data_raw")
KEYS = ["env", "steps", "expected", "timing", "error", "asset"]
KEY_KO = {"env": "환경", "steps": "재현 절차", "expected": "기대/실제", "timing": "시점·빈도", "error": "에러 문구", "asset": "자산 번호"}


def load(name):
    return [json.loads(l) for l in open(os.path.join(D, name), encoding="utf-8")]


def main():
    src = load("bugzilla_eval_all.jsonl")
    ko = {r["id"]: r for r in load("bugzilla_eval_all_ko.jsonl")}
    lab = load("labels_all_multi.jsonl")
    items = []
    for i, (s, m) in enumerate(zip(src, lab)):
        k = ko[s["id"]]
        items.append({
            "n": i, "id": s["id"], "url": s["url"], "product": s["product"],
            "title_ko": k["summary_ko"], "body_ko": k["body_ko"], "title_en": s["summary"], "body_en": s["body"],
            "cls": m["cls_labels"], "unresolved": m["unresolved"], "symptom": m["symptom_labels"],
            "os": m["os"], "bits": m["bits"], "score": m["score"],
            "review": k.get("needs_review", []),
        })

    # CSV
    with open(os.path.join(D, "bugzilla_eval_all_ko.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["번호", "id", "제품", "URL", "제목(한글)", "본문(한글)", "분류 라벨", "판정 불가", "증상", "OS", "점수(0~2)",
                    "충족 항목", "제목(원문)", "본문(원문)"])
        for it in items:
            met = ", ".join(KEY_KO[k] for k, b in zip(KEYS, it["bits"]) if b == "1")
            w.writerow([it["n"], it["id"], it["product"], it["url"], it["title_ko"], it["body_ko"],
                        " / ".join(it["cls"]), "예" if it["unresolved"] else "", " / ".join(it["symptom"]), it["os"],
                        it["score"], met, it["title_en"], it["body_en"]])

    # HTML (데이터를 안에 넣은 단일 파일)
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    html = HTML.replace("__DATA__", data).replace("__KEYS__", json.dumps(KEY_KO, ensure_ascii=False))
    with open(os.path.join(D, "dataset_ko.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print(f"완료: {len(items)}건 -> dataset_ko.html, bugzilla_eval_250_ko.csv")


HTML = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>실사용 평가 데이터 (한글 번역본)</title>
<style>
  :root { --bg:#f6f7f9; --card:#fff; --line:#e3e6eb; --text:#1f2430; --sub:#667085; --accent:#2563eb; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--text); font-family: system-ui,"Malgun Gothic","Apple SD Gothic Neo",sans-serif; line-height:1.55; }
  header { background:var(--card); border-bottom:1px solid var(--line); padding:16px 28px; position:sticky; top:0; z-index:5; }
  h1 { margin:0 0 4px; font-size:19px; } .sub { color:var(--sub); font-size:13px; margin-bottom:10px; }
  .filters { display:flex; gap:10px; flex-wrap:wrap; align-items:center; font-size:13px; }
  .filters input[type=text] { padding:7px 10px; border:1px solid var(--line); border-radius:6px; width:260px; font:inherit; }
  .filters select { padding:6px 8px; border:1px solid var(--line); border-radius:6px; font:inherit; }
  #count { color:var(--sub); }
  main { max-width:980px; margin:0 auto; padding:18px 20px 60px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:16px 18px; margin-bottom:14px; }
  .top { display:flex; justify-content:space-between; gap:12px; align-items:flex-start; }
  .no { color:var(--sub); font-size:12px; white-space:nowrap; }
  h3 { margin:2px 0 2px; font-size:15.5px; }
  .en { color:var(--sub); font-size:12px; margin-bottom:8px; }
  .chips { display:flex; flex-wrap:wrap; gap:5px; margin:8px 0; }
  .chip { font-size:11.5px; padding:2px 8px; border-radius:10px; background:#eef0f4; color:#344054; }
  .chip.cls { background:#dbeafe; color:#1e40af; font-weight:600; } .chip.empty { background:#fef3c7; color:#92400e; font-weight:600; }
  .chip.sym { background:#ede9fe; color:#5b21b6; } .chip.os { background:#dcfce7; color:#166534; }
  .chip.s0 { background:#fee2e2; color:#991b1b; } .chip.s1 { background:#fef3c7; color:#92400e; } .chip.s2 { background:#dcfce7; color:#166534; }
  .chk { display:flex; flex-wrap:wrap; gap:5px; font-size:11.5px; margin-bottom:8px; }
  .chk span { padding:1px 7px; border-radius:4px; background:#f2f4f7; color:#98a2b3; text-decoration:line-through; }
  .chk span.on { background:#ecfdf3; color:#067647; text-decoration:none; font-weight:600; }
  pre { white-space:pre-wrap; word-break:break-word; margin:8px 0 0; font:inherit; font-size:13.5px; background:#fafbfc; border:1px solid var(--line); border-radius:8px; padding:12px 14px; }
  .cols { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
  .cols.one { grid-template-columns:1fr; }
  .lab { font-size:11.5px; color:var(--sub); margin-top:8px; font-weight:600; }
  button.tg { border:1px solid var(--line); background:#fff; border-radius:6px; padding:3px 10px; font:inherit; font-size:12px; cursor:pointer; margin-top:8px; }
  a { color:var(--accent); text-decoration:none; font-size:12px; }
  .more { display:block; margin:10px auto; padding:9px 26px; border:1px solid var(--line); background:#fff; border-radius:8px; cursor:pointer; font:inherit; }
  .warn { background:#fff7ed; border:1px solid #fed7aa; color:#9a3412; border-radius:6px; padding:4px 10px; font-size:12px; margin-top:6px; }
</style></head>
<body>
<header>
  <h1>실사용 평가 데이터 (한글 번역본)</h1>
  <div class="sub">Mozilla Bugzilla 실제 버그 리포트 290건 · 번역은 Claude Haiku로 생성(코드·로그·URL은 원문 유지) · 라벨은 작성자가 직접 판정</div>
  <div class="filters">
    <input type="text" id="q" placeholder="검색 (번역문·원문·id)">
    <select id="fcls"><option value="">분류 전체</option></select>
    <select id="fprod"><option value="">제품 전체</option></select>
    <select id="fscore"><option value="">점수 전체</option><option>0</option><option>1</option><option>2</option></select>
    <select id="fos"><option value="">OS 전체</option></select>
    <select id="fsym"><option value="">증상 전체</option></select>
    <span id="count"></span>
  </div>
</header>
<main><div id="list"></div><button class="more" id="more">더 보기</button></main>
<script>
const DATA = __DATA__;
const KEYS = __KEYS__;
const ORDER = ["env","steps","expected","timing","error","asset"];
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>]/g, (c) => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;" }[c]));
const PAGE = 30; let shown = PAGE; let view = DATA;
const clsOf = (d) => d.unresolved ? "빈값" : (d.cls[0] || "빈값");
function fill(sel, vals) { [...new Set(vals)].sort().forEach((v) => { const o = document.createElement("option"); o.textContent = v; o.value = v; $(sel).appendChild(o); }); }
fill("#fcls", DATA.map(clsOf)); fill("#fprod", DATA.map((d) => d.product)); fill("#fos", DATA.map((d) => d.os));
fill("#fsym", DATA.map((d) => d.symptom[0] || "없음"));

function card(d) {
  const cls = d.unresolved ? '<span class="chip empty">빈값(판정 불가)</span>' : d.cls.map((c) => `<span class="chip cls">${esc(c)}</span>`).join("");
  const sym = (d.symptom.length ? d.symptom : ["없음"]).map((s) => `<span class="chip sym">증상: ${esc(s)}</span>`).join("");
  const chk = ORDER.map((k, i) => `<span class="${d.bits[i] === "1" ? "on" : ""}">${esc(KEYS[k])}</span>`).join("");
  return `<div class="card" data-n="${d.n}">
    <div class="top"><div><h3>${esc(d.title_ko)}</h3><div class="en">${esc(d.title_en)}</div></div>
      <div class="no">#${d.n} · id ${d.id}<br><a href="${esc(d.url)}" target="_blank" rel="noopener">Bugzilla ↗</a></div></div>
    <div class="chips">${cls}${sym}<span class="chip os">OS: ${esc(d.os)}</span><span class="chip s${d.score}">정보 완성도 ${d.score}점</span><span class="chip">${esc(d.product)}</span></div>
    <div class="chk">${chk}</div>
    <div class="lab">본문 (한글)</div><pre>${esc(d.body_ko)}</pre>
    ${d.review.length ? `<div class="warn">번역 검토 필요: ${esc(d.review.join(", "))}</div>` : ""}
    <button class="tg" onclick="toggle(this)">원문 보기</button>
    <div class="orig" style="display:none"><div class="lab">원문 (영어)</div><pre>${esc(d.body_en)}</pre></div>
  </div>`;
}
function toggle(btn) {
  const o = btn.nextElementSibling; const open = o.style.display === "none";
  o.style.display = open ? "block" : "none"; btn.textContent = open ? "원문 닫기" : "원문 보기";
}
function apply() {
  const q = $("#q").value.trim().toLowerCase(), c = $("#fcls").value, p = $("#fprod").value, s = $("#fscore").value, o = $("#fos").value, y = $("#fsym").value;
  view = DATA.filter((d) => (!c || clsOf(d) === c) && (!p || d.product === p) && (!s || String(d.score) === s) && (!o || d.os === o)
    && (!y || (d.symptom[0] || "없음") === y)
    && (!q || (d.title_ko + d.body_ko + d.title_en + d.body_en + d.id).toLowerCase().includes(q)));
  shown = PAGE; draw();
}
function draw() {
  $("#list").innerHTML = view.slice(0, shown).map(card).join("");
  $("#count").textContent = `${view.length}건 중 ${Math.min(shown, view.length)}건 표시`;
  $("#more").style.display = shown < view.length ? "block" : "none";
}
["q", "fcls", "fprod", "fscore", "fos", "fsym"].forEach((id) => $("#" + id).addEventListener(id === "q" ? "input" : "change", apply));
$("#more").onclick = () => { shown += PAGE; draw(); };
draw();
</script></body></html>
"""

if __name__ == "__main__":
    main()
