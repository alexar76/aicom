"""Generate the comparison table and figures from the two recorded runs."""
import csv
import json
from pathlib import Path
from figures import svg, text, VIOLET, GRAY, INK, MUTED

HERE = Path(__file__).resolve().parent
POST = HERE.parents[1] / "modelmarket-blog/posts/what-would-it-cost-to-transcribe-the-top-100-podcasts"
OLD = json.loads((POST/"data.json").read_text())
NEW = json.loads((POST/"rerun-2026-12-21.json").read_text())
PAIRED = json.loads((POST/"paired-2026-12-21.json").read_text())
FIELDS = ("episodes", "with_length", "missing", "seconds", "card_usd", "x402_usd")

def summary(doc):
    read = [r["feed"] for r in doc["rows"] if "feed" in r]
    totals = {k:sum(f[k] for f in read) for k in FIELDS[:4]}
    totals.update({k:sum(round(f[k]*100) for f in read)/100 for k in FIELDS[4:]})
    return dict(read=len(read), **totals)

before, after = summary(OLD), summary(NEW)
assert len(OLD["rows"]) == len(NEW["rows"]) == 100
assert before["read"] == after["read"] == 95
assert all(a["id"] == b["id"] and a["rank"] == b["rank"] and ("feed" in a)==("feed" in b)
           for a,b in zip(OLD["rows"],NEW["rows"]))
affected = [r for r in NEW["rows"] if r.get("feed",{}).get("pages",0)>1 or r.get("feed",{}).get("duplicates",0)]
assert {r["id"] for r in affected} == {p["apple_id"] for p in PAIRED}
assert all(p["matches_run"] and all(next(r["feed"] for r in affected if r["id"]==p["apple_id"])[k]==v
                                   for k,v in p["linked_pages"].items()) for p in PAIRED)
assert sum(r["feed"]["duplicates"] for r in affected) == 86

def compare_csv():
    cols = ["rank","apple_id","show","old_apple_count","old_error","new_error","pages","duplicates","new_first","new_last","started_at","finished_at"]
    cols += [f"{prefix}_{k}" for prefix in ("old","new","delta") for k in FIELDS]
    with (POST/"comparison-2026-12-21.csv").open("w",encoding="utf-8",newline="") as out:
        w=csv.DictWriter(out,cols,lineterminator="\n")
        w.writeheader()
        for a,b in zip(OLD["rows"],NEW["rows"]):
            o,n=a.get("feed",{}), b.get("feed",{})
            row=dict(rank=a["rank"],apple_id=a["id"],show=a["chart_name"],old_apple_count=a["apple_episodes"],
                     old_error=a.get("error",""),new_error=b.get("error",""),pages=n.get("pages",""),duplicates=n.get("duplicates",""),
                     new_first=n.get("first",""),new_last=n.get("last",""),started_at=b["started_at"],finished_at=b["finished_at"])
            for k in FIELDS:
                row[f"old_{k}"]=o.get(k,"")
                row[f"new_{k}"]=n.get(k,"")
                row[f"delta_{k}"]=round(n[k]-o[k],2) if k in n and k in o else ""
            w.writerow(row)

def comparison_figure():
    w=800
    b=[text(36,48,"Four feeds changed by pagination or deduplication",27,weight=700),
       text(36,81,"21 Dec 2026 · same RSS responses, two calculation rules",19,MUTED),
       text(36,116,"First page · raw items",20,GRAY,weight=600),
       text(425,116,"Linked pages · unique items",20,VIOLET,weight=600)]
    for i,r in enumerate(PAIRED):
        y=160+130*i
        o,n=r["first_page"],r["linked_pages"]
        b.append(text(36,y,r["show"],24,weight=700))
        b.append(text(765,y,f"{n['pages']} pages · {n['duplicates']} repeats",18,MUTED,'end'))
        m=max(o["episodes"],n["episodes"])
        for j,(f,color) in enumerate(((o,GRAY),(n,VIOLET))):
            x=36+389*j
            b.append(text(x,y+30,f"{f['episodes']:,} · ${f['card_usd']:,.2f}",21,color,weight=600))
            b.append(f'<rect x="{x}" y="{y+44}" width="{345*f["episodes"]/m:.1f}" height="15" rx="4" fill="{color}"/>')
    b.append(text(36,704,"Prices use declared durations and $0.002 per audio minute.",18,MUTED))
    (POST/"comparison.svg").write_text(svg(w,735,"".join(b),"Four directly checked changes","Same-response comparison of counts and quotes for the four affected feeds."))

def cover_figure():
    hours=sorted((r["feed"]["seconds"]/3600 for r in NEW["rows"] if "feed" in r),reverse=True)
    b=['<rect width="1600" height="900" fill="#14112b"/>']
    for i,v in enumerate(hours):
        width=780/len(hours)-2
        bh=max(3,(v/hours[0])**0.5*640)
        b.append(f'<rect x="{760+i*(width+2):.1f}" y="{760-bh:.1f}" width="{width:.1f}" height="{bh:.1f}" rx="2" fill="#8f7bff"/>')
    b += [text(80,183,"TOP 100 PODCASTS · US · 21 DEC 2026",24,"#b8acff",weight=700),
          text(80,330,f"{after['seconds']/3600:,.0f}",150,"#ffffff",weight=700),
          text(84,400,"hours across 95 public RSS feeds",34,"#e8e4ff"),
          text(84,520,f"${after['card_usd']:,.0f}",88,"#8f7bff",weight=700),
          text(84,572,"linked pages · repeat entries skipped",30,"#e8e4ff"),
          text(84,726,"modelmarket.dev",26,"#b8acff",weight=600)]
    (HERE/"repeat-cover.svg").write_text(svg(1600,900,"".join(b),"Repeat measurement","91,256 declared hours across 95 public RSS feeds."))

if __name__=="__main__":
    compare_csv()
    comparison_figure()
    cover_figure()
    print(before,after)
