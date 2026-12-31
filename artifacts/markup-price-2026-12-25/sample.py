"""Random product-page addresses, one per registered domain, from random blocks of the Common Crawl index CC-MAIN-2026-51."""
import json,random,re,sys,urllib.request,zlib,time
from concurrent.futures import ThreadPoolExecutor
N,SEED,OUT=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
BASE='https://data.commoncrawl.org/cc-index/collections/CC-MAIN-2026-51/indexes/cdx-%05d.gz'
R=random.Random(SEED)
PROD=re.compile(r'/(products?|produkt[ey]?|produits?|productos?|prodott[io]|produtos?|shop|item|items|pd|dp|p|store|catalog|tuote|artikel|tovar|goods)/[^/?]{6,}[^?]*$',re.I)
SKIP=re.compile(r'/(category|categorie|kategori|collections?|tag|brand|page|cart|account|search|feed|blog|author|reviews?)(/|-|$)',re.I)
def get(u,h={},m='GET'):
    return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'price-markup-check/1.0',**h},method=m),timeout=25)
def block(job):
    f,frac=job
    try:
        size=int(get(BASE%f,m='HEAD').headers['Content-Length']); o=int(frac*(size-900000))
        b=get(BASE%f,{'Range':'bytes=%d-%d'%(o,o+700000)}).read()
    except Exception as e: return ('err',str(e)[:60])
    i=-1
    while True:
        i=b.find(b'\x1f\x8b\x08',i+1)
        if i<0: return ('err','no block')
        try:
            d=zlib.decompressobj(31); t=d.decompress(b[i:])
            if d.eof and t.count(b'\n')>500: return ('ok',t.decode('utf-8','replace'))
        except zlib.error: pass
t0=time.time(); hosts={}; ok=err=lines=0; reasons={}
with ThreadPoolExecutor(6) as ex:
    for kind,v in ex.map(block,[(R.randrange(300),R.random()) for _ in range(N)]):
        if kind=='err': err+=1; reasons[v]=reasons.get(v,0)+1; continue
        ok+=1
        for l in v.splitlines():
            lines+=1
            try: surt,_,js=l.split(' ',2); d=json.loads(js)
            except ValueError: continue
            if d.get('status')!='200' or 'html' not in d.get('mime-detected',d.get('mime','')): continue
            u=d['url']; path=re.sub(r'^https?://[^/]+','',u)
            if not PROD.search(path) or SKIP.search(path): continue
            dom='.'.join(surt.split(')')[0].split(',')[:3 if re.match(r'[a-z]{2},(com?|net|org|gov|edu|ac)\b',surt) else 2])
            hosts.setdefault(dom,[]).append(u)
out=[{'domain':k,'url':R.choice(v),'seen':len(v)} for k,v in hosts.items()]; R.shuffle(out)
json.dump(out,open(OUT,'w'),indent=0)
print('blocks',ok,'err',err,reasons,'lines',lines,'domains',len(out),'sec',round(time.time()-t0)); print([x['url'][:90] for x in out[:12]])
