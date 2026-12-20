"""Generate static service guides, independent of the hub and payment flows."""
import shutil
import explore
import structured
import pilots
import portal
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = 'https://modelmarket.dev/services'
SECTIONS = {
    'travel': ('Travel', 'Will 1 GB last a week in Japan?',
               'Use your phone’s data history to estimate a week abroad, then compare Japan eSIM prices.',
               'Data planner', 'Compare Japan eSIMs'),
    'audio': ('Audio', 'How much will a transcript cost?',
              'Check the length of a recording on your device and estimate the cost of transcribing it.',
              'Transcription calculator', 'Get a transcription quote'),
    'documents': ('Documents', 'What’s inside your PDF?',
                  'Check a file’s details or read the text in a scan. Try a one-page sample before sharing a document.',
                  'PDF info & OCR', 'Try the sample'),
    'research': ('Research', 'Can you trace a claim to its source?',
                 'Turn a claim into a focused search, then save the evidence you find with a dated citation.',
                 'Search & citations', 'Build a search'),
}

CONTENT = {
'travel': """
<div class="tool">
<h2>Your seven-day data budget</h2>
<p>Enter the mobile data you used over a typical period. Leave out Wi-Fi. The starting values are an example.</p>
<div class="inputs">
<label>Mobile data used (MB)<input id="used" value="840" type="number" min="0" max="1000000" step="any"></label>
<label>Days measured<input id="days" value="7" type="number" min="1" max="365"></label>
</div>
<label>Extra data for the trip (MB)<input type="number" min="0" max="1000000" step="any" id="extra" value="100"></label>
<div class="result" aria-live="polite"><strong id="total">940 MB</strong><meter id="meter" min="0" max="1000" value="940" aria-label="Estimated share of 1 GB"></meter><span id="reserve">60 MB left out of 1,000 MB.</span></div>
<a class="button" href="/services/esim/japan?from=japan-guide">Compare Japan eSIM prices for 7 days ↗</a>
<small>Both Japan plans include 1 GB for seven days. ModelMarket may earn a commission through Atli.</small>
</div>
<article>
<h2>Start with your own usage</h2>
<p>Open your phone’s mobile data settings and check the dates of the usage counter. If you used 840 MB over seven days, that’s 120 MB a day. Allow another 100 MB for an upload and you have just 60 MB to spare.</p>
<h3>What changes on a trip?</h3>
<p>Hotel Wi-Fi may cover a large download. A train ride on a hotspot could add a laptop’s traffic to your phone bill. Check your biggest apps, download maps ahead of time and pause cloud photo backups on mobile data.</p>
<h3>Before you install</h3>
<p>Check eSIM compatibility, carrier lock and whether the plan starts at installation or on the first network connection. Confirm the networks and total price with the seller.</p>
<p>The estimate treats 1 GB as 1,000 MB. It scales past usage to seven days, then adds your one-off allowance. Provider rounding and your actual usage may differ.</p>
</article>""",
'audio': """
<div class="tool">
<h2>Estimate a recording</h2>
<p>Choose an audio or video file to read its duration locally, or enter the length below. The file stays in this tab.</p>
<label class="file">Local recording<input id="file" type="file" accept="audio/*,video/*"></label>
<p id="message" role="status"></p>
<div class="inputs"><label>Minutes<input id="minutes" value="30" min="0" max="1440" type="number"></label>
<label>Seconds<input id="seconds" value="0" min="0" max="59" type="number"></label></div>
<div class="result" aria-live="polite"><strong id="total">0.06 USDC</strong><span id="duration">30 minutes, billed in five-minute blocks.</span></div>
<a id="quote" class="button" href="/services/transcription?from=audio">Get a free quote ↗</a>
<small>Only the duration carries over. Speech is Cheap needs a direct public media URL for a quote. A paid job requires a separate payment.</small>
</div>
<article>
<h2>One interview or many clips?</h2>
<p>Speech is Cheap quotes 0.01 USDC per started five minutes, with a one-cent minimum per job. A single 30-minute interview works out to 0.06 USDC. Ten separate three-minute clips add up to 0.10 USDC at the same rate.</p>
<h3>Check the source first</h3>
<p>The quote form accepts recordings from six seconds to 24 hours. Test a public sample first. A podcast episode page usually contains a player. Look for its direct media file instead.</p>
<h3>Keep private audio private</h3>
<p>Use only recordings you have permission to share. For a confidential interview, keep the recording offline and use this calculator just for planning.</p>
<p><a href="/blog/one-cent-for-eleven-seconds-of-speech-an-x402-transcription-from-402-to-transcript/">See how an 11-second test reached a transcript ↗</a></p>
</article>""",
'documents': """
<div class="tool">
<h2>Choose what you need</h2>
<div class="switch"><button id="info" aria-pressed="true">File details</button><button id="ocr" aria-pressed="false">Scan to text</button></div>
<section id="meta">
<h3>Agent402 · PDF Info</h3>
<p>Check the page count, size and encryption status. This sample uses a <a href="https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf">public W3C PDF</a>.</p>
<div class="result"><strong>1 page · 13,264 bytes</strong>Unencrypted. Recorded test on 10 Dec 2026.</div>
<label>Public PDF URL<input id="pdf" type="url" required maxlength="2000" value="https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf"></label>
<p>Last quote for the sample was 0.001 USDC on Base.</p>
<a data-event="agent402" href="https://agent402.tools/tools/pdf-info">Open Agent402 PDF Info ↗</a>
</section>
<section id="scan" hidden>
<h3>HALOWERK · One-page OCR</h3>
<p>Try our <a href="/services/sample.pdf">synthetic scan</a>. The quote button sends this sample to HALOWERK through ModelMarket. It cannot charge you.</p>
<div class="result"><strong>MM-TEST-2046</strong>Reference read from the sample on 26 Nov 2026. Recorded OCR result.</div>
<button class="button" id="ocrQuote">Check the sample price</button>
<p id="ocrStatus" role="status">Last quote was 0.006 USDC on Base.</p>
<a data-event="halowerk" href="https://doc.halowerk.com/">HALOWERK’s OCR prices and API guide ↗</a>
</section>
<details open><summary>Request the price with curl</summary>
<pre id="code"></pre><button class="copy" data-copy="code">Copy command</button>
<p class="notice" role="status"></p>
<small>Run in a POSIX shell with curl. The OCR example also uses Python 3. No payment signature is included.</small></details>
</div>
<article>
<h2>Check the file before you scan</h2>
<p>If you only need the page count for a batch, start with file details. A PDF can report one page and still contain nothing but a photograph. Try selecting a sentence in your PDF reader.</p>
<h3>When you need OCR</h3>
<p>If you cannot select text on a scan, try optical character recognition. Our sample includes a reference and the code <b>AOB7</b>. Compare the second character with the image before copying it into another system. It’s the letter O.</p>
<h3>What leaves your device?</h3>
<p>The file details command sends a URL to Agent402 only when you run it. Use a public file. Avoid private links, expiring access tokens and customer documents. The OCR example always uses our synthetic page.</p>
<p>Prices were checked on 17 Dec 2026. A response with HTTP 402 describes payment terms. Review the current amount and recipient before paying the provider with a compatible client.</p>
</article>""",
'research': """
<div class="tool">
<h2>Make a search request</h2>
<label>What do you need to verify?<textarea id="query" maxlength="400" required rows="3">Japan travel eSIM activation official support</textarea></label>
<p>Copy this command into a POSIX shell with curl to request Tavily’s price. The text stays in your browser until you run the command.</p>
<pre id="code"></pre><button class="copy" data-copy="code">Copy command</button>
<p class="notice" role="status"></p>
<a data-event="tavily" href="https://docs.tavily.com/documentation/machine-payments/x402">Open Tavily’s search guide ↗</a>
<small>On 17 Dec 2026 the example returned HTTP 402 and an offer of 0.01 USDC on Base. Results require a separate paid request. We verified the quote only.</small>
</div>
<article>
<h2>Keep the evidence with the claim</h2>
<p>For an eSIM, “valid for seven days” leaves a crucial question unanswered. Does the clock start at installation or on the first connection? Look for the provider’s activation terms for your exact plan.</p>
<p>Open the original page. Check its date and scope. If it only covers another plan, leave the question open.</p>
<h3>Save a source note</h3>
<label>Source title<input id="title" maxlength="200" placeholder="Provider activation guide"></label>
<label>Public source URL<input id="source" type="url" maxlength="2000" placeholder="https://…"></label>
<label>What did the source establish?<textarea id="finding" rows="2" maxlength="1200"></textarea></label>
<button class="copy" data-copy="citation">Copy dated note</button>
<p class="notice" role="status"></p>
<small>Notes stay in the tab until you copy them. Closing it clears your work.</small>
</article>"""
}

def page(key):
    root = not key
    url = SITE if root else SITE + '/' + key
    label, heading, desc, *_ = SECTIONS[key] if key else ('Services', 'What do you need to do?', 'Plan mobile data, estimate transcription costs, read a PDF or check a source. Start with a free tool or a worked example.')
    title = ('Practical tools for travel, audio, PDFs and research' if root else heading) + ' · ModelMarket'
    nav = ''.join(f'<a href="/services/{k}"' + (' aria-current="page"' if k == key else '') + f'>{v[0]}</a>' for k,v in SECTIONS.items())
    picture = lambda k: f'<img src="/services/art/{k}.svg" alt="" width="480" height="220">'
    cards = ''.join(f'<a class="card" href="/services/{k}">{picture(k)}<div><span class="tag">{v[0]}</span><h2>{v[1]}</h2><p>{v[2]}</p><b>{v[3]} <span>→</span></b></div></a>' for k,v in SECTIONS.items() if k != key)
    if root:
        body = f'<div class="grid">{cards}</div><div class="quick"><b>Already know what you need?</b><a href="/services/esim/japan?from=services">Japan eSIM prices ↗</a><a href="/services/transcription?from=services">Transcription quote ↗</a></div><small>ModelMarket may earn a commission on Atli eSIM purchases. Payments go directly to providers.</small>'
        body += explore.menu()
    else:
        body = f'<div class="columns">{CONTENT[key]}</div>{explore.menu(key)}<h2 class="more">More tools</h2><div class="grid related">{cards}</div>'
    if key == "travel":
        body = f'<p><a href="/services/esim">Compare eSIM plans in {len(explore.TRIPS)+1} countries →</a></p>' + body
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title><meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{url}"><meta property="og:url" content="{url}">
<meta property="og:title" content="{escape(heading)}"><meta property="og:description" content="{escape(desc)}">
<meta property="og:image" content="{url}/preview.png"><meta name="referrer" content="no-referrer">
<link rel="stylesheet" href="/services/guides.css"><link rel="stylesheet" href="/services/explore.css"><script defer src="/services/guides.js"></script>
</head><body data-page="{key or 'home'}"><header><div class="wrap"><a class="brand" href="/"><svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true"><path d="M3 23V9l7 10 6-14 6 14 7-10v14" stroke="currentColor" stroke-width="3" stroke-linejoin="round" fill="none"/></svg>ModelMarket</a><nav aria-label="Services"><a href="/services"{' aria-current="page"' if root else ''}>All tools</a>{nav}</nav></div></header>
<main class="wrap"><div class="hero"><div><div class="tag">{'ModelMarket / Services' if root else 'Services / ' + label}</div><h1>{heading}</h1><p>{desc}</p></div>{'' if root else picture(key)}</div>{body}</main>
<footer class="wrap"><a href="/services">All tools</a><a href="/blog/">Field notes</a><a href="/">ModelMarket ↗</a></footer>
</body></html>
"""

def build(out):
    out.mkdir(exist_ok=True,parents=True)
    for k in ['', *SECTIONS]:
        (out/((k or 'index')+'.html')).write_text(page(k))
    for f in ['guides.js','guides.css','explore.js','explore.css']:
        shutil.copyfile(HERE/f,out/f)
    shutil.copytree(HERE/'art',out/'art',dirs_exist_ok=True)
    shutil.copyfile(HERE.parents[1]/'artifacts/halowerk-ocr-pilot-2026-11-26/sample.pdf',out/'sample.pdf')
    extra = explore.build(out)
    urls = portal.build(out, [*SECTIONS, 'esim/japan','transcription', *extra, *pilots.build(out,CONTENT)])
    # The podcast catalogue page (services/podcast-catalogue, its own files and feed service), English only so far.
    urls.append('https://modelmarket.dev/services/podcast-catalogue')
    structured.add(out)
    (out/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'<url><loc>{u}</loc></url>\n' for u in urls)+'</urlset>\n')

if __name__ == '__main__':
    build(Path(sys.argv[1]))
