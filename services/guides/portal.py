"""Generate matching language editions for every public consumer route."""
from pathlib import Path
from html import escape as esc
import json
import shutil
import re
import explore
import pilots
import carrier
import usdt
from catalogue import LANG, LANG_NAMES, text
from prices import TRIPS

ROOT = 'https://modelmarket.dev'
HERE = Path(__file__).resolve().parent
GROUPS = ('travel','audio','documents','research')
TOOLS = {'esim':'travel','transcription':'audio',**{k:v[0] for k,v in {**pilots.OFFERS,**explore.TASKS}.items()},carrier.KEY:'research',usdt.KEY:'travel'}
COUNTRIES = dict(sorted({**{k:v[0] for k,v in TRIPS.items()},'japan':'jp'}.items()))
PATHS = {k:k if k in ('esim','transcription') else group+'/'+k for k,group in TOOLS.items()}
PATHS[carrier.KEY] = carrier.ROUTE
PATHS[usdt.KEY] = usdt.ROUTE


def url(lang, route=''):
    return '/services'+('' if lang=='en' else '/'+lang)+('/'+route if route else '')


def languages(route,lang):
    return '<nav class="langs">'+''.join(
        f'<a lang="{l}" hreflang="{l}" href="{url(l,route)}"'+(' aria-current="page"' if l==lang else '')+'>'+n+'</a>'
        for l,n in zip(LANG,LANG_NAMES))+'</nav>'


def alternates(route):
    return ''.join(f'<link rel="alternate" hreflang="{l}" href="{ROOT}{url(l if l in LANG else "en",route)}">' for l in (*LANG,'x-default'))


def enhance(html,route):
    head=alternates(route)+'<link rel="stylesheet" href="/services/portal.css"><script defer src="/services/portal.js"></script>'
    html=html.replace('</head>',head+'</head>').replace('</header>','</header><div class="wrap">'+languages(route,'en')+'</div>')
    if route in GROUPS:
        html=html.replace('<div class="columns">',links('en',route)+'<div class="columns">',1)
    return html


def links(lang, section='', skip=''):
    t=lambda key:text(lang,key)
    def item(key,group):
        badge='quote' if key in ('transcription','esim',carrier.KEY,usdt.KEY) else 'guide' if key=='web-search' else 'local'
        return f'<a class="item" href="{url(lang,PATHS[key])}"><small>{t(badge)}</small>{t(key)} <span>↗</span></a>'
    return '<div class="options">'+''.join(item(k,g) for k,g in TOOLS.items() if (not section or g==section) and k!=skip)+'</div>'


def destinations(lang):
    return '<div class="countries">'+''.join(
        f'<a href="{url(lang,"esim/"+k)}{"?from=destinations" if k=="japan" else ""}"><span>{cc.upper()}</span>{text(lang,k)}<b>→</b></a>'
        for k,cc in COUNTRIES.items())+'</div>'


def shell(lang,route,group,title,lead,body,scripts=(),embed=False,hero_side=None):
    t=lambda k:text(lang,k)
    loc=ROOT+url(lang,route)
    key=route.split('/')[-1] or 'home'
    nav=''.join(f'<a href="{url(lang,g)}">{t(g)}</a>' for g in GROUPS)
    if lang!='en':
        scripts=[lang+'-'+s.split('/')[0] for s in scripts]
    src=''.join(f'<script defer src="/services/{s}.js"></script>' for s in ('portal',*scripts))
    header=f'<header><div class="wrap"><a class="brand" href="{url(lang)}">ModelMarket</a><nav>{nav}</nav></div></header><div class="wrap">{languages(route,lang)}</div>'
    footer=f'<footer class="wrap"><a href="{url(lang)}">{t("home")}</a><a href="{url(lang,"widgets")}">{t("widgets")}</a><a href="/">ModelMarket ↗</a></footer>'
    side=hero_side if hero_side is not None else f'<img src="/services/art/{group}.svg" alt="" width="480" height="220">'
    hero=f'<div class="hero"><div><div class="tag"><a href="{url(lang)}">{t("home")}</a> / {t(group)}</div><h1>{esc(title)}</h1><p>{esc(lead)}</p></div>{side}</div>' if route else ''
    extra='<meta name="robots" content="noindex">' if embed else alternates(route)
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · ModelMarket</title><link rel="canonical" href="{loc}">{extra}
<meta name="description" content="{esc(lead)}"><meta name="referrer" content="no-referrer">
<meta property="og:url" content="{loc}"><meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(lead)}"><meta property="og:image" content="{ROOT}/services/{group+"/" if route else ""}preview.png">
<link rel="stylesheet" href="/services/guides.css"><link rel="stylesheet" href="/services/explore.css"><link rel="stylesheet" href="/services/portal.css">{src}
</head><body data-page="{group if route else 'home'}" data-tool="{key}">{'' if embed else header}
<main class="wrap">{'' if embed else hero}{body}</main>{'' if embed else footer}</body></html>"""


def home(lang):
    t=lambda k:text(lang,k)
    panels=''.join(f'<section class="panel {g}"><a href="{url(lang,g)}"><img src="/services/art/{g}.svg" alt="" width="480" height="220"><h2>{t(g)} <span>→</span></h2></a>{links(lang,g)}</section>' for g in GROUPS)
    body=f"""<div class="hero start"><div><div class="tag">ModelMarket / {t('title')}</div><h1>{t('headline')}</h1><p>{t('lead')}</p>
<label class="finder"><span>{t('find')}</span><input type="search" autocomplete="off" id="find" placeholder="{t('hint')}"></label></div>
<img src="/services/atlas.svg" width="510" height="370" alt=""></div>
<div class="panels">{panels}</div><section id="places"><h2>{t('choose')}</h2>{destinations(lang)}<p>{t('ad')}</p></section>
<p id="none" role="status" hidden>{t('none')}</p><p class="fine">{t('privacy')}</p>"""
    return shell(lang,'','travel',t('title')+' · eSIM, PDF, OCR, '+t('audio'),t('lead'),body)


def country_versions(slug, info, english):
    route='esim/'+slug
    pages={slug+'.html':enhance(english,route)}
    _,_,_,days,daily,extra,_=TRIPS[slug]
    for lang in LANG[1:]:
        t=lambda k:text(lang,k)
        table=re.search('<table>.*?</table>',english,re.S)[0].replace('>Plan<','>'+t('allowance')+'<').replace(' GB ', ' '+t('gb')+' ').replace(' days<',' '+t('days')+'<')
        stamp=re.search('<time .*?</time>',english)[0]
        network=t('network')+' · '+esc(', '.join(info['networks'])) if info['networks'] else ''
        body=f"""<div class="columns"><div class="tool prices"><h2>{t('compare')}</h2><p>{t('checked')} {stamp}</p>
<small>{t('ad')}</small>{table}<small>{network}</small></div>
<article class="planner"><h2>{t('planner')}</h2><p>{t(slug+'-trip')}</p><p>{t('method')}</p>
<div class="inputs">{num('days',t('duration'),days,1,90)}{num('daily',t('daily'),daily,1,50000)}</div>
{num('extra',t('extra'),extra,0,100000)}
<div class="result" aria-live="polite"><strong id="budget"></strong><span id="pick"></span></div>
<p class="share"><button id="shareTrip" type="button">{t('shareTrip')}</button> <span id="shareTripStatus" role="status"></span></p>
<p><a href="{url(lang,usdt.ROUTE)}#{slug}">{t(usdt.KEY)} →</a></p></article></div>
<h2 class="more">{t('choose')}</h2>{destinations(lang)}"""
        # The title and the first line name the country and the lowest 1 GB price: that is what a person searches for.
        low=min(row[v][0] for row in info['plans'][:1] for v in ('tutu','atli') if v in row)
        pages[lang+'-'+slug+'.html']=shell(lang,route,'travel',t('country-title').format(country=t(slug)),
                                           t('country-lead').format(country=t(slug),price=f'{low/100:.2f}'.replace('.',',' if lang=='fr' else '.')),body,('explore',))
    return pages


def num(id,label,value,lo,hi,step=1):
    return f'<label>{label}<input type="number" id="{id}" min="{lo}" max="{hi}" value="{value}" step="{step}"></label>'


def japan(lang):
    t=lambda k:text(lang,k)
    cards=''.join(f"""<div class="tool" id="{seller.lower()}"><h2>{seller}</h2><small class="badge" hidden>{t('lower')}</small>
<div class="result rate"><strong>—</strong><span></span></div><p class="checked"></p>
<a class="button cta" aria-disabled="true" rel="sponsored">{t('open')} {seller} ↗</a></div>""" for seller in ('Tutu','Atli'))
    # Plans from 1 to 20 GB and the cheapest that fits the trip, filled by esim/japan/app.js from plans.json (2026-12-19).
    plans=f"""<section id="plans" class="tool prices" hidden><h2>{t('compare')}</h2><p class="checked">{t('checked')} <time id="plans-checked"></time></p>
<table><thead><tr><th>{t('allowance')}</th><th>Tutu</th><th>Atli</th></tr></thead><tbody></tbody></table><small>{t('ad')}</small>
<h3>{t('planner')}</h3><div class="inputs">{num('days',t('duration'),7,1,90)}{num('daily',t('daily'),150,1,50000)}</div>{num('extra',t('extra'),250,0,100000)}
<div class="result" aria-live="polite"><strong id="budget"></strong><span id="pick"></span></div>
<p class="share"><button id="shareTrip" type="button">{t('shareTrip')}</button> <span id="shareTripStatus" role="status"></span></p></section>"""
    body=f'<p><a id="trip-planner" href="{url(lang,"travel")}">{t("trip-data-link")}</a></p><p>{t("ad")}</p><h2 id="summary" aria-live="polite"></h2><button id="refresh">{t("refresh")}</button><div class="columns">{cards}</div>'+plans+destinations(lang)
    return shell(lang,'esim/japan','travel',t('japan')+' · eSIM · 1 '+t('gb')+' / 7 '+t('days'),t('jpNote'),body,('esim/japan/app',))


def text_tool(lang,key):
    t=lambda k:text(lang,k)
    if key=='image-to-pdf':
        form=f'<label>JPEG / PNG<input type="file" id="photo" accept="image/png,image/jpeg"></label><label>{t("paper")}<select id="paper"><option>A4</option><option>Letter</option></select></label><canvas id="sheet" hidden></canvas><button id="download" disabled>{t("save")} PDF</button>'
    else:
        form='<label>SRT / VTT<input id="subtitles" type="file" accept=".vtt,.srt"></label>' if key=='srt-to-text' else ''
        batch=key=='podcast-transcription-cost'
        label='mm:ss / h:mm:ss' if batch else 'URL' if key=='clean-tracking-links' else t('before' if key=='compare-text' else 'paste')
        value='31:00\n31:00\n31:00' if batch else ''
        form+=f'<label>{label}<textarea id="input" rows="5">{value}</textarea></label>'
        if key=='compare-text':
            form+=f'<label>{t("after")}<textarea id="second" rows="5"></textarea></label>'
        if key=='remove-line-breaks':
            form+=f'<label class="check"><input type="checkbox" id="hyphens">{t("hyphens")}</label>'
        form+=f'<div id="output" class="result" aria-live="polite"></div><button id="copy">{t("copy")}</button>'
        if key=='srt-to-text':
            form+=f'<button id="download">{t("save")} TXT</button>'
        if batch:
            form+=f'<p><a id="episode" href="{url(lang,"transcription")}?from=podcast-quote">{t("first")} · Speech is Cheap →</a></p>'
    return f'<div class="columns"><div class="tool">{form}<button id="clear">{t("clear")}</button><p id="status" role="status"></p></div><article><h2>{t("local")}</h2><p>{t("privacy")}</p>{links(lang,TOOLS[key],key)}</article></div>'


def speech(lang):
    t=lambda k:text(lang,k)
    sample=(HERE.parents[1]/'transcription-landing/index.html').read_text()
    block=re.search('<blockquote>.*?</blockquote>',sample,re.S)[0]
    audio=re.search('<audio .*?</audio>',sample)[0]
    return f"""<p><a id="podcast-calculator" href="{url(lang,PATHS['podcast-transcription-cost'])}">{t('podcast-transcription-cost')}</a></p>
<p class="share"><button id="share" type="button">{t('share')}</button> <span id="shareStatus" role="status"></span></p>
<div class="columns"><div class="tool"><h2>{t('human')}</h2><p><a class="button" data-out="free" rel="noopener" href="https://speechischeap.com/free-transcription/">{t('humanFree')} ↗</a></p><p>{t('humanFreeNote')}</p>
<p><a data-out="pricing" rel="noopener" href="https://speechischeap.com/pricing/">{t('humanPaid')} ↗</a> {t('humanPaidNote')}</p><hr><form id="quote"><fieldset id="fields">
<label>{t('public')}<input id="url" type="url" required></label>{num('seconds',t('seconds'),3600,6,86400)}
<button type="button" id="sample">{t('demo')}</button><div class="result" id="cost"></div>
<p>{t('consent')}</p><button id="submit">{t('quote')} →</button></fieldset></form>
<p id="error" role="status"></p><section hidden id="offer"><h3 id="confirmed"></h3><div id="validity"></div>
<pre id="payload"></pre><button data-copy="payload">{t('copy')}</button></section>
</div>
<article><h2>{t('paid')}</h2>{audio}<svg viewBox="0 0 480 64" aria-hidden="true"><defs><linearGradient id="tint"><stop stop-color="#543ea8"/></linearGradient></defs><g id="wave"></g></svg>
<button id="play" aria-label="{t('play')}"><svg width="20" height="20" viewBox="0 0 24 24"><path id="icon" fill="currentColor" d="M6 3L21 12L6 21Z"/></svg> <span id="clock">0:11</span></button><p id="audioError"></p>{block}
<button data-mode="mcp" aria-pressed="true">MCP</button><button data-mode="curl">curl</button><button data-mode="python">Python</button>
<pre id="example"></pre><button data-copy="example">{t('copy')}</button></article></div>"""


def controls(lang,key):
    t=lambda k:text(lang,k)
    if key=='travel':
        return f"""<h2>{t('week')}</h2>{num('used',t('used')+' ('+t('mb')+')',840,0,1000000)}{num('days',t('days'),7,1,365)}{num('extra',t('extra'),100,0,1000000)}
<div class="result"><strong id="total"></strong><meter id="meter" min="0" max="1000"></meter><span id="reserve"></span></div><p>{t('ad')}</p><a href="{url(lang,'esim/japan')}?from=japan-guide">{t('japan')} · Tutu / Atli →</a>"""
    if key in ('audio','interview-transcription'):
        return f"""<label>{t('files')}<input type="file" id="file" accept="audio/*,video/*"></label><p id="message" role="status"></p>
<div class="inputs">{num('minutes',t('minutes'),60 if key!='audio' else 30,0,1440)}{num('seconds',t('seconds'),0,0,59)}</div>
<div class="result"><strong id="total"></strong><span id="duration"></span></div>
<a id="quote" class="button" href="{url(lang,'transcription')}?from={'audio' if key=='audio' else 'interview'}">{t('transcription')} →</a><p>{t('interview')}</p>"""
    if key=='prepaid-budget':
        return ''.join(num(k,t(k)+(' · USD' if k!='tickets' else ''),v,lo,hi,step) for k,v,lo,hi,step in [('balance',5,0,100000,.01),('fare',2.75,.01,100000,.01),('tickets',1,1,1000,1),('fees',0,0,100000,.01)])+f"""<div class="result" id="fareResult"></div><button id="two">{t('return')}</button>
<p><a data-event="laso" href="https://docs.laso.finance/guides/usa-prepaid-card">Laso · {t('guide')} ↗</a></p><a href="/blog/my-ai-agent-bought-a-275-bus-ticket/">ARGUS · $2.75 (EN) ↗</a>"""
    command=f'<p>{t("api")}</p><pre id="code"></pre><button data-copy="code">{t("copy")}</button><p role="status"></p>'
    if key in ('research','web-search'):
        return f"""<label>{t('search')}<textarea id="query" rows="2" maxlength="400">eSIM {t('japan')}</textarea></label>
<label>{t('domain')}<input id="site" placeholder="example.org" maxlength="160"></label>
<a id="searchWeb" data-event="external-search" rel="noreferrer" target="_blank">DuckDuckGo ↗</a>
<h3>{t('source')}</h3><label>{t('source')}<input id="title" required></label><label>HTTPS<input id="source" type="url" required></label>
<label>{t('finding')}<textarea id="finding" required></textarea></label><button data-copy="citation">{t('copy')}</button><p role="status"></p>
<a data-event="tavily" href="https://docs.tavily.com/documentation/machine-payments/x402">Tavily · {t('guide')} ↗</a>{command}"""
    meta=f'<section id="meta"><h3>Agent402</h3><label>PDF · HTTPS<input id="pdf" type="url" maxlength="2000" value="https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf"></label><a data-event="agent402" href="https://agent402.tools/tools/pdf-info">Agent402 ↗</a></section>'
    scan=f'<section id="scan"><h3>HALOWERK</h3><p>{t("ocr")}</p><a href="/services/sample.pdf">{t("demo")} PDF</a> <button id="ocrQuote">{t("quote")}</button><p id="ocrStatus" role="status"></p><a data-event="halowerk" href="https://doc.halowerk.com/">HALOWERK API ↗</a></section>'
    if key=='documents':
        return f'<div class="switch"><button id="info" aria-pressed="true">{t("pdf-info")}</button><button id="ocr" aria-pressed="false">{t("scan-to-text")}</button></div>'+meta+scan.replace('id="scan"','id="scan" hidden')+command
    if key=='pdf-info':
        form=f'<label>PDF<input id="localFile" type="file" accept="application/pdf"></label>{num("maxPages",t("pages"),10,1,100000)}{num("maxMB",t("size")+" ("+t("mb")+")",5,.01,100000,.01)}<div class="result" id="facts" hidden></div>'
    else:
        form=f'<label>PNG / JPEG / PDF<input id="localFile" type="file" accept="image/png,image/jpeg,application/pdf"></label><canvas hidden id="preview"></canvas><label>OCR<textarea readonly rows="6" id="recognised"></textarea></label><button id="copyText" disabled>{t("copy")}</button>'
    return form+f'<button id="tryLocal">{t("demo")}</button><button id="resetFile">{t("clear")}</button><p id="fileStatus" role="status"></p>'+(meta if key=='pdf-info' else scan)+command


def localized(lang,key):
    t=lambda k:text(lang,k)
    route=PATHS.get(key,key)
    group=TOOLS.get(key,key)
    if key=='esim':
        return shell(lang,route,group,t(key),t('intro'),f'<p>{t("ad")}</p>'+destinations(lang)+f'<p>{t("method")}</p>')
    if key=='transcription':
        return shell(lang,route,group,t(key),t('podcast-transcription-cost-tip'),speech(lang),('transcription/app',))
    if key in explore.TASKS:
        return shell(lang,route,group,t(key),t(key+'-tip'),text_tool(lang,key),('explore',))
    tip={'travel':'method','documents':'privacy','research':'web-search-tip','audio':'podcast-transcription-cost-tip','interview-transcription':'podcast-transcription-cost-tip'}.get(key,key+'-tip')
    body=f'<div class="columns"><div class="tool">{controls(lang,key)}</div><article><h2>{t("more")}</h2>{links(lang,group,key)}<p>{t("privacy")}</p></article></div>'
    return shell(lang,route,group,t(key),t(tip),body,('guides','pilots'))


def widgets(out,lang):
    t=lambda k:text(lang,k)
    body=''
    for key in ('esim','transcription'):
        route='embed/'+key
        if key=='esim':
            # One fixed link per country; the script only shows the chosen one. No URL is built
            # from the select's value (CodeQL js/xss-through-dom, aicom #517).
            form=(f'<label>{t("choose")}<select id="widget-country">'+''.join(f'<option value="{i}" data-country="{k}">{t(k)}</option>' for i,k in enumerate(COUNTRIES))+'</select></label>'
                  +''.join(f'<a class="widget-go" data-i="{i}" target="_blank" rel="noopener" href="{url(lang,"esim/"+k)}?from=widget"{"" if i==0 else " hidden"}>{t("open")} ↗</a>' for i,k in enumerate(COUNTRIES)))
            go=''
        else:
            form=num('widget-minutes',t('minutes'),60,1,1440)+'<strong id="widget-price"></strong>'
            go=f'<a id="widget-go" target="_blank" rel="noopener" href="{url(lang,key)}?from=widget">{t("open")} ↗</a>'
        title=t(key)
        inner=f'<div class="widget"><b>ModelMarket</b><h2>{title}</h2>{form}{go}</div>'
        write(out,lang,route,shell(lang,route,TOOLS[key],title,title,inner,embed=True))
        code=f'<iframe title="{title}" src="{ROOT}{url(lang,route)}" width="100%" height="340" loading="lazy" referrerpolicy="no-referrer"></iframe>'
        body+=f'<article><h2>{title}</h2><label>HTML<textarea readonly rows="5">{esc(code)}</textarea></label>{code}</article>'
    return shell(lang,'widgets','travel',t('widgets'),t('embed'),'<div class="columns">'+body+'</div>')


def write(out,lang,route,body):
    p=out/((url(lang,route).removeprefix('/services').strip('/') or 'index')+'.html')
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(body)


def build(out,routes):
    from messages import translate
    for lang in LANG[1:]:
        for name,path in [('esim',HERE.parent/'japan-esim/app.js'),('transcription',HERE.parents[1]/'transcription-landing/app.js'),*((f,HERE/(f+'.js')) for f in ('explore','guides','pilots'))]:
            (out/(lang+'-'+name+'.js')).write_text(translate(path.read_text(),lang))
    engine=out/'engine'
    engine.mkdir(exist_ok=True)
    for path in ('pdfjs-dist/build/pdf.min.mjs','pdfjs-dist/build/pdf.worker.min.mjs',
                 'tesseract.js/dist/tesseract.min.js','tesseract.js/dist/worker.min.js',
                 'tesseract.js-core/tesseract-core-lstm.wasm.js','@tesseract.js-data/eng/4.0.0_best_int/eng.traineddata.gz'):
        shutil.copy(HERE/'node_modules'/path,engine)
    for pkg in ('pdfjs-dist','tesseract.js','tesseract.js-core'):
        shutil.copy(HERE/'node_modules'/pkg/('LICENSE.md' if pkg=='tesseract.js' else 'LICENSE'),engine/(pkg+'-LICENSE.txt'))
    for f in ('atlas.svg','portal.css','portal.js','pilots.js','carrier.css','carrier.js','carrier-status.json','usdt.css','usdt.js','usdt-preview.png'):
        shutil.copy(HERE/f,out)
    for route in routes:
        if route.startswith('esim/') or route=='transcription':
            continue
        p=out/(route+'.html')
        p.write_text(enhance(p.read_text(),route))
    data=json.loads((HERE/'prices-20261217.json').read_text())
    for slug,info in data.items():
        html=(out/'esim'/(slug+'.html')).read_text()
        editions=country_versions(slug,info,html)
        for lang in LANG:
            write(out,lang,'esim/'+slug,editions[('' if lang=='en' else lang+'-')+slug+'.html'])
    from prices import country_plans
    snapshot=json.loads(usdt.SNAPSHOT.read_text())
    cards={slug:usdt.cards(country_plans(slug,info)) for slug,info in data.items()}
    for lang in LANG:
        write(out,lang,'',home(lang))
        write(out,lang,'widgets',widgets(out,lang))
        write(out,lang,carrier.ROUTE,carrier.page(lang,shell))
        write(out,lang,usdt.ROUTE,usdt.page(lang,shell,snapshot,cards))
        if lang!='en':
            write(out,lang,'esim/japan',japan(lang))
            for key in (*GROUPS,*TOOLS):
                if key in (carrier.KEY,usdt.KEY):
                    continue
                write(out,lang,PATHS.get(key,key),localized(lang,key))
    return [ROOT+url(l,r) for l in LANG for r in ('',*routes,'widgets',carrier.ROUTE,usdt.ROUTE)]
