#!/usr/bin/env python3
"""What else moved when a tool switched readOnlyHint from false to true (HISTOR snapshot 2026-11-16).

Asked on the AAIF Security & Privacy list (2026-12-04) about the 321 tools / 78 servers of
https://modelmarket.dev/blog/the-ai-sdks-mcp-drift-check-doesnt-hash-readonlyhint/ :
  1. is a switch counted between two reads of the same server version, or across version changes?
  2. how many of the 321 changed their description or input schema at the same time?

usage: hint_flip_context.py <snapshot folder> [since] [until] [direction]
  folder holds servers, changes, extras_changes and package_observations (.jsonl.gz) of
  https://histor.modelmarket.dev/datasets/2026-11-16/ ; direction is false_to_true (default) or true_to_false.

The selection of moves is blind_spots.py's (every extras_changes row in the window, truncated ones included), so
the tool and server totals must come out as the article's 321 / 78 (524 / 189 the other way). "Same time" means the
same read: the changes row of the same server at the same observedAt names that tool as modified, with the field
that moved. A version is "known" when the record has it on both sides: for a package, the version the sandbox ran
in the run that served the old annotations and in the run that served the new ones (package_observations); for a
remote server, the serverInfo version in the changes row of that read, which exists only when the contract moved
too. A remote read where only annotations moved has no version in the snapshot.
"""
import collections
import gzip
import json
import sys

TOP_ADDITIONAL = '$."additionalProperties"'
DIRECTIONS = {"false_to_true": (False, True), "true_to_false": (True, False)}


def jl(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            yield json.loads(line)


def summary(row):
    s = row["summaryJson"]
    return json.loads(s) if isinstance(s, str) else s


def main(folder, since="2026-10-23T18:22:44Z", until="2026-11-16T06:29:45Z", direction="false_to_true"):
    before, after = DIRECTIONS[direction]
    remote = {}
    for r in jl(f"{folder}/servers.jsonl.gz"):
        remote[r["id"]] = (r.get("endpoint") or "").startswith("http")
    contract = {}
    for r in jl(f"{folder}/changes.jsonl.gz"):
        if since <= r["observedAt"] <= until:
            contract[(r["serverId"], r["observedAt"])] = r

    moves = []  # one per (read, tool) where readOnlyHint went before -> after
    for r in jl(f"{folder}/extras_changes.jsonl.gz"):
        if not since <= r["observedAt"] <= until:
            continue
        s = summary(r)
        for tool, d in (s.get("tools") or {}).items():
            v = (d.get("annotations") or {}).get("readOnlyHint")
            if v and v[0] is before and v[1] is after:
                title = "title" in (d.get("annotations") or {}) or "title" in (d.get("members") or {})
                others = sorted(k for k in (d.get("annotations") or {}) if k not in ("readOnlyHint", "title"))
                moves.append({"sid": r["serverId"], "at": r["observedAt"], "tool": tool, "from": r["fromExtrasDigest"],
                              "to": r["toExtrasDigest"], "title": title, "other_annotations": others,
                              "truncated": bool(s.get("truncated"))})

    pkg_sids = {m["sid"] for m in moves if not remote.get(m["sid"], False)}
    runs = collections.defaultdict(list)
    for r in jl(f"{folder}/package_observations.jsonl.gz"):
        if r["serverId"] in pkg_sids and r.get("toolExtrasDigest"):
            runs[r["serverId"]].append(r)
    for v in runs.values():
        v.sort(key=lambda r: r["observedAt"])

    for m in moves:
        c = contract.get((m["sid"], m["at"]))
        cs = summary(c) if c else None
        fields = set()
        if cs:
            for mod in cs.get("modified", []):
                if mod.get("tool") == m["tool"]:
                    f = mod.get("fields") or {}
                    fields |= set(f)
                    if "inputSchema" in f and all(p.get("path") == TOP_ADDITIONAL for p in (f["inputSchema"] or [])):
                        fields.discard("inputSchema")
                        fields.add("inputSchema.additionalProperties(top)")
        m["contract_read"] = bool(c)
        m["contract_detail"] = cs.get("detail") if cs else None
        m["fields"] = sorted(fields)
        m["remote"] = remote.get(m["sid"], False)
        m["version"] = "unknown"
        if m["remote"]:
            if c and c.get("fromServerVersion") and c.get("toServerVersion"):
                m["version"] = "same" if c["fromServerVersion"] == c["toServerVersion"] else "changed"
                m["versions"] = [c["fromServerVersion"], c["toServerVersion"]]
        else:
            rs = runs.get(m["sid"], [])
            new = next((r for r in rs if r["observedAt"] == m["at"] and r["toolExtrasDigest"] == m["to"]), None)
            old = None
            if new:
                old = next((r for r in reversed(rs) if r["observedAt"] < m["at"] and r["toolExtrasDigest"] == m["from"]), None)
            if new and old and new.get("packageVersion") and old.get("packageVersion"):
                m["version"] = "same" if new["packageVersion"] == old["packageVersion"] else "changed"
                m["versions"] = [old["packageVersion"], new["packageVersion"]]
            elif new and old:
                m["version"] = "unrecorded"  # runs before 2026-10-26 carry no packageVersion

    def behaviour(m):
        return bool({"description", "inputSchema"} & set(m["fields"]))

    pairs = collections.defaultdict(list)
    for m in moves:
        pairs[(m["sid"], m["tool"])].append(m)
    out = collections.OrderedDict()
    out["window"] = [since, until]
    out["direction"] = direction
    out["moves"] = len(moves)
    out["tools"] = len(pairs)
    out["servers"] = len({p[0] for p in pairs})
    out["tools_remote"] = sum(1 for p in pairs if remote.get(p[0], False))
    out["tools_package"] = sum(1 for p in pairs if not remote.get(p[0], False))

    def agg(keys):
        return {"tools": len(keys), "servers": len({k[0] for k in keys})}

    # Q2, per tool: did any of its moves come with a description or input-schema change of the same tool?
    with_b = {k for k, ms in pairs.items() if any(behaviour(m) for m in ms)}
    with_desc = {k for k, ms in pairs.items() if any("description" in m["fields"] for m in ms)}
    with_schema = {k for k, ms in pairs.items() if any("inputSchema" in m["fields"] for m in ms)}
    with_any_contract = {k for k, ms in pairs.items() if any(m["fields"] for m in ms)}
    # A names-only read compared names only (one side could not be digested): what moved in a tool is not known.
    unknown = {k for k, ms in pairs.items() if k not in with_any_contract and any(m["contract_detail"] == "names-only" for m in ms)}
    alone = set(pairs) - with_any_contract - unknown
    with_title_only = {k for k in alone if any(m["title"] for m in pairs[k])}
    other_tool = {k for k in alone if any(m["contract_read"] for m in pairs[k])}
    out["q2_per_tool"] = {
        "description_or_input_schema_changed_in_the_same_read": agg(with_b),
        "of_which_description": agg(with_desc),
        "of_which_input_schema": agg(with_schema),
        "any_contract_field_of_that_tool_changed": agg(with_any_contract),
        "not_known__read_compared_names_only": agg(unknown),
        "hint_alone_for_that_tool": agg(alone),
        "hint_alone__only_its_title_moved_with_it": agg(with_title_only),
        "hint_alone__another_tool_of_the_server_changed_in_that_read": agg(other_tool),
        "hint_alone__nothing_in_the_contract_of_any_tool_moved": agg(alone - other_tool),
    }
    out["q2_fields_on_moves"] = dict(collections.Counter(f for m in moves for f in m["fields"]).most_common())
    out["q2_moves_in_names_only_reads"] = sum(1 for m in moves if m["contract_detail"] == "names-only")
    out["q2_moves_with_truncated_annotation_summary"] = sum(1 for m in moves if m["truncated"])

    # Q1, per move and per tool.
    out["q1_moves_by_version"] = {
        kind: dict(collections.Counter(m["version"] for m in moves if m["remote"] == (kind == "remote")))
        for kind in ("remote", "package")}
    first = {k: sorted(ms, key=lambda m: m["at"])[0] for k, ms in pairs.items()}
    def by_version(keys):
        res = {}
        for kind in ("remote", "package"):
            groups = collections.defaultdict(set)
            for k in keys:
                if first[k]["remote"] == (kind == "remote"):
                    groups[first[k]["version"]].add(k)
            res[kind] = {v: agg(g) for v, g in sorted(groups.items())}
        return res

    out["q1_tools_by_version_of_first_move"] = by_version(set(pairs))
    per_server = collections.Counter(k[0] for k in pairs)
    out["largest_server_share"] = {"tools": per_server.most_common(1)[0][1], "of": len(pairs),
                                   "servers_with_one_tool": sum(1 for v in per_server.values() if v == 1)}
    hint_alone_same = {k for k in alone if any(m["version"] == "same" for m in pairs[k])}

    out["hint_alone_at_an_unchanged_recorded_version"] = agg(hint_alone_same)
    out["hint_alone_by_version_of_first_move"] = by_version(alone)
    out["with_description_or_schema_by_version_of_first_move"] = by_version(with_b)
    out["moves_per_tool"] = dict(sorted(collections.Counter(len(ms) for ms in pairs.values()).items()))
    json.dump(out, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main(*sys.argv[1:])
