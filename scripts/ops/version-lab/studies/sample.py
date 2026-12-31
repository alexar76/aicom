#!/usr/bin/env python3
"""Draw the packages of the three laptop studies from the local copy of HISTOR's database (14 December 2026).

    histor/.venv/bin/python sample.py       writes readonly.jsonl, tools.jsonl, clock.jsonl,
                                                                   deps.jsonl and frame.json next to this file

One package per publisher (npm scope, else the repository's owner, else the package itself), so no family of clones
counts many times; the order is random with a fixed seed. Versions and release times come from npm and PyPI.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg

HERE = Path(__file__).resolve().parent
SEED = 20261228
SIZE = 300                     # packages per study; the dependency study takes half from each of its two groups
FRESH = "2026-11-30T14:02:00Z"  # a tool list read in the two weeks before the copy was taken
RO_TOOLS, RW_TOOLS = 10, 4     # tools called per package: declared read-only, declared not read-only
MIN_AGE_DAYS = 90
NPM_NAME = re.compile(r"^(@[a-z0-9][a-z0-9._~-]{0,100}/)?[a-z0-9][a-z0-9._~-]{0,100}$")
PYPI_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]{0,126}[A-Za-z0-9])?$")
VERSION = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.+_-]{0,63}$")
NOW = dt.datetime.now(dt.UTC)

QUERY = """
SELECT t.endpoint, t.repository, o.status, o.package_version, o.launch, o.observed_at, t.current_toolset, t.current_extras
FROM targets t JOIN LATERAL (SELECT * FROM observations o WHERE o.target_id = t.id ORDER BY observed_at DESC LIMIT 1) o ON true
WHERE t.transport = 'stdio' AND t.delisted = 0 AND (t.endpoint LIKE 'npm:%' OR t.endpoint LIKE 'pypi:%')
ORDER BY t.endpoint"""


def publisher(registry: str, name: str, repository: str | None) -> str:
    if registry == "npm" and name.startswith("@"):
        return "npm:" + name.split("/")[0]
    m = re.search(r"(github|gitlab)\.com[/:]([^/\s]+)/", (repository or "") + "/")
    return f"{m.group(1)}:{m.group(2).lower()}" if m else f"{registry}:{name.lower()}"


def fetch(url: str) -> dict | None:
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "version-lab-sample/1", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                return None
        except (OSError, ValueError):
            pass
        time.sleep(2 * (attempt + 1))
    return None


def release(row: dict, latest: bool) -> dict | None:
    """The version to run and when it came out, or None when it cannot be installed any more."""
    if row["registry"] == "npm":
        meta = fetch("https://registry.npmjs.org/" + urllib.parse.quote(row["name"], safe="@"))
        if not meta:
            return None
        newest = (meta.get("dist-tags") or {}).get("latest")
        version = newest if latest or not row["version"] else row["version"]
        if version not in (meta.get("versions") or {}):
            return None
        published = (meta.get("time") or {}).get(version)
    else:
        meta = fetch(f"https://pypi.org/pypi/{urllib.parse.quote(row['name'])}/json")
        if not meta:
            return None
        version = meta["info"]["version"] if latest or not row["version"] else row["version"]
        files = [f for f in (meta.get("releases") or {}).get(version) or [] if f["packagetype"] == "bdist_wheel" and not f.get("yanked")]
        if not files:
            return None
        published = max(f["upload_time_iso_8601"] for f in files)
    return {"version": version, "published": published} if published and VERSION.match(version) else None


def supplied(launch: str | None) -> dict:
    try:
        given = (json.loads(launch or "{}") or {}).get("supplied") or {}
    except ValueError:
        return {}
    return {k: given[k] for k in ("env", "args", "pins", "runtime") if given.get(k)}


def draw(rows: list[dict], rng: random.Random, size: int, latest: bool = False, fits=lambda r: True) -> list[dict]:
    """The first `size` packages of a random order that can still be installed, one per publisher."""
    order = rows[:]
    rng.shuffle(order)
    seen: set[str] = set()
    order = [r for r in order if not (r["publisher"] in seen or seen.add(r["publisher"]))]
    out: list[dict] = []
    with ThreadPoolExecutor(20) as pool:
        for at in range(0, len(order), 60):
            part = order[at:at + 60]
            for row, rel in zip(part, pool.map(lambda r: release(r, latest), part), strict=True):
                if rel and fits(rel) and len(out) < size:
                    out.append({**row, **rel})
            print(f"  {len(out)}/{size} after {min(at + 60, len(order))} looked up", file=sys.stderr, flush=True)
            if len(out) >= size:
                break
    return out


def job(study: str, row: dict, **more) -> dict:
    return {"study": study, "registry": row["registry"], "name": row["name"], "version": row["version"], **row["supplied"], **more}


def write(name: str, rows: list[dict]) -> None:
    (HERE / name).write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8")


def main() -> None:
    frame: dict[str, object] = {"snapshot": "2026-12-14T14:02:00Z", "seed": SEED, "drawn": NOW.strftime("%Y-%m-%dT%H:%M:%SZ")}
    with psycopg.connect("dbname=histor_research") as db:
        rows = []
        for endpoint, repository, status, version, launch, at, toolset, extras in db.execute(QUERY):
            registry, _, name = endpoint.partition(":")
            if (NPM_NAME if registry == "npm" else PYPI_NAME).match(name):
                rows.append({"registry": registry, "name": name, "status": status, "version": version, "at": at, "supplied": supplied(launch),
                             "publisher": publisher(registry, name, repository), "toolset": toolset, "extras": extras})
        frame["packages"] = len(rows)
        fresh = [r for r in rows if r["status"] == "ok" and r["at"] >= FRESH and r["toolset"]]
        frame["answering"] = len(fresh)

        marked: dict[str, dict[str, bool]] = {}
        for digest, body in db.execute("SELECT digest, body FROM blobs WHERE kind = 'toolextras' AND digest = ANY(%s)", ([r["extras"] for r in fresh if r["extras"]],)):
            hints = {}
            for tool, extra in ((json.loads(body) or {}).get("tools") or {}).items():
                hint = ((extra.get("annotations") if isinstance(extra, dict) else None) or {})
                if isinstance(hint, dict) and isinstance(hint.get("readOnlyHint"), bool):
                    hints[tool] = hint["readOnlyHint"]
            marked[digest] = hints
        reading = [r for r in fresh if any(marked.get(r["extras"], {}).values())]
        frame["readonly"] = {"packages": len(reading), "publishers": len({r["publisher"] for r in reading}),
                             "tools": sum(sum(marked[r["extras"]].values()) for r in reading)}

        rng = random.Random(SEED)
        chosen = draw(reading, rng, SIZE)
        write("readonly.jsonl", [job("readonly", r) for r in chosen])
        tools = []
        for r in chosen:
            listed = {t["name"]: t for t in json.loads(db.execute("SELECT body FROM blobs WHERE digest = %s", (r["toolset"],)).fetchone()[0])
                      if isinstance(t, dict) and isinstance(t.get("name"), str)}
            hints = marked[r["extras"]]
            for want, cap in ((True, RO_TOOLS), (False, RW_TOOLS)):
                names = sorted(n for n, v in hints.items() if v is want and n in listed)
                for n in rng.sample(names, min(cap, len(names))):
                    tools.append({"registry": r["registry"], "name": r["name"], "version": r["version"], "readOnly": want,
                                  "tool": {k: listed[n][k] for k in ("name", "description", "inputSchema") if k in listed[n]}})
        write("tools.jsonl", tools)
        frame["readonly"]["called"] = dict(collections.Counter("read-only" if t["readOnly"] else "not read-only" for t in tools))

        write("clock.jsonl", [job("clock", r) for r in draw(fresh, rng, SIZE)])
        frame["clock"] = {"packages": len(fresh), "publishers": len({r["publisher"] for r in fresh})}

        def old(rel: dict) -> bool:
            return (NOW - dt.datetime.fromisoformat(rel["published"].replace("Z", "+00:00"))).days >= MIN_AGE_DAYS

        deps = []
        for group, members in (("answers", [r for r in rows if r["status"] == "ok"]),
                               ("silent", [r for r in rows if r["status"] in ("exited", "timeout", "protocol")])):
            frame[f"deps-{group}"] = {"packages": len(members), "publishers": len({r["publisher"] for r in members}),
                                      "by_registry": dict(collections.Counter(r["registry"] for r in members))}
            for r in draw(members, rng, SIZE // 2, latest=True, fits=old):
                r["supplied"].pop("pins", None)             # the pin HISTOR uses today is what this study asks about
                deps.append(job("deps", r, published=r["published"], group=group))
        rng.shuffle(deps)
        write("deps.jsonl", deps)
    (HERE / "frame.json").write_text(json.dumps(frame, indent=1) + "\n")
    print(json.dumps(frame, indent=1))


if __name__ == "__main__":
    main()
