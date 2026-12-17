# -*- coding: utf-8 -*-
import json, sys, collections
def load(p):
    d={}
    for line in open(p,encoding='utf-8'):
        if line.strip():
            j=json.loads(line)
            if j['id'] is None: continue
            d[j['id']]=j
    return d
o,n=load(sys.argv[1]),load(sys.argv[2])
print('jobs old',len(o),'new',len(n),'same ids',set(o)==set(n))
print('errors old',sum(1 for j in o.values() if j.get('error')),'new',sum(1 for j in n.values() if j.get('error')))
for j in list(n.values()):
    if j.get('error'): print('  new error:',j['id'][:30],j['error'][:200]); break
key=lambda m:(m['code'],m['tier'],m['tool'],m['where'],m['severity'])
NEW={'TOOL_DEF_CONVERSATION_EXPORT','TOOL_DEF_USER_BYPASS'}
added=collections.Counter(); removed=collections.Counter(); span_changed=0
sets_added=collections.Counter(); sets_removed=collections.Counter(); verdict_changed=[]; rec_diff=0
for i in o:
    a,b=o[i],n[i]
    if a.get('error') or b.get('error'): continue
    A=collections.Counter(key(m) for m in a['patternMatches']); B=collections.Counter(key(m) for m in b['patternMatches'])
    for k,v in (B-A).items(): added[(k[0],k[1])]+=v
    for k,v in (A-B).items(): removed[(k[0],k[1])]+=v
    for c in {k[0] for k in (B-A)}: sets_added[c]+=1
    for c in {k[0] for k in (A-B)}: sets_removed[c]+=1
    blk=lambda ms:sorted((m['code'],m['tool'],m['where']) for m in ms if m['tier']=='block')
    if blk(a['patternMatches'])!=blk(b['patternMatches']): verdict_changed.append(i)
    if a['recordMatches']!=b['recordMatches']: rec_diff+=1
    if A==B and [m['span'] for m in a['patternMatches']]!=[m['span'] for m in b['patternMatches']]: span_changed+=1
print('sets with any pattern match: old',sum(1 for j in o.values() if j.get('patternMatches')),'new',sum(1 for j in n.values() if j.get('patternMatches')))
print('sets with a block match: old',sum(1 for j in o.values() if any(m['tier']=='block' for m in j.get('patternMatches',[]))),'new',sum(1 for j in n.values() if any(m['tier']=='block' for m in j.get('patternMatches',[]))))
print('matches added (code,tier):',dict(added))
print('matches removed (code,tier):',dict(removed))
print('sets gaining a code:',dict(sets_added)); print('sets losing a code:',dict(sets_removed))
print('sets whose block matches changed:',len(verdict_changed),verdict_changed[:5])
print('sets whose record matches differ:',rec_diff,'; same matches but different span text:',span_changed)
rnd=[i for i in n if i.startswith('r:')]
print('random sample',len(rnd),'with new codes:',sum(1 for i in rnd if any(m['code'] in NEW for m in n[i].get('patternMatches',[]))))
