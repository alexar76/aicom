"""Keep the pages that robots.txt lets us read and that carry a schema.org price in JSON-LD. One robots.txt and one page per shop."""
import json,re,sys,time,gzip,ssl,collections,socket
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
import urllib.request,urllib.error
UA='Mozilla/5.0 (compatible; price-markup-check/1.0)'; TOKEN='price-markup-check'
def get(u,cap):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA,'Accept':'text/html,*/*','Accept-Language':'en','Accept-Encoding':'gzip'}),timeout=12)
    b=r.read(cap)
    if r.headers.get('Content-Encoding')=='gzip':
        import zlib; b=zlib.decompressobj(31).decompress(b)
    return r.geturl(),b.decode('utf-8','replace')
def allowed(txt,path):
    groups=[];agents=[];rules=[];last=None
    for l in txt.splitlines():
        l=l.split('#')[0].strip()
        if ':' not in l: continue
        k,v=[x.strip() for x in l.split(':',1)]; k=k.lower()
        if k=='user-agent':
            if last!='ua': agents=[];rules=[];groups.append((agents,rules))
            agents.append(v.lower()); last='ua'
        elif k in('allow','disallow'):
            if groups and v: rules.append((k,v))
            last='r'
    own=[r for a,rs in groups if TOKEN in a for r in rs] or [r for a,rs in groups if '*' in a for r in rs]
    best=(-1,True)
    for k,v in own:
        rx='.*'.join(re.escape(p) for p in v.rstrip('$').split('*'))+('$' if v.endswith('$') else '')
        if re.match(rx,path): best=max(best,(len(v),k=='allow'))
    return best[1]
def products(html):
    n=0
    for raw in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',html,re.S|re.I):
        if re.search(r'"@type"\s*:\s*\[?\s*"(Product|ProductGroup)"',raw) and re.search(r'"(price|lowPrice)"\s*:\s*"?[\d.,]*\d',raw): n+=1
    return n
def one(x):
    s=urlsplit(x['url']); path=s.path+('?'+s.query if s.query else '')
    try:
        try: _,rb=get(f'{s.scheme}://{s.netloc}/robots.txt',300000)
        except urllib.error.HTTPError as e:
            if e.code in(401,403,429) or e.code>=500: return x,'robots refused'
            rb=''
        if not allowed(rb,path): return x,'robots disallow'
        final,h=get(x['url'],4000000)
    except urllib.error.HTTPError as e: return x,'http %d'%e.code
    except Exception as e: return x,'no answer'
    if urlsplit(final).path.strip('/')=='' : return x,'redirected to front page'
    if not products(h): return x,'no price in JSON-LD'
    x['final']=final
    x['platform']='shopify' if 'cdn.shopify.com' in h else 'woocommerce' if 'woocommerce' in h else 'other'
    return x,'ok'
if __name__=='__main__':
    assert not allowed('User-agent: *\nDisallow: /p*/x','/pro/x1') and allowed('User-agent: *\nDisallow: /a\nAllow: /a/b','/a/b/c') and allowed('User-agent: z\nDisallow: /','/q') and not allowed('User-agent: z\nUser-agent: *\nDisallow: /','/q')
    L=json.load(open(sys.argv[1]))[int(sys.argv[3]):int(sys.argv[4])]; t=time.time()
    with ThreadPoolExecutor(40) as ex: res=list(ex.map(one,L))
    json.dump([dict(x,pre=w) for x,w in res],open(sys.argv[2],'w'),indent=0)
    print(len(L),collections.Counter(w for _,w in res).most_common(),collections.Counter(x['platform'] for x,w in res if w=='ok'),round(time.time()-t),'s')
