"""October state of random sites from the open pages of the Browser Use WebMCP directory, then their robots.txt."""
import json,random,re,sys,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
sys.path.insert(0,sys.argv[1]+'/../pricegap')
import pre
P=sys.argv[1]; pre.UA='Mozilla/5.0 (compatible; webmcp-count/1.0)'; pre.TOKEN='webmcp-count'
D=json.load(open(P+'/dir.json')); random.Random(20261225).shuffle(D)
def page(d):
    for k in range(3):
        try: m=open(f'{P}/raw/{d}.md').read() if __import__('os').path.exists(f'{P}/raw/{d}.md') else pre.get(f'https://browser-use.com/webmcp/{d}.md',900000)[1]; open(f'{P}/raw/{d}.md','w').write(m); break
        except Exception as e: err=type(e).__name__; time.sleep(2)
    else: return {'domain':d,'pre':'directory '+err}
    u=re.search(r'\[Open [^\]]*\]\((https?://[^)\s]+)\)',m); b=re.search(r'(?s)\n## \d+ tools?\n(.*?)\n(?:Tools?\n\n\d+|## )',m); n=re.search(r'\n## (\d+) tools?\n',m)
    if not(u and b): return {'domain':d,'pre':'page not understood'}
    T=[]
    for x in re.split(r'\n(?=-   `)',b[1]):
        k=re.match(r'\s*-   `([^`]+)`([^\n]*)\n?(.*)',x,re.S)
        if not k: continue
        L=[l.strip() for l in re.split(r'\n[ \t]*\n',k[3].strip()) if l.strip()]; ps=None
        if L and all(re.match(r'^[^\s:,]+(: [^,]+)?$',q) for q in L[-1].replace(', … (list cut; the site may define more)','').split(', ')) and (len(L)>1 or ': ' in L[-1]): ps=L.pop()
        T.append({'name':k[1],'mark':k[2].strip(),'desc':' '.join(' '.join(L).split()),'params':ps})
    w=re.search(r'Registered with\s+([^\n]+)',m); c=re.search(r'Re-checked\s+([^\n]+)',m); cat=re.search(r'\n([A-Z][^\n·]+) · '+re.escape(d),m)
    return {'domain':d,'url':u[1],'n':int(n[1]),'tools':T,'with':w and w[1],'rechecked':bool(c),'cat':cat and cat[1]}
def robots(x):
    if 'pre' in x: return x
    s=urlsplit(x['url'])
    try: rb=pre.get(f'{s.scheme}://{s.netloc}/robots.txt',300000)[1]
    except urllib.error.HTTPError as e:
        if e.code in(401,403,429) or e.code>=500: x['pre']='robots refused %d'%e.code; return x
        rb=''
    except Exception as e: rb=''
    x['pre']='ok' if pre.allowed(rb,s.path or '/') else 'robots disallow'; return x
t=time.time()
with ThreadPoolExecutor(8) as ex: L=list(ex.map(page,D[:int(sys.argv[2])]))
with ThreadPoolExecutor(40) as ex: L=list(ex.map(robots,L))
json.dump(L,open(P+'/oct2.json','w'),ensure_ascii=False,indent=0)
import collections; ok=[x for x in L if x['pre']=='ok']
print(len(L),collections.Counter(x['pre'] for x in L),collections.Counter(x.get('with') for x in ok),'listed fully',sum(len(x['tools'])==x['n'] for x in ok),'tools',sum(len(x['tools']) for x in ok),'no params',sum(t['params'] is None for x in ok for t in x['tools']),round(time.time()-t),'s')
for x in ok[:3]: print(x['url'],x['n'],x['tools'][0])
print([ (x['domain'],x['n'],len(x['tools'])) for x in ok if len(x['tools'])!=x['n']][:8])
