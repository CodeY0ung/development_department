import json, re, sys
sys.path.insert(0, "data_raw")
import _scan as S
rows, multi = S.rows, S.multi
cand = json.load(open("data_raw/_cand.json"))
STRICT_E = re.compile(r"(?i)\bexpected\b|\bER\b")
STRICT_A = re.compile(r"(?i)\bactual\b|\bAR\b|what happens|what went wrong")
auto_exp = [i for i in cand["expected"] if STRICT_E.search(rows[i]["summary"]+"\n"+rows[i]["body"]) and STRICT_A.search(rows[i]["summary"]+"\n"+rows[i]["body"])]
loose_exp = [i for i in cand["expected"] if i not in auto_exp]
print("expected 자동 충족(Expected·Actual 둘 다 명시):", len(auto_exp), "| 애매:", len(loose_exp))
json.dump({"auto_exp": auto_exp, "loose_exp": loose_exp}, open("data_raw/_exp_split.json", "w"))

def ctx(text, rx, n=45):
    m = rx.search(text)
    if not m: return ""
    a, b = max(0, m.start()-n), min(len(text), m.end()+n)
    return text[a:b].replace("\n", " ")

for name, rx, lst in [("steps", S.R_STEP_HEAD, cand["steps"]), ("error", S.R_ERR, cand["error"])]:
    print(f"\n== {name} 후보 ==")
    for i in lst:
        t = rows[i]["summary"] + "\n" + rows[i]["body"]
        print(f"#{i} ...{ctx(t, rx if name=='steps' else S.R_ERR)}...")
print("\n== expected 애매 후보 (should/instead/want만 있음) ==")
for i in loose_exp:
    t = rows[i]["summary"] + "\n" + rows[i]["body"]
    print(f"#{i} ...{ctx(t, S.R_EXP, 55)}...")
