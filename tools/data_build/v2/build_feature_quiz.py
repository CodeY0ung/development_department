"""애매한 기능 요청 12건을 소유자가 판정하는 퀴즈(HTML)를 만든다. 모델 호출 없음.

실행: python tools/data_build/v2/build_feature_quiz.py
읽는 것: written.jsonl의 id·title·body(정답이 비어 있는 글만), translations_ko.jsonl
화면에는 글의 유형, 작성 의도, 어떤 모델의 답도 넣지 않는다.
결과: results/vscode/design/feature_boundary_v1/quiz.html -> 저장하면 owner_labels.jsonl
"""
import json
from pathlib import Path

DIR = Path(__file__).resolve().parents[3] / "results" / "vscode" / "design" / "feature_boundary_v1"
ITEMS = [
    ("원하는 동작", "무엇이 어떻게 되기를 바라는지 구체적으로 적혀 있다"),
    ("이유·사용 상황", "왜 필요한지, 어떤 상황에서 불편한지 적혀 있다"),
    ("예시·방식", "화면, 설정, API, 사용 흐름 같은 예시나 제안하는 방식이 있다"),
]


def read(name):
    return [json.loads(line) for line in open(DIR / name, encoding="utf-8") if line.strip()]


ko = {t["id"]: t for t in read("translations_ko.jsonl")}
posts = [{"id": r["id"], "title": r["title"], "body": r["body"], "title_ko": ko[r["id"]]["title_ko"], "body_ko": ko[r["id"]]["body_ko"]}
         for r in read("written.jsonl") if r["intended"] is None]
assert len(posts) == 12 and set(ko) == {p["id"] for p in posts}

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>기능 요청 항목 판정</title>
<style>
body{margin:0;background:#f6f7f9;color:#1b2130;font:15px/1.65 "Noto Sans KR","Malgun Gothic",system-ui,sans-serif}
main{max-width:820px;margin:0 auto;padding:24px 16px 60px}
.card{background:#fff;border:1px solid #dde1ea;border-radius:8px;padding:16px 18px;margin-top:14px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;margin:8px 0 0}
fieldset{border:0;border-top:1px solid #e7e9f0;margin:0;padding:12px 0}
legend{font-weight:700;padding:0}small{display:block;color:#5b6477}
label{display:inline-block;margin:8px 10px 0 0;border:1px solid #c9cfdd;border-radius:6px;padding:6px 18px;cursor:pointer}
label:has(input:checked){background:#e3ebff;border-color:#2f5bd0}
textarea{width:100%;box-sizing:border-box;min-height:56px;font:inherit}
button{font:inherit;padding:8px 16px;border:1px solid #2f5bd0;border-radius:6px;background:#2f5bd0;color:#fff;cursor:pointer}
button.sub{background:#fff;color:#2f5bd0}button:disabled{opacity:.45;cursor:default}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px;align-items:center}
</style></head><body><main>
<h1>기능 요청 항목 판정</h1>
<p>글마다 세 항목이 <b>있는지</b> 골라 주세요. 지금 지침에는 "<b>요청을 다시 말한 부분은 이유나 예시가 아니다</b>"와 "<b>헷갈리면 충족. 단, 짐작할 수 있다는 것은 애매함이 아니다</b>"가 있습니다. 이 판정이 그 경계를 정하는 근거가 됩니다. 정답은 없으니 보이는 대로 고르시면 됩니다.</p>
<div class="row"><span id="progress"></span><button class="sub" id="save">판정 파일 저장</button>
<button class="sub" id="loadbtn">저장한 파일 불러오기</button><input type="file" id="load" accept=".jsonl" hidden></div>
<div class="card"><div id="num"></div><h2 id="title"></h2><pre id="body"></pre>
<details><summary>영어 원문 보기</summary><h3 id="title_en"></h3><pre id="body_en"></pre></details></div>
<div class="card" id="questions"></div>
<div class="row"><button class="sub" id="prev">이전</button><button id="ok">확인하고 다음</button></div>
<p id="msg" role="status"></p>
</main>
<script>
const POSTS=__POSTS__, ITEMS=__ITEMS__, KEY="feature_boundary_v1_owner";
let answers={}; try{answers=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
let at=Math.max(0,POSTS.findIndex(p=>!answers[p.id]));
const $=id=>document.getElementById(id);
function show(){
  const p=POSTS[at], a=answers[p.id]||{items:{},memo:""};
  $("num").textContent=(at+1)+" / "+POSTS.length+" · "+p.id+(answers[p.id]?" · 확인함":"");
  $("title").textContent=p.title_ko; $("body").textContent=p.body_ko; $("title_en").textContent=p.title; $("body_en").textContent=p.body;
  const q=$("questions"); q.textContent="";
  ITEMS.forEach(([name,desc],i)=>{
    const f=document.createElement("fieldset"), l=document.createElement("legend"), s=document.createElement("small");
    l.textContent=name; s.textContent=desc; f.append(l,s);
    [["있음",true],["없음",false]].forEach(([t,v])=>{
      const lab=document.createElement("label"), r=document.createElement("input");
      r.type="radio"; r.name="i"+i; r.value=String(v); r.checked=a.items[name]===v; r.onchange=ready;
      lab.append(r," "+t); f.append(lab);
    });
    q.append(f);
  });
  const m=document.createElement("textarea"); m.id="memo"; m.placeholder="선택: 그렇게 고른 이유나 헷갈린 문장"; m.value=a.memo||""; q.append(m);
  $("prev").disabled=at===0; $("progress").textContent="확인한 글 "+Object.keys(answers).length+" / "+POSTS.length; ready();
}
function picked(){ return ITEMS.map(([n],i)=>[n,document.querySelector('input[name="i'+i+'"]:checked')]); }
function ready(){ $("ok").disabled=picked().some(([,e])=>!e); }
$("ok").onclick=()=>{
  const items={}; picked().forEach(([n,e])=>items[n]=e.value==="true");
  answers[POSTS[at].id]={items,memo:$("memo").value.trim()};
  try{localStorage.setItem(KEY,JSON.stringify(answers))}catch(e){}
  const last=at===POSTS.length-1; if(!last) at++; show(); scrollTo(0,0);
  $("msg").textContent=Object.keys(answers).length===POSTS.length?"12건을 모두 확인했습니다. '판정 파일 저장'을 눌러 주세요.":"";
};
$("prev").onclick=()=>{ if(at>0){at--;show();} };
$("save").onclick=()=>{
  const text=POSTS.filter(p=>answers[p.id]).map(p=>JSON.stringify({id:p.id,...answers[p.id]})).join("\\n")+"\\n";
  const link=document.createElement("a"); link.href=URL.createObjectURL(new Blob([text],{type:"application/json"}));
  link.download="owner_labels.jsonl"; link.click(); $("msg").textContent="owner_labels.jsonl을 저장했습니다.";
};
$("loadbtn").onclick=()=>$("load").click();
$("load").onchange=async e=>{
  try{ (await e.target.files[0].text()).split("\\n").filter(Boolean).forEach(line=>{const r=JSON.parse(line); answers[r.id]={items:r.items,memo:r.memo||""};});
    at=Math.max(0,POSTS.findIndex(p=>!answers[p.id])); show(); $("msg").textContent="불러왔습니다."; }
  catch(err){ $("msg").textContent="파일을 읽지 못했습니다. owner_labels.jsonl을 골라 주세요."; }
};
show();
</script></body></html>
"""

safe = lambda value: json.dumps(value, ensure_ascii=False).replace("</", "<\\/")  # noqa: E731
out = DIR / "quiz.html"
out.write_text(PAGE.replace("__POSTS__", safe(posts)).replace("__ITEMS__", safe(ITEMS)), encoding="utf-8")
print(out, len(posts), "건")
