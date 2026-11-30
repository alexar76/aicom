"""Inside the candidate image, host network, read-only: the two reads of 7 to 28 November that were set beside a
listing's new address now agree at the address the listing had then, and an ordinary row is judged as before."""
from histor import digest_xcheck as dx
rows = [
    {"name": "com.evidentagents/reviews", "endpoint": "https://evidentagents.com/mcp/check", "earlier": True,
     "digest": "sha256-YGHecV5b323ID+cdjOW7/Si73iNHv5oWHoigQM7Tp2A=", "read_at": "2026-11-14T21:05:40.295Z"},
    {"name": "com.odilelabs/gate", "endpoint": "https://gate.odilelabs.com/mcp/setup", "earlier": True,
     "digest": "sha256-SAM+K0QllsYttdvHdj2mtaapy3ehRL4YvmFDTSYiz8A=", "read_at": "2026-11-16T18:37:54.289Z"},
    {"name": "com.stackerscan/stackerscan", "endpoint": "https://www.stackerscan.com/mcp",
     "digest": "sha256-lFzTqM1s6ndFq8YMiOsf6Jskqa9BooUoNyjtjuqYvAU=", "read_at": "2026-11-08T05:24:00Z"},
]
report = dx.xcheck(rows, dx.fetch_json, "http://127.0.0.1:9490", pause=0.2)
got = [(r["verdict"], r.get("endpoint_then")) for r in report["rows"]]
print(got)
assert got == [("agree", "https://evidentagents.com/mcp"), ("agree", "https://gate.odilelabs.com/mcp"), ("disagree", None)], got
print("check ok: two earlier reads agree at the listing's address of that time; the revision case is still a disagreement")
