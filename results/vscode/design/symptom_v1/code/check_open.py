import json, sys, collections, re
sys.stdout.reconfigure(encoding='utf-8')
root = sys.argv[1]
meta = {m['id']: m for m in json.load(open(f'{root}/meta.json'))}
src, res, problems = {}, [], collections.defaultdict(list)
for k in range(1, 7):
    a = [json.loads(l) for l in open(f'{root}/open_{k}.jsonl', encoding='utf-8')]
    src.update({r['id']: r for r in a})
    b = []
    for n, l in enumerate(open(f'{root}/out/open_{k}.jsonl', encoding='utf-8-sig')):
        if l.strip():
            try: b.append(json.loads(l))
            except Exception: problems['bad_json'].append((k, n))
    if [r['id'] for r in a] != [r.get('id') for r in b]: problems['id_mismatch'].append(k)
    res += [{**r, 'shard': k} for r in b]
norm = lambda s: re.sub(r'\s+', ' ', s).strip()
for r in res:
    s = src.get(r['id'])
    if s is None: problems['unknown_id'].append(r['id']); continue
    if r['kind'] not in ('defect', 'feature', 'question', 'unclear'): problems['bad_kind'].append(r['id'])
    if r['kind'] == 'defect':
        text = s['title'] + '\n' + s['body']
        if not r.get('quote'): problems['no_quote'].append(r['id'])
        elif r['quote'] not in text:
            problems['quote_ws_only' if norm(r['quote']) in norm(text) else 'quote_not_found'].append(r['id'])
        if not r.get('symptom'): problems['no_symptom'].append(r['id'])
        if re.search(r'생략', r.get('quote', '')): problems['quote_has_marker'].append(r['id'])
print('rows', len(res), 'unique', len({r['id'] for r in res}))
print('problems', {k: (len(v), v[:12]) for k, v in problems.items()} or 'none')
print('kind', collections.Counter(r['kind'] for r in res).most_common())
g = collections.defaultdict(collections.Counter)
for r in res: g[meta[r['id']]['group']][r['kind']] += 1
print('kind by group', {k: dict(v) for k, v in g.items()})
print('bodies with elision marker', sum(bool(re.search(r'자 생략', s['body'])) for s in src.values()), 'of', len(src))
d = [r for r in res if r['kind'] == 'defect']
print('defect', len(d), 'with second symptom', sum(bool(r.get('second_symptom')) for r in d))
json.dump(res, open(f'{root}/open_all.json', 'w', encoding='utf-8'), ensure_ascii=False)
