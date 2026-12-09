"""package.check@v1: before an agent runs `npm install` or `pip install` — is this name real, and what is known.

Give `package` (and `ecosystem`: npm or pypi; or write npm:left-pad, pypi:requests, left-pad@1.3.0,
requests==2.31.0) and optionally `version`. The agent asks the registry itself and OSV, and answers:

- not_found: the registry has no such package. A name a model made up is the name an attacker
  registers next, so the answer is "do not install", with the existing names it resembles (npm).
- malicious: OSV holds a malicious-package record (MAL-…) for it, or npm replaced it with a
  security placeholder.
- suspicious: it exists, is rarely downloaded, and its name is one edit from a package downloaded
  at least a hundred times more (npm); or it was created under 30 days ago and almost nobody uses it.
- caution: this version is under 7 days old, is deprecated or yanked, runs install scripts, or has
  known advisories.
- version_not_found, ok.

With the verdict: when the package and the version were published and how old they are, the number
of versions, npm's downloads of the last week, install scripts, deprecation or yank, whether npm
lists a provenance attestation, and the advisory ids OSV lists for the version. `thresholds` names
every number used, so a caller can apply its own.

What it reads: registry.npmjs.org and api.npmjs.org, or pypi.org; and api.osv.dev. Ages are counted
to the registry's own Date header, so the same replies give the same answer. It does not download
or read the package's code, and "ok" is not a statement that the code is safe. PyPI publishes no
download counts, so the look-alike check runs for npm only. To check where a release was built, use
package.provenance.verify.
"""
# ruff: noqa: E501 — answer texts are kept whole

import json
import re

NPM = "https://registry.npmjs.org"
NPM_API = "https://api.npmjs.org"
PYPI = "https://pypi.org"
OSV = "https://api.osv.dev/v1/querybatch"


_REPOSITORY_HOSTS = ("github.com", "gitlab.com", "codeberg.org", "bitbucket.org")


def _is_repository_url(value) -> bool:
    """True when *value* points at a known code host — by its parsed host name, not by a substring of the URL.

    No imports: the sandbox gives a handler json and re only, so the authority is cut out by hand.
    """
    if not isinstance(value, str):
        return False
    text = value.strip()
    scheme, sep, rest = text.partition("://")
    if not sep or scheme.lower() not in ("http", "https"):
        return False
    authority, _, path = rest.partition("/")
    authority = authority.split("?", 1)[0].split("#", 1)[0]
    if "@" in authority:          # user:pass@host — the part before @ is not the host
        authority = authority.rsplit("@", 1)[1]
    host = authority.rsplit(":", 1)[0] if not authority.endswith("]") else authority
    host = host.lower().rstrip(".")
    if not any(host == h or host.endswith("." + h) for h in _REPOSITORY_HOSTS):
        return False
    return bool(path.split("?", 1)[0].split("#", 1)[0].strip("/"))


THRESHOLDS = {
    "new_package_days": 30,           # a package younger than this is "new"
    "new_package_weekly_downloads": 1000,  # … and "almost unused" below this (npm)
    "new_package_versions": 2,        # … or with at most this many versions (PyPI: no downloads)
    "fresh_version_days": 7,          # a release younger than this is still inside most yank windows
    "lookalike_ratio": 100,           # the resembled package has at least this many times the downloads
    "lookalike_weekly_downloads": 100000,  # … and at least this many a week
}
NPM_NAME = re.compile(r"^(@[a-z0-9~-][a-z0-9._~-]*/)?[A-Za-z0-9~-][A-Za-z0-9._~-]*$")
PYPI_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+!_~-]{0,79}$")
STAMP = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
INSTALL_SCRIPTS = ("preinstall", "install", "postinstall")
MAX_CANDIDATES = 127   # npm's bulk download counts take 128 names; one is the package itself
MAX_ADVISORIES = 30
# Characters people and models swap: look-alikes on screen and neighbours in common misspellings.
SWAPS = (("0", "o"), ("1", "l"), ("1", "i"), ("l", "i"), ("5", "s"), ("c", "k"), ("s", "z"),
         ("rn", "m"), ("vv", "w"), ("ph", "f"))
PREFIXES = ("node-", "js-", "npm-")
SUFFIXES = ("-js", ".js", "js", "-node", "-npm", "-lib", "-pkg", "2")


class _TooLarge(Exception):
    """The reply is over what one fetch may bring back: a long history, not an error."""


# ------------------------------------------------------------------ small helpers


def _get(url, accept="application/json"):
    try:
        return fetch(url, headers={"accept": accept})  # noqa: F821 — the sandbox provides fetch()
    except RuntimeError as exc:
        if "larger than" in str(exc):
            raise _TooLarge(url) from None
        raise


def _days(stamp):
    """Days since 1970-01-01 of an ISO date-time's date, or None."""
    m = STAMP.match(stamp or "")
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    y -= mo <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
    return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468


def _http_date(text):
    """An HTTP Date header as YYYY-MM-DDTHH:MM:SSZ, or None."""
    parts = (text or "").replace(",", " ").split()
    if len(parts) != 6 or parts[5] != "GMT" or parts[2] not in MONTHS:
        return None
    clock = parts[4].split(":")
    if not (parts[1].isdigit() and parts[3].isdigit() and len(parts[3]) == 4 and len(clock) == 3
            and all(len(item) == 2 and item.isdigit() for item in clock)):
        return None
    return (parts[3] + "-" + str(MONTHS.index(parts[2]) + 1).zfill(2) + "-" + parts[1].zfill(2)
            + "T" + ":".join(clock) + "Z")


def _age(then, now):
    a, b = _days(then), _days(now)
    return None if a is None or b is None else max(0, b - a)


def _second(stamp):
    """A registry time cut to the second, as YYYY-MM-DDTHH:MM:SSZ."""
    m = STAMP.match(stamp or "")
    return stamp[:19] + "Z" if m else None


def _parse(payload):
    if not isinstance(payload, dict):
        raise ValueError("send an object: package (e.g. npm:left-pad or pypi:requests) and optionally version")
    spec = payload.get("package")
    if not isinstance(spec, str) or not spec.strip() or len(spec) > 300:
        raise ValueError("package is required: a name, npm:<name>, pypi:<name>, <name>@<version> or <name>==<version>")
    spec = spec.strip()
    ecosystem = payload.get("ecosystem")
    if isinstance(ecosystem, str):
        ecosystem = ecosystem.strip().lower()
    lowered = spec.lower()
    for prefix, eco in (("npm:", "npm"), ("pypi:", "pypi"), ("pip:", "pypi")):
        if lowered.startswith(prefix):
            if ecosystem and ecosystem != eco:
                raise ValueError("package says " + eco + " and ecosystem says " + str(ecosystem))
            ecosystem, spec = eco, spec[len(prefix):].strip()
            break
    if ecosystem not in ("npm", "pypi"):
        raise ValueError("say which registry: ecosystem npm or pypi, or write npm:<name> / pypi:<name>")
    version = payload.get("version")
    if version is not None and not isinstance(version, str):
        raise ValueError("version must be a string such as 1.3.0")
    if ecosystem == "pypi" and "==" in spec:
        spec, _, inline = spec.partition("==")
        version = version or inline
    elif ecosystem == "npm" and "@" in spec[1:]:
        cut = spec.rindex("@")
        spec, inline = spec[:cut], spec[cut + 1:]
        version = version or inline
    name = spec.strip()
    version = (version or "").strip() or None
    if version and version.lower() == "latest":
        version = None
    if version and not VERSION.match(version):
        raise ValueError("version must be one exact version such as 1.3.0, not a range")
    if ecosystem == "npm":
        if len(name) > 214 or not NPM_NAME.match(name):
            raise ValueError("not an npm package name: " + name[:80])
    else:
        if len(name) > 200 or not PYPI_NAME.match(name):
            raise ValueError("not a PyPI project name: " + name[:80])
        name = re.sub(r"[-_.]+", "-", name).lower()   # PEP 503: the registry's own spelling
    return ecosystem, name, version


def _advisories(ecosystem, name, version):
    query = {"package": {"name": name, "ecosystem": "npm" if ecosystem == "npm" else "PyPI"}}
    if version:
        query["version"] = version
    out = {"source": "api.osv.dev", "for_version": version, "count": None, "ids": [], "malicious": []}
    try:
        reply = fetch(OSV, method="POST", json={"queries": [query]})  # noqa: F821
    except RuntimeError as exc:
        out["problem"] = str(exc)[:160]
        return out
    if not reply.ok:
        out["problem"] = "OSV answered HTTP " + str(reply.status)
        return out
    try:
        results = reply.json().get("results") or [{}]
    except ValueError:
        out["problem"] = "OSV's answer is not JSON"
        return out
    first = results[0] if isinstance(results[0], dict) else {}
    ids = sorted({str(v.get("id")) for v in first.get("vulns") or [] if isinstance(v, dict) and v.get("id")})
    out["count"] = len(ids)
    out["ids"] = ids[:MAX_ADVISORIES]
    out["malicious"] = [i for i in ids if i.startswith("MAL-")]
    if first.get("next_page_token") or len(ids) > MAX_ADVISORIES:
        out["more"] = True
    return out


# ------------------------------------------------------------------ npm


def _npm_path(name):
    return name.replace("/", "%2F")


def _candidates(name):
    """Names one edit away from `name`, the likeliest first, at most MAX_CANDIDATES."""
    if name.startswith("@") or not 4 <= len(name) <= 40:
        return []
    seen, out = {name}, []

    def add(candidate, how):
        if candidate not in seen and len(candidate) >= 2 and NPM_NAME.match(candidate) \
                and candidate == candidate.lower() and len(out) < MAX_CANDIDATES:
            seen.add(candidate)
            out.append((candidate, how))

    n = len(name)
    for i in range(n):
        add(name[:i] + name[i + 1:], "one character more")
    for i in range(n - 1):
        add(name[:i] + name[i + 1] + name[i] + name[i + 2:], "two characters swapped")
    for sep in "-_.":
        if sep in name:
            add(name.replace(sep, ""), "separator added")
            for other in "-_.":
                add(name.replace(sep, other), "another separator")
    for prefix in PREFIXES:
        if name.startswith(prefix):
            add(name[len(prefix):], "prefix " + prefix + " added")
    for suffix in SUFFIXES:
        if name.endswith(suffix):
            add(name[:-len(suffix)], "suffix " + suffix + " added")
    for a, b in SWAPS:
        for old, new in ((a, b), (b, a)):
            start = name.find(old)
            while start != -1:
                add(name[:start] + new + name[start + len(old):], old + " for " + new)
                start = name.find(old, start + 1)
    for i in range(1, n):
        add(name[:i] + "-" + name[i:], "separator removed")
    for i in range(n + 1):
        for char in "aeiouy" + (name[i - 1] if i else ""):
            add(name[:i] + char + name[i:], "one character fewer")
    for i in range(n + 1):
        for char in "bcdfghjklmnpqrstvwxz":
            add(name[:i] + char + name[i:], "one character fewer")
    return out


def _npm_downloads(name, candidates):
    """({name: downloads of the last week or None}, the week, a problem or None)."""
    names = [name] + [c for c, _ in candidates]
    try:
        reply = fetch(NPM_API + "/downloads/point/last-week/" + ",".join(names),  # noqa: F821
                      headers={"accept": "application/json"})
    except RuntimeError as exc:
        return {}, None, str(exc)[:160]
    if reply.status == 404 and len(names) == 1:
        return {name: None}, None, None
    if not reply.ok:
        return {}, None, "npm's download counts answered HTTP " + str(reply.status)
    try:
        body = reply.json()
    except ValueError:
        return {}, None, "npm's download counts are not JSON"
    if not isinstance(body, dict):
        return {}, None, "npm's download counts are not an object"
    if "downloads" in body and "package" in body:      # one name: npm answers the flat form
        body = {str(body["package"]): body}
    counts, week = {}, None
    for key in names:
        row = body.get(key)
        counts[key] = row.get("downloads") if isinstance(row, dict) and isinstance(row.get("downloads"), int) else None
        if isinstance(row, dict) and row.get("start") and not week:
            week = {"start": row.get("start"), "end": row.get("end")}
    return counts, week, None


def _lookalikes(name, candidates, counts, own):
    floor = THRESHOLDS["lookalike_weekly_downloads"]
    ratio = THRESHOLDS["lookalike_ratio"]
    found = []
    for candidate, how in candidates:
        n = counts.get(candidate)
        if isinstance(n, int) and n >= floor and n >= ratio * max(own or 0, 1):
            found.append({"name": candidate, "weekly_downloads": n, "difference": how})
    found.sort(key=lambda row: (-row["weekly_downloads"], row["name"]))
    return found[:5]


def _npm(name, version):
    out = {"ecosystem": "npm", "package": name, "registry_page": "https://www.npmjs.com/package/" + name}
    asked = [NPM + "/" + _npm_path(name)]
    large, doc, manifest, as_of = False, None, None, None
    try:
        reply = _get(asked[0])
    except _TooLarge:
        large, reply = True, None
    if reply is not None:
        as_of = _http_date(reply.headers.get("date"))
        if reply.status == 404:
            out["exists"] = False
        elif not reply.ok:
            raise RuntimeError("the npm registry answered HTTP " + str(reply.status))
        else:
            doc = reply.json()
            if not isinstance(doc, dict) or not isinstance(doc.get("versions"), dict) or not doc["versions"]:
                out["exists"] = False       # unpublished: the name is kept, no version is served
                out["unpublished"] = isinstance(doc, dict) and bool((doc.get("time") or {}).get("unpublished"))
                doc = None
    if doc is not None:
        out["exists"] = True
        times = doc.get("time") if isinstance(doc.get("time"), dict) else {}
        latest = (doc.get("dist-tags") or {}).get("latest")
        out.update(created_at=_second(times.get("created")), versions=len(doc["versions"]), latest=latest,
                   maintainers=len(doc.get("maintainers") or []))
        chosen = version or latest
        manifest = doc["versions"].get(chosen) if chosen else None
        out["version"] = chosen
        if manifest is not None:
            out["version_published_at"] = _second(times.get(chosen))
    elif large:
        # Too long a history for one reply: an old, much-published package. Its dates come from
        # the one version and from npm's search record instead.
        out.update(exists=True, history="too large to read in one reply: a long-published package",
                   created_at=None, versions=None)
        url = NPM + "/" + _npm_path(name) + "/" + (version or "latest")
        asked.append(url)
        reply = _get(url)
        as_of = _http_date(reply.headers.get("date"))
        if reply.status == 404:
            manifest = None
        elif not reply.ok:
            raise RuntimeError("the npm registry answered HTTP " + str(reply.status))
        else:
            manifest = reply.json()
        out["version"] = version or (manifest or {}).get("version")
        if manifest is not None:
            url = NPM + "/-/v1/search?text=" + _npm_path(name).replace("@", "%40") + "&size=5"
            asked.append(url)
            try:
                found = _get(url)
                rows = found.json().get("objects") if found.ok else []
            except (RuntimeError, ValueError, _TooLarge):
                rows = []
            for row in rows or []:
                package = row.get("package") if isinstance(row, dict) else None
                if isinstance(package, dict) and package.get("name") == name:
                    out["latest"] = package.get("version")
                    if package.get("version") == manifest.get("version"):
                        out["version_published_at"] = _second(package.get("date"))
                    break
    out["as_of"] = as_of
    candidates = _candidates(name)
    counts, week, problem = _npm_downloads(name, candidates) if not name.startswith("@") else ({}, None, None)
    if name.startswith("@"):
        asked.append(NPM_API + "/downloads/point/last-week/" + name)
        try:
            reply = fetch(asked[-1], headers={"accept": "application/json"})  # noqa: F821
            body = reply.json() if reply.ok else {}
            counts = {name: body.get("downloads") if isinstance(body.get("downloads"), int) else None}
            week = {"start": body.get("start"), "end": body.get("end")} if body.get("start") else None
        except (RuntimeError, ValueError) as exc:
            problem = str(exc)[:160]
    else:
        asked.append(NPM_API + "/downloads/point/last-week/<" + str(1 + len(candidates)) + " names>")
    own = counts.get(name)
    out["weekly_downloads"] = own
    if week:
        out["downloads_week"] = week
    if problem:
        out["downloads_problem"] = problem
    if name.startswith("@"):
        out["lookalike"] = {"checked": False, "why": "scoped names are not compared: the scope names the publisher"}
    elif not candidates:
        out["lookalike"] = {"checked": False, "why": "names shorter than 4 or longer than 40 characters are not compared"}
    elif problem:
        out["lookalike"] = {"checked": False, "why": problem}
    else:
        out["lookalike"] = {"checked": True, "names_compared": len(candidates),
                            "resembles": _lookalikes(name, candidates, counts, own)}
        if not out["exists"]:
            near = [{"name": c, "weekly_downloads": counts[c], "difference": how}
                    for c, how in candidates if isinstance(counts.get(c), int)]
            near.sort(key=lambda row: (-row["weekly_downloads"], row["name"]))
            out["existing_names_nearby"] = near[:5]
    if out["exists"] and manifest is None:
        out["version_exists"] = False
    elif manifest is not None:
        out["version_exists"] = True
        scripts = manifest.get("scripts") if isinstance(manifest.get("scripts"), dict) else {}
        out["install_scripts"] = [k for k in INSTALL_SCRIPTS if isinstance(scripts.get(k), str) and scripts[k].strip()]
        deprecated = manifest.get("deprecated")
        out["deprecated"] = deprecated[:300] if isinstance(deprecated, str) and deprecated else False
        dist = manifest.get("dist") if isinstance(manifest.get("dist"), dict) else {}
        out["provenance_listed"] = isinstance(dist.get("attestations"), dict)
        description = manifest.get("description") if isinstance(manifest.get("description"), str) else ""
        out["security_placeholder"] = str(manifest.get("version")) == "0.0.1-security" \
            or "security holding package" in description.lower()
    out["sources"] = asked
    return out, (out.get("version") if out.get("version_exists") else version)


# ------------------------------------------------------------------ PyPI


def _rss_releases(text):
    """[(version, YYYY-MM-DDTHH:MM:SSZ)] from PyPI's per-project release feed, newest first."""
    rows = []
    for item in re.findall(r"<item>(.*?)</item>", text, flags=re.S)[:60]:
        title = re.search(r"<title>([^<]{1,80})</title>", item)
        date = re.search(r"<pubDate>([^<]{1,40})</pubDate>", item)
        if title and date:
            rows.append((title.group(1).strip(), _http_date(date.group(1).strip())))
    return rows


def _pypi(name, version):
    out = {"ecosystem": "pypi", "package": name, "registry_page": PYPI + "/project/" + name + "/"}
    asked = [PYPI + "/pypi/" + name + "/json"]
    large, doc, as_of = False, None, None
    try:
        reply = _get(asked[0])
    except _TooLarge:
        large, reply = True, None
    if reply is not None:
        as_of = _http_date(reply.headers.get("date"))
        if reply.status == 404:
            out["exists"] = False
        elif not reply.ok:
            raise RuntimeError("PyPI answered HTTP " + str(reply.status))
        else:
            doc = reply.json()
    if doc is not None:
        info = doc.get("info") if isinstance(doc.get("info"), dict) else {}
        releases = doc.get("releases") if isinstance(doc.get("releases"), dict) else {}
        published = {}
        for ver, files in releases.items():
            stamps = sorted(f.get("upload_time_iso_8601") for f in files or []
                            if isinstance(f, dict) and f.get("upload_time_iso_8601"))
            if stamps:
                published[ver] = (stamps[0], all(bool(f.get("yanked")) for f in files))
        latest = info.get("version")
        chosen = version or latest
        out.update(exists=True, created_at=_second(min(v[0] for v in published.values())) if published else None,
                   versions=len(published), latest=latest, version=chosen)
        urls = info.get("project_urls") if isinstance(info.get("project_urls"), dict) else {}
        out["repository_listed"] = any(_is_repository_url(u) for u in urls.values())
        if chosen in published:
            out.update(version_exists=True, version_published_at=_second(published[chosen][0]),
                       yanked=published[chosen][1])
            if published[chosen][1] and chosen == latest and isinstance(info.get("yanked_reason"), str):
                out["yanked_reason"] = info["yanked_reason"][:300]
        else:
            out["version_exists"] = False
    elif large:
        out.update(exists=True, history="too large to read in one reply: a long-published project",
                   created_at=None, versions=None)
        url = PYPI + "/rss/project/" + name + "/releases.xml"
        asked.append(url)
        reply = _get(url, "application/rss+xml, application/xml, text/xml")
        as_of = _http_date(reply.headers.get("date"))
        if not reply.ok:
            raise RuntimeError("PyPI's release feed answered HTTP " + str(reply.status))
        rows = _rss_releases(reply.text)
        out["latest"] = rows[0][0] if rows else None
        chosen = version or out["latest"]
        out["version"] = chosen
        listed = dict(rows)
        if chosen in listed:
            out.update(version_exists=True, version_published_at=listed[chosen])
        elif version:
            # Older than the feed's forty releases, or not a release at all: ask for that one.
            url = PYPI + "/pypi/" + name + "/" + version + "/json"
            asked.append(url)
            reply = _get(url)
            if reply.status == 404:
                out["version_exists"] = False
            elif not reply.ok:
                raise RuntimeError("PyPI answered HTTP " + str(reply.status))
            else:
                files = reply.json().get("urls") or []
                stamps = sorted(f.get("upload_time_iso_8601") for f in files
                                if isinstance(f, dict) and f.get("upload_time_iso_8601"))
                out.update(version_exists=True, version_published_at=_second(stamps[0]) if stamps else None,
                           yanked=bool(files) and all(bool(f.get("yanked")) for f in files))
        else:
            out["version_exists"] = False
    out["as_of"] = as_of
    out["weekly_downloads"] = None
    out["lookalike"] = {"checked": False, "why": "PyPI publishes no download counts to compare names by"}
    out["sources"] = asked
    return out, (out.get("version") if out.get("version_exists") else version)


# ------------------------------------------------------------------ the verdict


def _judge(out, advisories):
    t = THRESHOLDS
    reasons = []

    def say(code, text):
        reasons.append({"code": code, "detail": text})

    name = out["package"]
    install = ("npm install " if out["ecosystem"] == "npm" else "pip install ") + name
    if advisories["malicious"]:
        say("known_malicious", "OSV lists a malicious-package record: " + ", ".join(advisories["malicious"][:5]))
    if not out["exists"]:
        say("not_in_registry", "the registry has no package of this name"
            + (" (it was unpublished)" if out.get("unpublished") else ""))
        nearby = out.get("existing_names_nearby") or []
        hint = (" Existing names it resembles: " + ", ".join(row["name"] for row in nearby[:3]) + ".") if nearby else ""
        verdict = "malicious" if advisories["malicious"] else "not_found"
        return verdict, reasons, ("Do not run `" + install + "`: nothing is published under this name, and a name "
                                  "that does not exist can be registered by anyone." + hint)
    if out.get("security_placeholder"):
        say("security_placeholder", "npm replaced this package with a security placeholder")
    if advisories["malicious"] or out.get("security_placeholder"):
        return "malicious", reasons, "Do not install it. If it is already installed, remove it and rotate what it could read."
    if out.get("version_exists") is False:
        say("version_not_in_registry", "the package exists, but not version " + str(out.get("version"))
            + ("; the latest is " + str(out["latest"]) if out.get("latest") else ""))
        return "version_not_found", reasons, "Check the version: the registry does not serve this one."
    age = _age(out.get("created_at"), out.get("as_of"))
    version_age = _age(out.get("version_published_at"), out.get("as_of"))
    out["age_days"], out["version_age_days"] = age, version_age
    downloads = out.get("weekly_downloads")
    resembles = (out.get("lookalike") or {}).get("resembles") or []
    if resembles:
        top = resembles[0]
        say("resembles_popular_package", name + " is one edit from " + top["name"] + " (" + str(top["weekly_downloads"])
            + " downloads last week against " + str(downloads or 0) + ")")
    if age is not None and age < t["new_package_days"]:
        unused = (isinstance(downloads, int) and downloads < t["new_package_weekly_downloads"]) if out["ecosystem"] == "npm" \
            else (out.get("versions") or 0) <= t["new_package_versions"]
        if unused:
            say("new_and_unused", "created " + str(age) + " days ago"
                + (" and downloaded " + str(downloads) + " times last week" if isinstance(downloads, int)
                   else " with " + str(out.get("versions")) + " version(s)"))
    if reasons:
        target = resembles[0]["name"] if resembles else None
        return "suspicious", reasons, ("Do not install it before checking the name"
                                       + (": did you mean " + target + "?" if target else
                                          " against the project's own documentation."))
    if version_age is not None and version_age < t["fresh_version_days"]:
        say("fresh_version", "version " + str(out.get("version")) + " was published " + str(version_age) + " days ago")
    if out.get("install_scripts"):
        say("install_scripts", "runs " + ", ".join(out["install_scripts"]) + " on install")
    if out.get("deprecated"):
        say("deprecated", "the publisher deprecated this version")
    if out.get("yanked"):
        say("yanked", "the publisher yanked this version")
    if advisories["count"]:
        say("known_advisories", str(advisories["count"]) + " advisory record(s) for this version at OSV")
    if reasons:
        codes = {r["code"] for r in reasons}
        if "fresh_version" in codes:
            nxt = "Prefer the previous version until this one is a week old, or read its changes first."
        elif codes & {"known_advisories", "deprecated", "yanked"}:
            nxt = "Pick a version without these records: read the advisory ids before installing."
        else:
            nxt = "Install with scripts disabled (npm install --ignore-scripts) unless you have read them."
        return "caution", reasons, nxt
    return "ok", reasons, "Nothing in the registry's record or at OSV speaks against installing it. Pin the version."


def handle(payload):
    ecosystem, name, version = _parse(payload)
    out, checked_version = _npm(name, version) if ecosystem == "npm" else _pypi(name, version)
    advisories = _advisories(ecosystem, name, checked_version if out["exists"] else None)
    out["sources"].append(OSV)
    verdict, reasons, nxt = _judge(out, advisories)
    result = {"verdict": verdict, "next": nxt, "reasons": reasons}
    result.update(out)
    result["advisories"] = advisories
    result["thresholds"] = THRESHOLDS
    result["scope"] = ("what the registry and OSV recorded at as_of; the package's code was not downloaded or read, "
                       "and ok is not a statement that it is safe")
    return result
