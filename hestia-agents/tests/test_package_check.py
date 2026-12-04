"""package.check@v1 against what npm, PyPI and OSV answered on 2026-12-03 (package_check_vectors.json,
recorded with scripts/record_fetches.py), replayed with no network.

The cases: left-pad (deprecated), minimist 1.2.5 (an advisory), loadsh (one swap from lodash),
reqeusts (no such npm package), react and @modelcontextprotocol/sdk (histories too large for one
reply), flatmap-stream (npm's security placeholder and an OSV MAL- record), requests and requests
2.19.0 on PyPI, a PyPI name that does not exist, boto3 (a history too large for one reply, a
release a day old) and a left-pad version that was never published.
"""
# ruff: noqa: E501 — recorded values

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from replay import load

from hestia_agents.manifests import AGENTS

V = json.loads((Path(__file__).parent / "package_check_vectors.json").read_text(encoding="utf-8"))
HOSTS = set(AGENTS["package-check"]["egress_hosts"])


def fetched(case):
    out = dict(V[V[case]["shares"]]["fetched"]) if "shares" in V[case] else {}
    out.update(V[case]["fetched"])
    return out


def run(case, payload=None, tamper=None):
    handle, asked, _ = load("package-check", fetched(case), tamper=tamper)
    return handle(payload or V[case]["payload"]), asked


def codes(out):
    return [r["code"] for r in out["reasons"]]


@pytest.mark.parametrize("case", sorted(V))
def test_every_case_stays_inside_the_hearths_limits_and_its_declared_hosts(case):
    out, asked = run(case)
    assert len(asked) <= 6
    assert {urlsplit(u).hostname for u in asked} <= HOSTS
    assert out["sources"][-1] == "https://api.osv.dev/v1/querybatch"
    assert out["thresholds"]["fresh_version_days"] == 7 and "not a statement that it is safe" in out["scope"]
    again, _ = run(case)
    assert again == out, "the same replies give the same answer"


def test_a_deprecated_package_is_caution_with_its_dates_and_downloads():
    out, _ = run("leftpad")
    assert out["verdict"] == "caution" and codes(out) == ["deprecated"]
    assert out["deprecated"] == "use String.prototype.padStart()"
    assert out["ecosystem"] == "npm" and out["version"] == out["latest"] == "1.3.0"
    assert out["created_at"] == "2014-03-14T09:09:20Z" and out["age_days"] > 4600
    assert out["as_of"].startswith("2026-12-03T") and out["weekly_downloads"] > 1_000_000
    assert out["lookalike"]["checked"] and out["lookalike"]["resembles"] == []
    assert out["install_scripts"] == [] and out["advisories"]["count"] == 0


def test_a_version_with_an_advisory_is_caution_and_names_it():
    out, _ = run("minimist_old")
    assert out["verdict"] == "caution" and "known_advisories" in codes(out)
    assert "GHSA-xvch-5gv4-984h" in out["advisories"]["ids"] and out["advisories"]["for_version"] == "1.2.5"
    assert "advisory ids" in out["next"]


def test_one_swap_from_a_package_with_far_more_downloads_is_suspicious():
    out, _ = run("loadsh")
    assert out["verdict"] == "suspicious" and codes(out) == ["resembles_popular_package"]
    top = out["lookalike"]["resembles"][0]
    assert top["name"] == "lodash" and top["difference"] == "two characters swapped"
    assert top["weekly_downloads"] >= 100 * out["weekly_downloads"]
    assert out["next"].endswith("did you mean lodash?")


def test_a_name_nobody_published_is_not_found_with_the_names_it_resembles():
    out, _ = run("invented")
    assert out["verdict"] == "not_found" and out["exists"] is False and codes(out) == ["not_in_registry"]
    assert out["existing_names_nearby"][0]["name"] == "requests"
    assert "can be registered by anyone" in out["next"] and "requests" in out["next"]
    assert out["advisories"]["for_version"] is None, "OSV is asked about the name, any version"


def test_a_history_too_large_for_one_reply_is_read_from_the_version_and_the_search():
    out, asked = run("react_large")
    assert out["verdict"] == "ok" and out["history"].startswith("too large")
    assert out["version"] == out["latest"] and out["version_published_at"]
    assert out["created_at"] is None and out["age_days"] is None
    assert asked[0] == "https://registry.npmjs.org/react" and asked[1] == "https://registry.npmjs.org/react/latest"


def test_a_scoped_package_is_not_compared_by_name_and_shows_its_attestation():
    out, _ = run("scoped")
    assert out["verdict"] == "ok" and out["lookalike"]["checked"] is False
    assert "scope names the publisher" in out["lookalike"]["why"]
    assert out["provenance_listed"] is True and out["weekly_downloads"] > 1_000_000


def test_a_known_malicious_package_is_malicious():
    out, _ = run("flatmap")
    assert out["verdict"] == "malicious"
    assert codes(out) == ["known_malicious", "security_placeholder"]
    assert out["advisories"]["malicious"] == ["MAL-2025-20690"]
    assert "rotate" in out["next"]


def test_pypi_has_no_download_counts_so_no_lookalike_check():
    out, _ = run("requests")
    assert out["verdict"] == "ok" and out["ecosystem"] == "pypi" and out["weekly_downloads"] is None
    assert out["lookalike"] == {"checked": False, "why": "PyPI publishes no download counts to compare names by"}
    assert out["repository_listed"] is True and out["versions"] > 100 and out["yanked"] is False


def test_an_old_pypi_release_with_advisories_and_the_pip_spelling():
    out, _ = run("requests_old")
    assert V["requests_old"]["payload"]["package"] == "requests==2.19.0"
    assert out["version"] == "2.19.0" and out["verdict"] == "caution" and "known_advisories" in codes(out)
    assert "GHSA-x84v-xcm2-53pg" in out["advisories"]["ids"]


def test_a_pypi_name_that_does_not_exist():
    out, _ = run("pypi_missing")
    assert out["verdict"] == "not_found" and "pip install reqeusts-toolbelt-pro" in out["next"]


def test_a_large_pypi_history_is_read_from_the_release_feed_and_a_day_old_release_is_caution():
    out, asked = run("boto3_large")
    assert asked[1] == "https://pypi.org/rss/project/boto3/releases.xml"
    assert out["verdict"] == "caution" and codes(out) == ["fresh_version"]
    assert out["version_age_days"] < 7 and "a week old" in out["next"]


def test_a_version_that_was_never_published():
    out, _ = run("badversion")
    assert out["verdict"] == "version_not_found" and "the latest is 1.3.0" in out["reasons"][0]["detail"]


def test_osv_not_answering_is_said_and_the_registry_still_decides():
    def down(url, raw):
        return {"status": 503, "headers": {}, "text": "unavailable"} if "osv.dev" in url else raw

    out, _ = run("leftpad", tamper=down)
    assert out["advisories"]["problem"] == "OSV answered HTTP 503" and out["advisories"]["count"] is None
    assert out["verdict"] == "caution"


def test_a_registry_error_is_an_error_not_an_answer():
    def broken(url, raw):
        return {"status": 500, "headers": {}, "text": "oops"} if url == "https://registry.npmjs.org/left-pad" else raw

    with pytest.raises(RuntimeError, match="npm registry answered HTTP 500"):
        run("leftpad", tamper=broken)


@pytest.mark.parametrize("payload,message", [
    ({}, "package is required"),
    ({"package": "left-pad"}, "say which registry"),
    ({"package": "npm:left pad"}, "not an npm package name"),
    ({"package": "pypi:../etc"}, "not a PyPI project name"),
    ({"package": "npm:left-pad", "ecosystem": "pypi"}, "package says npm"),
    ({"package": "npm:left-pad", "version": "^1.3.0"}, "one exact version"),
    ("left-pad", "send an object"),
])
def test_input_that_names_no_single_package_is_refused(payload, message):
    handle, asked, _ = load("package-check", {})
    with pytest.raises(ValueError, match=message):
        handle(payload)
    assert asked == []


def test_spellings_of_one_package():
    _, _, ns = load("package-check", {})
    parse = ns["_parse"]
    assert parse({"package": "npm:left-pad@1.3.0"}) == ("npm", "left-pad", "1.3.0")
    assert parse({"package": "@scope/pkg@2.0.0", "ecosystem": "npm"}) == ("npm", "@scope/pkg", "2.0.0")
    assert parse({"package": "@scope/pkg", "ecosystem": "NPM"}) == ("npm", "@scope/pkg", None)
    assert parse({"package": "PyPI:Zope.Interface==6.0"}) == ("pypi", "zope-interface", "6.0")
    assert parse({"package": "pip:requests", "version": "latest"}) == ("pypi", "requests", None)


def test_names_one_edit_away_come_likeliest_first_and_fit_one_bulk_request():
    _, _, ns = load("package-check", {})
    names = [c for c, _ in ns["_candidates"]("loadsh")]
    assert "lodash" in names and len(names) <= ns["MAX_CANDIDATES"] and "loadsh" not in names
    assert names.index("lodash") < 20
    assert ns["_candidates"]("@scope/x") == [] and ns["_candidates"]("abc") == []
    assert "express" in [c for c, _ in ns["_candidates"]("expresss")]
    assert "react" in [c for c, _ in ns["_candidates"]("react-js")]
