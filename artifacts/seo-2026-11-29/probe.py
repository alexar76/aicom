import urllib.request, re, json, ssl, sys, html
from concurrent.futures import ThreadPoolExecutor
UA="Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
hosts="""modelmarket.dev www.modelmarket.dev histor.modelmarket.dev warden.modelmarket.dev ecosystem.modelmarket.dev use.modelmarket.dev edu.modelmarket.dev esim.modelmarket.dev esim-shop.modelmarket.dev modeldev.modelmarket.dev logos.modelmarket.dev oracles.modelmarket.dev iot.modelmarket.dev gaia.modelmarket.dev atlas.modelmarket.dev hestia.modelmarket.dev hub.modelmarket.dev hunt.modelmarket.dev pulse.modelmarket.dev uni.modelmarket.dev themis.modelmarket.dev verify.modelmarket.dev metis.modelmarket.dev skopos.modelmarket.dev desk.modelmarket.dev registry.modelmarket.dev pantheon.modelmarket.dev momus.modelmarket.dev magic-ai-factory.com pingblip.com attestedmemory.com independentai.network alexar76.github.io""".split()
def get(url):
    try:
        r=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":UA}),timeout=20)
        return r.status, r.headers.get("content-type",""), r.read(400000).decode("utf-8","replace"), r.geturl(), r.headers.get("x-robots-tag","")
    except urllib.error.HTTPError as e: return e.code,"","","",""
    except Exception as e: return "ERR:"+type(e).__name__,"","","",""
def meta(s,name):
    m=re.search(r'<meta[^>]+(?:name|property)=["\']%s["\'][^>]*content=["\']([^"\']*)'%re.escape(name),s,re.I) or re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:name|property)=["\']%s["\']'%re.escape(name),s,re.I)
    return html.unescape(m.group(1)) if m else ""
def probe(h):
    base="https://"+h
    st,ct,s,final,xr=get(base+"/")
    t=re.search(r"<title[^>]*>(.*?)</title>",s,re.S|re.I)
    txt=re.sub(r"<script.*?</script>|<style.*?</style>","",s,flags=re.S|re.I); txt=re.sub(r"<[^>]+>"," ",txt); words=len(re.findall(r"\w{2,}",html.unescape(txt)))
    can=re.search(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)',s,re.I)
    rs,rct,rb,_,_=get(base+"/robots.txt")
    sm=[l.split(":",1)[1].strip() for l in rb.splitlines() if l.lower().startswith("sitemap:")] if "text/plain" in rct else []
    smurl=sm[0] if sm else base+"/sitemap.xml"
    ss,sct,sb,_,_=get(smurl)
    nurls=len(re.findall(r"<loc>",sb)) if ss==200 and "<" in sb[:200] and "html" not in sb[:300].lower() else 0
    return dict(host=h,status=st,final=final if final and final.rstrip("/")!=base else "",title=html.unescape(t.group(1).strip())[:70] if t else "",
      desc=len(meta(s,"description")),canonical=can.group(1) if can else "",og=bool(meta(s,"og:title")),jsonld=s.count("application/ld+json"),
      words=words,lang=(re.search(r'<html[^>]+lang=["\']([^"\']+)',s,re.I) or [None,""])[1],hreflang=s.count('hreflang='),
      noindex=("noindex" in meta(s,"robots").lower()) or ("noindex" in xr.lower()),robots=rs if "text/plain" in rct else f"{rs}/{rct[:15]}",sitemap=nurls,
      gsv=bool(meta(s,"google-site-verification")),bing=bool(meta(s,"msvalidate.01")))
with ThreadPoolExecutor(10) as ex: rows=list(ex.map(probe,hosts))
json.dump(rows,open("probe-1129.json","w"),indent=1,ensure_ascii=False)
for r in rows: print(f"{r['host'][:28]:28} {str(r['status']):4} w={r['words']:5} d={r['desc']:3} can={'Y' if r['canonical'] else '-'} og={'Y' if r['og'] else '-'} ld={r['jsonld']} hl={r['hreflang']:2} rob={str(r['robots'])[:14]:14} sm={r['sitemap']:4} ni={'Y' if r['noindex'] else '-'} | {r['title'][:50]}")
