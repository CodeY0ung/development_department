import json, re, collections
rows = [json.loads(l) for l in open("data_raw/bugzilla_eval_250.jsonl", encoding="utf-8")]
multi = [json.loads(l) for l in open("data_raw/labels_250_multi_def1.jsonl", encoding="utf-8")]

R_EXP = re.compile(r"(?i)\bexpected\b|\bexpected (?:result|behavior|behaviour|results)\b|\bER\b|\bshould\b|instead of|\bwant\b|원래")
R_ACT = re.compile(r"(?i)\bactual\b|\bAR\b|what happens|what went wrong|\bresults?:")
R_STEP_HEAD = re.compile(r"(?i)\bSTR\b|steps? to reproduce|steps?:|to reproduce")
R_NUM = re.compile(r"(?m)^\s*(?:[-*]\s*)?\d+[.)]\s+\S")
R_BUL = re.compile(r"(?m)^\s*[-*]\s+\S")
R_ERR = re.compile(r"(?i)TypeError|ReferenceError|Exception|NS_ERROR|\berror\s*[:`\"]|\bERROR\b\s*-|Uncaught|stack ?trace|SIGSEGV|assertion|JavaScript Error|\bE-\d+|\bpanic\b|\[fluent\]|console")
R_ENV = re.compile(r"(?i)Windows|\bWin ?\d|macOS|Mac OS|OS X|Linux|Ubuntu|Fedora|Debian|Android|\biOS\b|iPadOS|iPhone|Pixel|Galaxy|Firefox/\d+|Firefox \d{2,3}|Nightly \d{2,3}|Beta \d{2,3}|\b\d{3}\.0a1\b|\b\d{3}\.0b\d|Thunderbird \d{2,3}|TB \d{2,3}|Release \d{2,3}|version \d")
R_TIM = re.compile(r"(?i)\bsince\b|for (?:almost )?(?:a|\d+) (?:year|month|week|day)s?|yesterday|recently|always|every time|sometimes|intermittent|often|frequently|randomly|occasionally|\d+ (?:days|weeks|months|years)|last (?:week|month)|ever since|regularly|first time|each time")

def feats(text):
    num = len(R_NUM.findall(text))
    bul = len(R_BUL.findall(text))
    steps = bool(R_STEP_HEAD.search(text)) and (num >= 2 or (bul >= 2 and R_STEP_HEAD.search(text)))
    expected = bool(R_EXP.search(text)) and bool(R_ACT.search(text))
    return {"env": bool(R_ENV.search(text)), "steps": steps, "expected": expected,
            "timing": bool(R_TIM.search(text)), "error": bool(R_ERR.search(text))}

keys = ["env", "steps", "expected", "timing", "error"]
cand = collections.defaultdict(list)
for i, r in enumerate(rows):
    f = feats(r["summary"] + "\n" + r["body"])
    gold = multi[i]["bits"]
    for k_i, k in enumerate(keys):
        if f[k] and gold[k_i] == "0":
            cand[k].append(i)
for k in keys:
    print(k, "정규식=1·정답=0:", len(cand[k]))
json.dump({k: v for k, v in cand.items()}, open("data_raw/_cand.json", "w"))
