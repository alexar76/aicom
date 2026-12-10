# robots.txt coverage of the registry's remote MCP servers, 2026-12-09

Read-only measurement for the robots.txt work of 9 December (owner: «Как закрыть дыру честно - делай», the article).

- `summary.json`: HISTOR's database (`targets`, remote and not delisted) read on 2026-12-09 at 19:50 UTC, with the status
  of HISTOR's last attempt per server and, for a robots.txt refusal, the deciding rule and group parsed from
  `last_detail`; and the other observers' published digest files fetched at 19:55 UTC (mcpwatch `digests.jsonl`,
  MCP Transparency Log `tool-digests-latest.jsonl`, CrawlCheck's list), matched by name and endpoint. A row with a null
  digest does not count as read.
- `robots-disallowed-2026-12-09.tsv.gz`: the 11,349 servers: id, name, endpoint, transport, status, rule, group, last
  attempt.
- `make_figures.py`: the article's figures from `summary.json`.

Result: 11,349 of 63,051 remote servers (18%) on 9,519 sites are closed to HISTOR by robots.txt; 286 more have a
robots.txt that does not answer. 11,348 of the rules are in a `User-agent: *` group, one names HISTOR. By what the rule
closes: the whole site 3,571, an API prefix 3,691, the MCP path by name 4,016, another path 71. 6,740 of the closed
servers were read by another observer (MCP Transparency Log 6,719, mcpwatch 4,447). On 2026-11-02: 4,708 of 33,520.
