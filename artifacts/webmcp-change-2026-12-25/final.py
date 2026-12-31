"""Verdict: only differences seen in both of today's readings count; one platform's rollout is counted once more, separately."""
from cmp import *; import math
A=load('r1-a.json'); B=load('r2-a.json')
SH={'create_cart','ask_business'}; MINT={'search_docs','get_site_overview','navigate_page'}
def w(k,n,q=1.96): p=k/n; d=1+q*q/n; m=p+q*q/2/n; s=q*math.sqrt(p*(1-p)/n+q*q/4/n/n); return f'{k}/{n} = {100*p:.0f} % (95 %: {100*(m-s)/d:.0f}-{100*(m+s)/d:.0f})'
rows=[]; none=collections.Counter()
for d,o in O.items():
    a,b=A.get(d),B.get(d); xs=[x for x in(compare(o,r) for r in(a,b) if r) if x is not None]
    if not xs:
        r=b or a; none['refused or error' if not r or r.get('error') or r.get('status')!=200 else 'page opens, no tools']+=1; continue
    names={n for r in(a,b) for n in today(r)}
    if len(xs)==1 and any(xs[0].values()) : one=True      # second reading failed: weaker evidence
    else: one=False
    x=xs[0] if len(xs)==1 else {k:[v for v in xs[0][k] if v in xs[1][k]] for k in xs[0]}
    plat='shopify' if SH<=names or {'search_catalog','browse_store','proceed_to_checkout'}<=names else 'mintlify' if MINT<=names else ''
    rows.append(dict(domain=d,platform=plat,oct=o['n'],one=one,**x))
ART={'klipvia.miztton.com','docs.verifone.com'}   # read by hand: my parser's leftover; numbers only
ch=lambda r:r['domain'] not in ART and any(r[k] for k in('added','gone','text','params'))
json.dump(rows,open(P+'/final.json','w'),ensure_ascii=False,indent=0)
if __name__=='__main__':
    print('sites compared',len(rows),dict(none),'second reading',len(B)); print('read twice and equal twice:',sum(1 for d in B if d in A and compare(O[d],A[d])==compare(O[d],B[d])))
    print('changed',w(sum(map(ch,rows)),len(rows)),'| evidence from one reading only',sum(ch(r) and r['one'] for r in rows))
    for p in('shopify','mintlify',''): q=[r for r in rows if r['platform']==p]; print(p or 'own tools',w(sum(map(ch,q)),len(q)))
    q=[r for r in rows if not r['platform']]
    for k,t in(('added','new tool'),('gone','tool gone'),('text','description rewritten'),('params','parameters')): print('  own,',t,sum(bool(r[k]) for r in q))
    print('  own, only one word class: only text',sum(bool(r['text']) and not(r['added'] or r['gone'] or r['params']) for r in q),'| same tool names, other meaning possible',sum(bool(r['text'] or r['params']) for r in q))
    for r in q:
        if ch(r): print(r['domain'],r['oct'],'+',r['added'][:4],'-',r['gone'][:4],'t',r['text'][:3],'p',[z[0] for z in r['params']][:3])
