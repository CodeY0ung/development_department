import json, sys, collections, re
sys.stdout.reconfigure(encoding='utf-8')
root = sys.argv[1]
OPTS = ['비정상종료', '멈춤', '느림', '자원과다', '데이터손실', '화면표시이상', '항목안보임', '작업실패', '다르게동작', '기타', '없음', '판단불가']
src, A, B, prob = {}, {}, {}, []
for k in (1, 2, 3):
    rows = [json.loads(l) for l in open(f'{root}/fit_{k}.jsonl', encoding='utf-8')]
    src.update({r['id']: r for r in rows})
    for tag, store in (('A', A), ('B', B)):
        out = [json.loads(l) for l in open(f'{root}/out/fit_{k}_{tag}.jsonl', encoding='utf-8-sig') if l.strip()]
        if [r['id'] for r in out] != [r['id'] for r in rows]: prob.append((k, tag, 'id'))
        prob += [(k, tag, r['id'], r['symptom']) for r in out if r['symptom'] not in OPTS]
        store.update({r['id']: r for r in out})
print('problems', prob or 'none', '| rows', len(src))
for i in (342278, 303387, 350201, 349353, 340983, 341248, 341469, 350155, 341396):
    print(' reported-truncated', i, 'marker in file:', '자 생략' in src[i]['body'] if i in src else 'not in fit')
ids = list(src)
a = [A[i]['symptom'] for i in ids]; b = [B[i]['symptom'] for i in ids]
n = len(ids); po = sum(x == y for x, y in zip(a, b)) / n
ca, cb = collections.Counter(a), collections.Counter(b)
pe = sum(ca[o] * cb[o] for o in OPTS) / n**2
print(f'agreement {sum(x==y for x,y in zip(a,b))}/{n} = {po:.3f}, kappa {(po-pe)/(1-pe):.3f}')
for tag, f in (('marker', True), ('full', False)):
    s = [i for i in ids if ('자 생략' in src[i]['body']) == f]
    print(f'  {tag}: {sum(A[i]["symptom"]==B[i]["symptom"] for i in s)}/{len(s)}')
print('option | A | B | both | per-option agreement 2*both/(A+B)')
for o in OPTS:
    both = sum(x == y == o for x, y in zip(a, b))
    print(f'{o} | {ca[o]} | {cb[o]} | {both} | {2*both/(ca[o]+cb[o]) if ca[o]+cb[o] else 0:.2f}')
pairs = collections.Counter(tuple(sorted((x, y), key=OPTS.index)) for x, y in zip(a, b) if x != y)
print('disagreement pairs', pairs.most_common(14))
for p, _ in pairs.most_common(5):
    ex = [i for i in ids if {A[i]['symptom'], B[i]['symptom']} == set(p)][:5]
    print('--', p)
    for i in ex: print('  ', i, src[i]['title'][:130])
dec = [o for o in OPTS[:10]]
d = [(x, y) for x, y in zip(a, b) if x in dec and y in dec]
print('both-say-defect', len(d), 'agree', sum(x == y for x, y in d), f'{sum(x==y for x,y in d)/len(d):.3f}')
