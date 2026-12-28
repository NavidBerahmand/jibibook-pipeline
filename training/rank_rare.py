import json,os,re
from collections import Counter,defaultdict
ids=set(l.strip().split('/')[1] for l in open('/private/tmp/claude-501/s/989810697978/scratchpad/ids.txt') if l.strip())
AR=re.compile(r'[ء-ی]+')
def norm(w): return w.replace('ي','ی').replace('ك','ک').replace('‌','')
pages={}; freq=Counter(); booksof=defaultdict(set)
for b in sorted(os.listdir('library')):
    p=f'library/{b}/raw.json'
    if not os.path.exists(p): continue
    r=json.load(open(p))
    for pg in r['pages']:
        ws=[norm(m) for l in pg['lines'] if l.get('role')=='body' for w in l.get('words',[]) for m in AR.findall(w[0])]
        ws=[w for w in ws if len(w)>=3]
        if len(ws)<60: continue
        pages[(b,pg['n'])]=ws
        for w in set(ws): freq[w]+=1; booksof[w].add(b)
# a word is "known" if it appears in at least 2 other books
res=defaultdict(list)
for (b,n),ws in pages.items():
    rare=sum(1 for w in ws if len(booksof[w]-{b})<2)/len(ws)
    res[b].append((rare,n))
print('p734:', [x for x in res['seyr-hekmat'] if x[1]==734])
rows=[]
for b,v in res.items():
    v.sort(reverse=True); rates=[x[0] for x in v]
    bad=sum(r>0.12 for r in rates)
    rows.append((sorted(rates)[len(rates)//2],b,bad,len(rates),v[:3]))
rows.sort(reverse=True)
src=lambda b:'new' if b in ids else ('held' if not os.popen(f'git ls-files library/{b}/raw.json').read() else 'old')
print(f"{'book':24}{'src':5}{'median':>7}{'bad>12%':>8}{'pages':>6}  worst")
for med,b,bad,n,w in rows[:30]: print(f"{b:24}{src(b):5}{med*100:6.1f}%{bad:8}{n:6}  "+' '.join(f"p{p}:{r*100:.0f}%" for r,p in w))
