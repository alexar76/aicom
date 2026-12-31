"""Static, crawlable pages for the travel catalogue and private browser utilities."""
from html import escape as esc
import json
from pathlib import Path
from urllib.parse import urlencode
from prices import TRIPS, TUTU

BASE = 'https://modelmarket.dev/services'
HERE = Path(__file__).resolve().parent
TASKS = {
    'srt-to-text': ('audio', 'Convert SRT or VTT subtitles to text',
        'Remove cue numbers and timestamps from a subtitle file. Copy the dialogue or save a plain text transcript.',
        'Open a subtitle file',
        'Keep a copy of the timed original',
        'An interview transcript is easier to skim without a timecode every few seconds. Keep the SRT or VTT file alongside the text so you can jump back to the recording when a quote needs checking.',
        'This converter reads UTF-8 cues separated by blank lines. It keeps speaker labels and repeated lines, removes common formatting tags and skips WebVTT notes. Rolling captions may still contain repeated words.',
        'Only have audio? Estimate transcription costs'),
    'podcast-transcription-cost': ('audio', 'Podcast transcription cost calculator',
        'Estimate a whole season or a batch of interviews. Each recording rounds up separately, so a series of short clips can cost more than one long file.',
        'Enter episode lengths',
        'Budget for each file',
        'For six episodes of 31 minutes each, Speech is Cheap bills seven five-minute blocks per episode. That works out to 42 blocks, or 0.42 USDC. A single 186-minute recording would take 38 blocks.',
        'The estimate uses 0.01 USDC per started five minutes. Each file must be between six seconds and 24 hours. Check an actual quote before paying. No audio or payment is required here.',
        'Check the duration of a local file'),
    'image-to-pdf': ('documents', 'Turn a photo into a one-page PDF',
        'Fit a JPEG or PNG receipt, form or scan onto one sheet. Preview it and download a PDF without uploading the photo.',
        'Make a PDF on this device',
        'Photograph a receipt for reading',
        'Place the receipt on a dark, flat surface. Hold your phone parallel to the page and check the smallest numbers in the preview. Crop out unrelated material before choosing the file.',
        'The tool fits the whole image within a margin, places transparent pixels on white and uses JPEG compression. It creates a picture of the page. To get searchable text, use OCR on a copy you have permission to share.',
        'Try OCR with a synthetic PDF'),
    'remove-line-breaks': ('documents', 'Remove line breaks from PDF text',
        'Join lines that wrap mid-sentence after copying a PDF. Preserve paragraph breaks and review hyphenated words before copying the result.',
        'Clean up copied text',
        'Watch for columns and hyphens',
        'Copy one column at a time. Two columns pasted together may look grammatical even when a price or a date now belongs to the wrong product.',
        'A blank line starts a new paragraph. Joining hyphenated lines can repair “inter-” followed by “view”, but it can also turn “check-in” into “checkin”. Compare with the original before enabling it.',
        'Learn how to read a scanned page'),
    'clean-tracking-links': ('research', 'Remove tracking parameters from a URL',
        'Strip common campaign and click IDs from a link before citing a source. See exactly what changes without opening the site.',
        'Inspect a public link',
        'Keep the right version',
        'A URL may include a language, a product variant or a page number. Deleting the entire query string could take a reader to the wrong result. This tool keeps those fields and the fragment.',
        'Only known campaign fields are removed. A shorter link can still contain private information. Avoid signed download links and links to private accounts. Open the cleaned link yourself to check that it still shows the evidence.',
        'Create a dated source note'),
    'compare-text': ('research', 'Compare two versions of a text',
        'Paste two excerpts to see which words changed. Check a price, a time limit or a claim before updating a citation.',
        'Compare two excerpts',
        'Check what changed around a number',
        'A price can stay the same while the unit changes from per month to per week. Read the words on either side of the change, then go back to the source to check its effective date.',
        'The comparison is case-sensitive and ignores whitespace differences. It highlights literal edits, including punctuation. It cannot tell which version is correct. Limit each excerpt to 600 words.',
        'Check a claim and save the source'),
}
LABELS = {'travel':'Travel', 'audio':'Audio', 'documents':'Documents', 'research':'Research'}


def destinations():
    choices = [(name, slug, code.upper()) for slug, (code,name,*_) in TRIPS.items()] + [('Japan','japan','JP')]
    return '<div class="countries">'+''.join(
        f'<a href="/services/esim/{slug}{"?from=destinations" if slug=="japan" else ""}"><span>{cc}</span>{name}<b>→</b></a>'
        for name,slug,cc in sorted(choices))+'</div>'


def menu(group=''):
    entries = [('travel','esim',f'Compare eSIMs in {len(TRIPS)+1} countries')] + [(v[0], k, v[1]) for k,v in TASKS.items()]
    return '<section class="library"><h2>'+('More to try' if group else 'Find a tool by task')+'</h2><div>'+''.join(
        f'<a href="/services/{k if k=="esim" else g+"/"+k}"><span class="tag">{LABELS[g]}</span>{name} →</a>'
        for g,k,name in entries if not group or group==g)+'</div></section>'


def shell(group, slug, heading, title, lead, content, tag=''):
    key = slug.split('/')[-1]
    url = BASE+'/'+slug
    nav = ''.join(f'<a href="/services/{k}"'+(' aria-current="page"' if k==group else '')+'>'+v+'</a>' for k,v in LABELS.items())
    crumb = '<a href="/services">Services</a> / ' + (f'<a href="/services/esim">eSIMs</a>' if tag else f'<a href="/services/{group}">{LABELS[group]}</a>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · ModelMarket</title><link rel="canonical" href="{url}">
<meta name="description" content="{esc(lead)}"><meta name="referrer" content="no-referrer">
<meta property="og:url" content="{url}"><meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(lead)}"><meta property="og:image" content="{url}/preview.png">
<link rel="stylesheet" href="/services/guides.css"><link rel="stylesheet" href="/services/explore.css">
<script defer src="/services/explore.js"></script></head>
<body data-page="{group}" data-tool="{key}"><header><div class="wrap"><a class="brand" href="/">ModelMarket</a><nav aria-label="Services"><a href="/services">All tools</a>{nav}</nav></div></header>
<main class="wrap"><div class="hero"><div><div class="tag">{crumb}</div><h1>{esc(heading)}</h1><p>{esc(lead)}</p></div>
{tag or f'<img src="/services/art/{group}.svg" alt="" width="480" height="220">'}</div>
{content}</main><footer class="wrap"><a href="/services">All tools</a><a href="/blog/">Field notes</a><a href="/">ModelMarket ↗</a></footer></body></html>
"""


def country_page(slug, info):
    cc,name,trip,days,daily,extra,tip = TRIPS[slug]
    # The first visit can be the source link. Only hub quotes have a real mmq reference.
    tutu_country = TUTU + slug + '/?src=aimarket'
    rows = []
    for row in info['plans']:
        cells = []
        for vendor in ('tutu','atli'):
            if vendor not in row:
                cells.append('<td>—</td>')
                continue
            cents,code = row[vendor]
            if vendor == 'tutu':
                target = tutu_country + '&' + urlencode({'plan': code})
            else:
                target = f'https://app.heyatli.com/explore/{cc}/{code}?referral=MODELMARKET'
            cells.append(f'<td data-cents="{cents}"><a href="{esc(target)}" rel="sponsored" data-action="{vendor}">${cents/100:.2f} ↗</a></td>')
        rows.append(f'<tr data-gb="{row["gb"]}" data-days="{row["days"]}"><th scope="row">{row["gb"]} GB <span>{row["days"]} days</span></th>{"".join(cells)}</tr>')
    total = days*daily+extra
    networks = ', '.join(esc(n) for n in info['networks'])
    stamp = esc(info['checked'])
    flag = ''.join(chr(127397+ord(l)) for l in cc.upper())
    tag=f'<div class="stamp {cc}"><span aria-hidden="true">{flag}</span><b>{cc.upper()}</b><small>TRAVEL DATA &nbsp; / &nbsp; USD</small></div>'
    body=f"""<div class="columns"><div class="tool prices">
<h2>Compare plans</h2><p class="stamp-time">Checked <time datetime="{stamp[:10]}T{stamp[11:16]}:00Z">{stamp}</time></p>
<small>ModelMarket may earn a commission on Atli purchases. Tutu links identify ModelMarket as the source.</small>
<table><thead><tr><th>Plan</th><th>Tutu</th><th>Atli</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<small>Prices in USD for the full plan. Select a price to check the seller’s terms. A dash means we found no exact match. Quotes can change.</small>
<small>Source · <a href="{esc(tutu_country)}" rel="sponsored">Tutu’s country page</a> and <a href="https://api.heyatli.com/explore/plans">Atli’s public catalogue</a>. Only fixed allowances with matching validity are compared side by side.</small></div>
<article class="planner"><h2>Which plan fits your trip?</h2>
<p>Adjust this example for your own data usage. A plan must cover both the trip length and the total data.</p>
<div class="inputs"><label>Trip days<input id="days" type="number" min="1" max="90" value="{days}"></label>
<label>MB per day<input id="daily" type="number" min="1" max="50000" value="{daily}"></label></div>
<label>Extra MB for one-off downloads<input id="extra" type="number" min="0" max="100000" value="{extra}"></label>
<div class="result" aria-live="polite"><strong id="budget">{total:,} MB</strong><span id="pick">Example for {days} days. Allow 1,000 MB per GB.</span></div>
<p class="share"><button id="shareTrip" type="button">Share this trip plan</button> <span id="shareTripStatus" role="status"></span></p>
<h3>{esc(trip)}</h3><p>{esc(tip)}</p>
<p>For this example, {days} days × {daily} MB + {extra} MB comes to {total:,} MB. Your phone’s usage history is a better starting point than a generic estimate.</p>
<h3>Before you pay</h3><p>{'Atli lists these networks for '+name+' — '+networks+'. ' if networks else ''}Check local coverage on your route, hotspot limits and when the clock starts with your chosen provider. Network lists can change by plan.</p>
<p><a href="/services/esim/pay-with-usdt#{slug}">Pay for a {name} eSIM with USDT →</a></p>
</article></div><h2 class="more">Travelling elsewhere?</h2>{destinations()}"""
    low = min(row[v][0] for row in info['plans'][:1] for v in ('tutu','atli') if v in row)
    headline = {'thailand':'How much data for a week in Thailand?', 'turkey':'Turkey eSIMs for an Istanbul weekend'}.get(slug, name+' eSIM prices')
    return shell('travel','esim/'+slug,headline,name+' eSIM prices and data calculator | Tutu vs Atli',
                 f'{name} eSIM from ${low/100:.2f} for 1 GB over 7 days. Compare Tutu and Atli prices, then check which plan covers a trip of {days} days.',body,tag)


def directory():
    return shell('travel','esim','Where are you going?', 'Travel eSIM prices by country | Tutu vs Atli',
        'Choose a destination to compare data plans from Tutu and Atli. Check the allowance and how long it lasts before you buy.',
        destinations()+"""<p><a href="/services/esim/pay-with-usdt">Pay for an eSIM with USDT: total price with the network fee →</a></p><div class="columns"><article><h2>Seven days or thirty?</h2><p>A 1 GB plan valid for seven days runs out of time on an eight-day trip, even if you have data left. The trip calculators check both limits.</p><p><a href="/services/travel">Estimate data use from your phone’s history →</a></p></article>
<article><h2>About the prices</h2><p>Japan has a dedicated <a href="/services/esim/japan?from=destinations">1 GB comparison</a>. Other destinations use dated public prices. Across all destinations, ModelMarket may earn a commission on Atli purchases. Tutu links identify ModelMarket as the source. You pay the seller directly.</p><p>For multi-country trips, check whether you need a regional plan. These comparisons cover individual destinations.</p></article></div>
<p><a href="https://saascity.io" target="_blank" rel="noopener">
<img src="https://saascity.io/badges/featured-light.svg" alt="Featured on SaaSCity" width="150" height="54">
</a></p>""")


def textfield(key,label,value=''):
    return f'<label>{label}<textarea id="{key}" rows="5" maxlength="160000">{esc(value)}</textarea></label>'


def task_page(slug):
    group, heading, lead, tool, tip, body, limit, next_step = TASKS[slug]
    fields = {
        'srt-to-text': '<label>Subtitles (.srt, .vtt)<input id="subtitles" type="file" accept=".srt,.vtt,text/vtt"></label>'+textfield('input','Or paste captions','1\n00:00:01,000 --> 00:00:04,000\nWhere does the train stop?\n\n2\n00:00:04,500 --> 00:00:06,000\nAt the next station.'),
        'podcast-transcription-cost': textfield('input','One time per line · mm:ss or h:mm:ss','31:00\n31:00\n31:00\n31:00\n31:00\n31:00'),
        'image-to-pdf': '<label>JPEG or PNG up to 12 MB<input id="photo" type="file" accept="image/jpeg,image/png"></label><label>Paper size<select id="paper"><option>A4</option><option>US Letter</option></select></label><canvas id="sheet" hidden></canvas>',
        'remove-line-breaks': textfield('input','Text from your document','Reference number\nMM-2046\n\nPlease confirm your inter-\nview by Friday.')+'<label><input id="hyphens" type="checkbox"> Join words split at a hyphen</label>',
        'clean-tracking-links': '<label>Public web URL<input id="input" type="url" maxlength="4096" value="https://example.org/plans?country=JP&amp;utm_source=newsletter#fees"></label>',
        'compare-text': textfield('input','Earlier wording','The plan includes 1 GB for 7 days.')+textfield('second','New wording','The plan includes 3 GB for 15 days.'),
    }
    photo = slug=='image-to-pdf'
    action = ('<button class="button" id="download" disabled>Download PDF</button>' if photo else
              '<div class="result" id="output"></div><button id="copy">Copy result</button>')
    if slug=='srt-to-text':
        action+='<button id="download">Save TXT</button>'
    if slug=='podcast-transcription-cost':
        action+='<a id="episode" class="button" href="/services/transcription?from=podcast-quote">Get a Speech is Cheap quote for the first episode →</a>'
    form=f"""<div class="columns"><div class="tool"><h2>{tool}</h2>
<small>Processed in this browser. Your input stays on this device.</small>
{fields[slug]}{action}<p id="status" role="status"></p><button id="clear">Clear</button></div>
<article><h2>{tip}</h2><p>{body}</p><h3>How it works</h3><p>{limit}</p>
<p><a href="/services/{group}">{next_step} →</a></p></article></div>"""
    if slug == 'podcast-transcription-cost':
        form = form.replace("Your input stays on this device.", "Open the quote tool to pass only the first duration to it.")
    return shell(group,group+'/'+slug,heading,heading,lead,form+menu())


def build(out):
    data=json.loads((HERE/'prices-20261217.json').read_text())
    pages={'esim':directory()}
    pages.update({'esim/'+k:country_page(k,data[k]) for k in TRIPS})
    pages.update({v[0]+'/'+k:task_page(k) for k,v in TASKS.items()})
    for path,html in pages.items():
        dest=out/(path+'.html')
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(html)
    return list(pages)
