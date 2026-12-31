"""October directory record against today's readings of the same address."""
import json,re,sys,os,collections,html
P=os.path.dirname(os.path.abspath(__file__))
O={x['domain']:x for x in json.load(open(P+'/oct2.json')) if x['pre']=='ok'}
def load(*fs):
    R={}
    for f in fs:
        if os.path.exists(P+'/'+f):
            for r in json.load(open(P+'/'+f)): R[r['domain']]=r
    return R
norm=lambda s:re.sub(r'\s+',' ',html.unescape(re.sub(r'\\([\\`*_{}\[\]()#+.!|<>~-])',r'\1',s or ''))).strip()
flat=lambda s:re.sub(r'[\W_]+','',norm(s)).lower()   # markdown loses characters: compare letters and digits only
def octtool(t):
    ps=t['params']
    if ps is None: return norm(t['desc']),None
    q=[re.match(r'[^\s:,]+',x)[0].rstrip('?') for x in norm(ps).replace(', … (list cut; the site may define more)','').split(', ')]
    return norm(t['desc']),(sorted(q),'list cut' in ps)
def today(r):
    T={}
    for t in (r or {}).get('tools') or []: T[norm(t['name'])]=t
    return T
def compare(o,r):
    now=today(r)
    if not now: return None
    old={norm(t['name']):octtool(t) for t in o['tools']}; full=len(o['tools'])==o['n']
    added=sorted(set(now)-set(old)) if full else []; gone=sorted(set(old)-set(now)); text=[];par=[]
    for n in set(old)&set(now):
        d,ps=old[n]; cut=d.endswith('…'); a=flat(d.rstrip('…')); b=flat(now[n]['description'])
        if (not b.startswith(a[:-3] if cut else a)) if cut else a!=b: text.append(n)
        q=sorted(((now[n].get('schema') or {}).get('properties') or {}).keys())
        if ps is not None and not now[n].get('form'):   # no line in the directory = not recorded, not counted
            a_,b_=set(map(flat,ps[0])),set(map(flat,q))
            if (a_-b_) if ps[1] else a_!=b_: par.append((n,ps[0],q))
    return dict(added=added,gone=gone,text=text,params=par)
if __name__=='__main__':
    A=load('r1-a.json'); B=load('r2-a.json'); print('read',len(A),len(B))
    C=collections.Counter(); out=[]
    for d,o in O.items():
        a,b=A.get(d),B.get(d)
        if not a: continue
        x=compare(o,a); y=compare(o,b) if b else x
        if x is None and y is None: C['no tools today']+=1; out.append(dict(domain=d,kind='none',status=a.get('status'),err=a.get('error'),title=a.get('title'),n=o['n'],textLen=a.get('textLen'))); continue
        x=x or y; y=y or x
        both={k:[v for v in x[k] if v in y[k]] for k in x}; kinds=[k for k in both if both[k]]; C['changed' if kinds else 'same']+=1
        for k in kinds: C[k]+=1
        if not kinds and any(x[k] or y[k] for k in x): C['(differs in one reading only)']+=1
        out.append(dict(domain=d,kind='changed' if kinds else 'same',n=o['n'],**both))
    json.dump(out,open(P+'/cmp.json','w'),ensure_ascii=False,indent=0); print(C)
    n=int(sys.argv[1]) if len(sys.argv)>1 else 25
    for r in [r for r in out if r['kind']=='changed'][:n]: print(r['domain'],'oct',r['n'],'| +',r['added'][:5],'| -',r['gone'][:5],'| text',r['text'][:3],'| par',[(a,b,c) for a,b,c in r['params']][:1])
