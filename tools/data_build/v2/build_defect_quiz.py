"""판단이 갈리는 결함 글을 소유자가 판정하는 퀴즈(HTML)를 만든다. 모델 호출 없음.

실행: python tools/data_build/v2/build_defect_quiz.py
읽는 것: results/vscode/design/defect_boundary_v1/ 의 merge.json(퀴즈에 넣을 id), written.jsonl의 id·title·body, translations_ko.jsonl
화면에는 글의 분류, 작성 의도, 채점자나 모델의 답을 넣지 않는다.
결과: quiz.html -> 저장하면 defect_owner_labels.jsonl
"""
import json
from pathlib import Path

DIR = Path(__file__).resolve().parents[3] / "results" / "vscode" / "design" / "defect_boundary_v1"
# 보기와 설명은 symptom_v5, score_v5 지침의 문장을 옮겼다.
SYMPTOMS = [
    ("비정상종료", "VS Code 앱, 창, 확장 호스트처럼 쓰던 것이 꺼지거나 충돌한다(메모리 부족으로 꺼지는 것 포함)"),
    ("멈춤", "화면이 얼어 입력할 수 없거나(몇 초 뒤 풀려도 포함), 로딩·진행 표시가 끝나지 않는다"),
    ("성능저하", "결국 동작하지만 늦거나 버벅인다. 또는 메모리·CPU·디스크를 지나치게 쓰거나 계속 늘어난다"),
    ("데이터손실", "파일, 작업, 기록, 설정이 지워지거나 덮어써지거나 되돌려지거나 잘리거나, 의도하지 않게 저장·이동된다. 사라졌다는데 남아 있는지 알 수 없는 경우도 포함"),
    ("표시·안내이상", "보이거나 들려야 할 것이 잘못됐다(깨짐, 겹침, 빈 화면, 색·문구 오류, 있어야 할 항목·버튼·파일이 안 나타남). 동작이나 처리 결과가 틀린 것은 넣지 않는다"),
    ("작업실패", "하려던 일이나 저절로 되어야 할 일이 완료되지 않는다(오류, 거부·차단, 눌러도 아무 일이 없음)"),
    ("다르게동작", "실행은 되지만 설정·선택·기대와 다르게 처리하거나 틀린 결과를 낸다"),
    ("기타", "결함이지만 위 어디에도 맞지 않는다 (혼자만 고른다)"),
    ("판단불가", "결함이지만 글만으로 어떤 증상인지 알 수 없다 (혼자만 고른다)"),
]
ALONE = ["기타", "판단불가"]
ITEMS = [
    ("환경", "있음: VS Code(또는 문제가 난 확장)의 구체적 버전과 OS가 둘 다 있다(OS는 글만 보고 알 수 있으면 인정). 없음: 둘 중 하나만, 채널 이름만, 빈 양식 칸"),
    ("재현 절차", "있음: 문제를 일으키려고 따라 해야 하는 행동이 두 단계 이상 순서대로. 마지막 행동 앞의 준비 행동도 각각 한 단계. 안 셈: 이미 설정된 상태, 배경 설명, 업데이트·설치처럼 한 번 일어난 일"),
    ("기대 대 실제", "있음: 기대한 동작을 직접 적었다(Expected, should, ~될 줄 알았다, 전에는 됐다, X 대신 Y, 다른 환경에서는 정상). 없음: 증상만, 업데이트 시점만, '고쳐 주세요'만, 짐작할 수만 있는 경우"),
    ("근거 자료", "있음: 오류 문구·코드, 로그, 코드 조각, 재현 저장소, 스크린샷·영상·로그 파일 첨부. 없음: 증상 설명만, 오류를 풀어 쓴 말, 빈 Logs 칸, 자동으로 붙는 시스템 정보"),
]
RULES = [
    "증상은 사용자에게 무엇이 어떻게 잘못 보이거나 들리는가입니다. 원인, 기능 이름, 해결 방법은 증상이 아닙니다.",
    "글쓴이가 문제로 보고한 서로 다른 증상은 각각 붙입니다. 하나의 현상이나 원인과 결과는 하나로 셉니다.",
    "지나가는 말, 추측, 이미 해결된 과거의 문제, 다른 이슈 얘기는 붙이지 않습니다.",
    "① 작업물(파일, 대화, 설정 등)이 지워지거나 바뀌었거나 남아 있는지 알 수 없으면 데이터손실. 남아 있는 것이 확인되고 화면에만 안 보이면 표시·안내이상. 모델·메뉴·옵션이 안 보이는 것은 표시·안내이상.",
    "② 쓰던 것이 꺼지면 비정상종료. 안의 보조 프로그램만 죽고 VS Code는 쓸 수 있으면 작업실패.",
    "③ 얼었거나 끝나지 않으면 멈춤, 늦게라도 끝나면 성능저하. 버튼·기능 하나만 반응이 없으면 작업실패.",
    "④ 실행돼야 할 것이 안 되면 작업실패, 되지만 틀리면 다르게동작. 표시·안내이상은 나타나는 모습이 잘못일 때입니다.",
    "⑤ 메뉴·버튼이 보이지만 비활성이면 작업실패, 아예 안 나타나면 표시·안내이상.",
    "항목은 어떤 문장이 해당하는지 헷갈리면 있음입니다. 단, 짐작할 수 있다는 것은 애매함이 아닙니다.",
]


def read(name):
    return [json.loads(line) for line in open(DIR / name, encoding="utf-8") if line.strip()]


ids = json.loads((DIR / "merge.json").read_text(encoding="utf-8"))["owner_quiz"]
ko = {t["id"]: t for t in read("translations_ko.jsonl")}
written = {r["id"]: r for r in read("written.jsonl")}
assert set(ko) == set(ids), sorted(set(ids) ^ set(ko))
posts = [{"id": i, "title": written[i]["title"], "body": written[i]["body"], "title_ko": ko[i]["title_ko"], "body_ko": ko[i]["body_ko"]} for i in ids]

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>결함 글 판정</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f6f7f9;color:#1b2130;font:15px/1.65 "Noto Sans KR","Malgun Gothic",system-ui,sans-serif}
main{height:100vh;display:flex;flex-direction:column;padding:10px 16px 12px;gap:10px}
header{display:flex;gap:14px;flex-wrap:wrap;align-items:center}
h1{font-size:18px;margin:0}
.split{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}
.pane{background:#fff;border:1px solid #dde1ea;border-radius:8px;min-height:0;display:flex;flex-direction:column}
.scroll{overflow:auto;padding:14px 18px;flex:1;min-height:0}
#title{font-size:19px;margin:6px 0 0}#body{font-size:16px;line-height:1.8}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font-family:inherit;margin:10px 0 0}
details>ul{margin:6px 0 0;max-height:30vh;overflow:auto}
fieldset{border:0;border-top:1px solid #e7e9f0;margin:0;padding:12px 0}
fieldset:first-child{border-top:0;padding-top:0}
legend{font-weight:700;padding:0}small{display:block;color:#5b6477;line-height:1.5}
.opts{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:6px;margin-top:8px}
.opt{display:flex;gap:8px;align-items:flex-start;border:1px solid #c9cfdd;border-radius:6px;padding:7px 10px;cursor:pointer}
.opt input{margin-top:6px}
.yn{display:inline-block;margin:8px 10px 0 0;border:1px solid #c9cfdd;border-radius:6px;padding:6px 18px;cursor:pointer}
label:has(input:checked){background:#e3ebff;border-color:#2f5bd0}
textarea{width:100%;min-height:56px;font:inherit}
button{font:inherit;padding:7px 14px;border:1px solid #2f5bd0;border-radius:6px;background:#2f5bd0;color:#fff;cursor:pointer}
button.sub{background:#fff;color:#2f5bd0}button:disabled{opacity:.45;cursor:default}
.foot{display:flex;gap:8px;align-items:center;border-top:1px solid #dde1ea;padding:10px 18px}
#msg{margin:0}
@media (max-width:860px){main{height:auto}.split{grid-template-columns:minmax(0,1fr)}.scroll{overflow:visible}}
</style></head><body><main>
<header><h1>결함 글 판정</h1><span id="progress"></span><button class="sub" id="save">판정 파일 저장</button>
<button class="sub" id="loadbtn">저장한 파일 불러오기</button><input type="file" id="load" accept=".jsonl" hidden><p id="msg" role="status"></p></header>
<details><summary>안내와 판정 규칙 보기</summary><p>모두 결함 보고입니다. 글마다 <b>증상을 하나 이상 고르고</b>(여러 개 가능), <b>네 항목이 있는지</b> 골라 주세요. 일부러 헷갈리게 쓴 글이 섞여 있습니다. 지침으로 정하기 어려우면 보이는 대로 고르고 메모를 남겨 주세요. 그 메모가 새 규칙의 근거가 됩니다.</p><ul id="rules"></ul></details>
<div class="split">
<section class="pane" aria-label="문의 내용"><div class="scroll" id="postpane"><div id="num"></div><h2 id="title"></h2><pre id="body"></pre>
<details><summary>원문 보기</summary><h3 id="title_en"></h3><pre id="body_en"></pre></details></div></section>
<section class="pane" aria-label="판정 선택지"><div class="scroll" id="questions"></div>
<div class="foot"><button class="sub" id="prev">이전</button><button id="ok">확인하고 다음</button></div></section>
</div>
</main>
<script>
const POSTS=__POSTS__, SYMPTOMS=__SYMPTOMS__, ALONE=__ALONE__, ITEMS=__ITEMS__, RULES=__RULES__, KEY="defect_boundary_v1_owner";
let answers={}; try{answers=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
let at=Math.max(0,POSTS.findIndex(p=>!answers[p.id]));
const $=id=>document.getElementById(id);
RULES.forEach(t=>{const li=document.createElement("li"); li.textContent=t; $("rules").append(li);});
function field(title,desc){
  const f=document.createElement("fieldset"), l=document.createElement("legend"); l.textContent=title; f.append(l);
  if(desc){const s=document.createElement("small"); s.textContent=desc; f.append(s);} return f;
}
function show(){
  const p=POSTS[at], a=answers[p.id]||{symptoms:[],items:{},memo:""};
  $("num").textContent=(at+1)+" / "+POSTS.length+" · "+p.id+(answers[p.id]?" · 확인함":"");
  $("title").textContent=p.title_ko; $("body").textContent=p.body_ko; $("title_en").textContent=p.title; $("body_en").textContent=p.body;
  const q=$("questions"); q.textContent="";
  const sf=field("증상 (여러 개 가능)");
  const grid=document.createElement("div"); grid.className="opts";
  SYMPTOMS.forEach(([name,desc])=>{
    const lab=document.createElement("label"), c=document.createElement("input"), t=document.createElement("span"), b=document.createElement("b"), s=document.createElement("small");
    lab.className="opt"; c.type="checkbox"; c.name="sym"; c.value=name; c.checked=a.symptoms.includes(name);
    c.onchange=()=>{ if(c.checked){ document.querySelectorAll('input[name="sym"]').forEach(o=>{ if(o!==c&&(ALONE.includes(name)||ALONE.includes(o.value))) o.checked=false; }); } ready(); };
    b.textContent=name; s.textContent=desc; t.append(b,s); lab.append(c,t); grid.append(lab);
  });
  sf.append(grid);
  q.append(sf);
  ITEMS.forEach(([name,desc],i)=>{
    const f=field(name,desc);
    [["있음",true],["없음",false]].forEach(([t,v])=>{
      const lab=document.createElement("label"), r=document.createElement("input");
      lab.className="yn"; r.type="radio"; r.name="i"+i; r.value=String(v); r.checked=a.items[name]===v; r.onchange=ready;
      lab.append(r," "+t); f.append(lab);
    });
    q.append(f);
  });
  const m=document.createElement("textarea"); m.id="memo"; m.placeholder="선택: 그렇게 고른 이유나 헷갈린 문장"; m.value=a.memo||""; q.append(m);
  $("prev").disabled=at===0; $("progress").textContent="확인한 글 "+Object.keys(answers).length+" / "+POSTS.length; ready();
}
function symptoms(){ return [...document.querySelectorAll('input[name="sym"]:checked')].map(c=>c.value); }
function picked(){ return ITEMS.map(([n],i)=>[n,document.querySelector('input[name="i'+i+'"]:checked')]); }
function ready(){ $("ok").disabled=!symptoms().length||picked().some(([,e])=>!e); }
$("ok").onclick=()=>{
  const items={}; picked().forEach(([n,e])=>items[n]=e.value==="true");
  answers[POSTS[at].id]={symptoms:symptoms(),items,memo:$("memo").value.trim()};
  try{localStorage.setItem(KEY,JSON.stringify(answers))}catch(e){}
  const last=at===POSTS.length-1; if(!last) at++; show(); top_();
  $("msg").textContent=Object.keys(answers).length===POSTS.length?POSTS.length+"건을 모두 확인했습니다. '판정 파일 저장'을 눌러 주세요.":"";
};
$("prev").onclick=()=>{ if(at>0){at--;show();top_();} };
function top_(){ $("postpane").scrollTop=0; $("questions").scrollTop=0; scrollTo(0,0); }
$("save").onclick=()=>{
  const text=POSTS.filter(p=>answers[p.id]).map(p=>JSON.stringify({id:p.id,...answers[p.id]})).join("\\n")+"\\n";
  const link=document.createElement("a"); link.href=URL.createObjectURL(new Blob([text],{type:"application/json"}));
  link.download="defect_owner_labels.jsonl"; link.click(); $("msg").textContent="defect_owner_labels.jsonl을 저장했습니다.";
};
$("loadbtn").onclick=()=>$("load").click();
$("load").onchange=async e=>{
  try{ (await e.target.files[0].text()).split("\\n").filter(Boolean).forEach(line=>{const r=JSON.parse(line); answers[r.id]={symptoms:r.symptoms,items:r.items,memo:r.memo||""};});
    at=Math.max(0,POSTS.findIndex(p=>!answers[p.id])); show(); $("msg").textContent="불러왔습니다."; }
  catch(err){ $("msg").textContent="파일을 읽지 못했습니다. defect_owner_labels.jsonl을 골라 주세요."; }
};
show();
</script></body></html>
"""

safe = lambda value: json.dumps(value, ensure_ascii=False).replace("</", "<\\/")  # noqa: E731
page = PAGE
for key, value in (("__POSTS__", posts), ("__SYMPTOMS__", SYMPTOMS), ("__ALONE__", ALONE), ("__ITEMS__", ITEMS), ("__RULES__", RULES)):
    page = page.replace(key, safe(value))
out = DIR / "quiz.html"
out.write_text(page, encoding="utf-8")
print(out, len(posts), "건")
