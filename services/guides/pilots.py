"""Public task pages. The local tools never send a selected document to a provider."""
from html import escape
import explore

OFFERS = {
    'scan-to-text': ('documents', 'Scan to text · free OCR for a photo or PDF',
        'Read an English receipt, invoice or printed page on this device. Copy the text and check numbers against the original.'),
    'pdf-info': ('documents','Check PDF page count, size and metadata',
        'Inspect a PDF before submitting an application or sending an attachment. Check its page limit and size without uploading it.'),
    'web-search': ('research','Find primary sources for a claim',
        'Build a focused search, check the publication date and keep a citation. Try a public search or prepare the same question for Tavily.'),
    'prepaid-budget': ('travel','Will a prepaid balance cover this fare?',
        'Replay a bus ticket purchase and check what would remain after a second fare. Change the figures to try your own example.'),
    'interview-transcription': ('audio','How much does a 60-minute interview cost to transcribe?',
        'Compare a full interview with shorter clips. Check the duration privately and request a price from Speech is Cheap when you are ready.'),
}

def document_tool(key, content):
    scan = key == 'scan-to-text'
    form = """<div class="tool"><h2>Read a scanned page</h2>
<p>Choose one English page. The first run downloads the reading engine and language data. Your document stays in your browser.</p>
<label>PNG, JPEG or PDF · up to 12 MB<input id="localFile" type="file" accept="image/png,image/jpeg,application/pdf"></label>
<button id="tryLocal">Try a sample receipt</button>
<canvas hidden id="preview"></canvas>
<label>Recognised text<textarea readonly rows="7" id="recognised"></textarea></label>
<button id="copyText" disabled>Copy text</button>""" if scan else """<div class="tool"><h2>Check a local PDF</h2>
<p>Your file stays in this browser. You can compare it against your own submission limits.</p>
<label>PDF · up to 25 MB<input id="localFile" type="file" accept="application/pdf"></label>
<div class="inputs"><label>Page limit<input id="maxPages" min="1" type="number" value="10"></label><label>Size limit (MB)<input id="maxMB" type="number" min="0.01" step="0.01" value="5"></label></div>
<button id="tryLocal">Try a sample PDF</button>
<div class="result" id="facts" hidden></div>"""
    form += """<button id="resetFile">Clear</button><p id="fileStatus" role="status"></p></div>"""
    # Reuse the audited sample quote path and the public URL command builder.
    provider = content['documents'].split('<section id="meta">',1)[1].split('</div>\n<article>',1)[0]
    meta,ocr=provider.split('</section>\n<section id="scan" hidden>')
    ocr,command=ocr.split('</section>')
    command=command.replace('<details open>','<details>')
    if scan:
        provider = '<section id="scan">'+ocr+'</section>'+command
        # The heading of this column is the advice that follows it; the API part has its own heading below (2026-12-19:
        # "Need OCR through an API?" stood over "Check the result", which is about the local reader).
        advice = """<p>Zoom in on dates, decimal points and letters that resemble numbers. Handwriting, small type and tilted photos can give poor results. Split a multi-page PDF first.</p>
<p>The local reader uses Tesseract.js and is free. It is the way to read your own document here.</p>
<h3>For agents: OCR through an API</h3><p>HALOWERK reads documents for AI agents and is paid per page in USDC over x402, with no account and no card payment. The price check below sends only the bundled example to HALOWERK. A quote does not buy OCR.</p>"""
        title='Check the result'
    else:
        provider = '<section id="meta">'+meta+'</section>'+command
        advice = """<h3>What the check tells you</h3><p>Size is shown in decimal MB. Password protection can prevent a page count. A missing author field does not prove that the file is anonymous. A local check cannot determine whether a recipient will accept the file.</p>
<p>Agent402 accepts a public URL for automated checks. The command below uses the URL you enter, never the file selected here. Only run it with a document you can share publicly.</p>"""
        title='Check a public link with an API'
    return f'<div class="columns">{form}<article><h2>{title}</h2>{advice}{provider}</article></div>'

def offer_page(key, content):
    group, heading, lead = OFFERS[key]
    if group=='documents':
        body=document_tool(key,content)
    elif key=='prepaid-budget':
        body="""<div class="columns"><div class="tool"><h2>Plan a purchase</h2>
<div class="inputs"><label>Balance in USD<input id="balance" type="number" min="0" max="100000" step=".01" value="5"></label><label>Fare in USD<input id="fare" type="number" min=".01" max="100000" step=".01" value="2.75"></label></div>
<label>Number of tickets<input id="tickets" type="number" min="1" max="1000" value="1"></label>
<label>Other charges in USD<input id="fees" type="number" min="0" max="100000" step=".01" value="0"></label>
<div id="fareResult" class="result" aria-live="polite"></div><button id="two">Try a return trip</button></div>
<article><h2>One charge, one receipt</h2><p>In our November test ARGUS paid $2.75 for a Hudson Link ticket with a $5 Laso prepaid card. That left $2.25. Another identical ticket would have exceeded the balance by $0.50.</p>
<p><a href="/blog/my-ai-agent-bought-a-275-bus-ticket/">Read the original transaction timeline →</a></p>
<h3>Before using a card</h3><p>This is an arithmetic example. No card is issued here. Check current availability, limits, fees and merchant acceptance with the provider. Never enter card numbers or credentials.</p>
<p><a data-event="laso" href="https://docs.laso.finance/guides/usa-prepaid-card">Read Laso’s card guide ↗</a></p>
<p><a href="/services/esim/usa?from=prepaid">Compare data plans for the United States →</a></p></article></div>"""
    elif group=='research':
        body=content['research'].replace('Make a search request','Search public sources').replace('<p>Copy this command', '''<label>Limit to an official domain (optional)<input id="site" placeholder="example.org" maxlength="160" spellcheck="false"></label>
<p><a class="button" rel="noreferrer" target="_blank" id="searchWeb" data-event="external-search">Open search in DuckDuckGo ↗</a></p>
<small>Only open a public search for information you can share. This sends your query to DuckDuckGo. Check the original source before citing it.</small>
<h3>Search from your application with Tavily</h3><p>Copy this command''').replace('The text stays in your browser until you run the command.','Tavily receives the query only when you run the command. A paid search requires a separate authorisation.')
    else:
        body=content['audio'].replace('value="30"','value="60"').replace('0.06 USDC</strong>','0.12 USDC</strong>').replace('>30 minutes,','>60 minutes,').replace('?from=audio','?from=interview').replace('<h2>One interview or many clips?</h2>', '''<h2>One interview or many clips?</h2><p>For one hour of audio, twelve five-minute blocks cost 0.12 USDC. If you send twenty separate three-minute clips, the minimum applies twenty times and the total becomes 0.20 USDC.</p><p><a href="/services/audio/podcast-transcription-cost?from=interview">Compare your own clip lengths →</a></p>''')
    page=explore.shell(group,group+'/'+key,heading,heading,lead,body+explore.menu(group))
    page=page.replace('/'+key+'/preview.png','/preview.png')
    return page.replace('src="/services/explore.js"></script>', 'src="/services/guides.js"></script><script defer src="/services/pilots.js"></script>')

def build(out,content):
    paths=[]
    for key,(group,*_) in OFFERS.items():
        slug=group+'/'+key
        paths.append(slug)
        dest=out/(slug+'.html')
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(offer_page(key,content))
    return paths
