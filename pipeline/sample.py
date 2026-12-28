"""Random finished pages for an error count: the page's text and its scan in two halves, with a few letters changed on
purpose, so the checker can be checked. Give work/sample/ to an agent that has not seen the list of planted errors
(work/planted.json), then look at each finding on the scan.

usage: JOB=... sample.py ID:PAGES [ID:PAGES ...]      (e.g. hamsayeha:10)"""
import json
import random
import sys

from PIL import Image

from job import LIB, WORK

O = WORK / "sample"; O.mkdir(parents=True, exist_ok=True)
true = {}; planted = []
SW={'ت':'ن','ن':'ت','ب':'پ','د':'ر','ر':'د','س':'م','م':'س','ک':'گ','ف':'ق','ح':'خ'}
for b, k in ((a.split(':')[0], int(a.split(':')[1])) for a in sys.argv[1:]):
    t=json.load(open(LIB / b / 'text.json')); raw={p['n']:p for p in json.load(open(LIB / b / 'raw.json'))['pages']}
    s=lambda l:l if isinstance(l,str) else l[0]
    ps=[p for p in t['pages'] if sum(len(s(l).split()) for l in p['lines'])>=120]
    for p in sorted(random.sample(ps,k),key=lambda p:p['n']):
        n=f"{b}-{p['n']}"; L=[s(l) for l in p['lines']]; true[n]=sum(len(x.split()) for x in L)
        if random.random()<.45:
            i=random.randrange(3,len(L)-1); w=L[i].split(); c=[j for j,x in enumerate(w) if len(x)>3 and any(q in SW for q in x[1:-1])]
            if c:
                j=random.choice(c); q=random.choice([h for h in range(1,len(w[j])-1) if w[j][h] in SW]); old=w[j]; w[j]=old[:q]+SW[old[q]]+old[q+1:]; L[i]=' '.join(w); planted.append((n,i+1,old,w[j]))
        L+=['[note] '+x['t'] for x in p.get('notes',[])]
        open(O / f'{n}.txt', 'w').write('\n'.join(L)+'\n')
        im=Image.open(LIB / b / 'pages' / raw[p['n']]['img'].split('/')[-1]).convert('L')
        h=im.height
        for nm,a,z in (('top',.04,.53),('bottom',.47,.97)):
            c=im.crop((0,int(h*a),im.width,int(h*z))); c.thumbnail((1500,1500)); c.save(O / f'{n}-{nm}.png')
json.dump(planted,open(WORK / 'planted.json', 'w'),ensure_ascii=False)
print(true,sum(true.values()),len(planted))
