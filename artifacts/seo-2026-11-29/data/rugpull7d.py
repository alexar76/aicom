import json, urllib.request, collections, time, sys
BASE="https://histor.modelmarket.dev/api/v1/changes?limit=200"
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"aicom-seo-measure"}),timeout=60))
        except Exception as e: time.sleep(3)
    raise SystemExit("fetch failed "+u)
first=get(BASE)["changes"]; newest=first[0]["observed_at"]
import datetime as dt
cut=(dt.datetime.strptime(newest,"%Y-%m-%dT%H:%M:%SZ")-dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
rows=[]; page=first
while page:
    stop=False
    for c in page:
        if c["observed_at"]<cut: stop=True; break
        rows.append(c)
    if stop: break
    page=get(BASE+f"&before={page[-1]['id']}")["changes"]
json.dump(rows,open("changes-7d.json","w"))
def fields(c):
    f=set()
    for m in c["summary"].get("modified") or []: f|=set((m.get("fields") or {}).keys())
    return f
servers=collections.Counter(c["target_id"] for c in rows)
desc=[c for c in rows if "description" in fields(c)]
def same_ver(c):
    a,b=c.get("from_server_version"),c.get("to_server_version")
    return a is not None and a==b
def ver_known(c): return c.get("from_server_version") is not None and c.get("to_server_version") is not None
out={"window":[cut,newest],"changes":len(rows),"servers_changed":len(servers),
 "changes_with_description_edit":len(desc),"servers_with_description_edit":len({c["target_id"] for c in desc}),
 "desc_edits_version_known":sum(ver_known(c) for c in desc),"desc_edits_same_server_version":sum(same_ver(c) for c in desc),
 "servers_desc_edit_same_version":len({c["target_id"] for c in desc if same_ver(c)}),
 "added_or_removed_tools":sum(bool(c["summary"].get("added") or c["summary"].get("removed")) for c in rows),
 "new_addresses":sum(bool(c["summary"].get("newAddresses")) for c in rows),
 "top_servers_share":round(sum(n for _,n in servers.most_common(10))/max(1,len(rows)),3)}
print(json.dumps(out,indent=1)); json.dump(out,open("rugpull7d-summary.json","w"),indent=1)
