"""MTL/1.3: labels carry the extras digest (annotations, titles, _meta), and a hint that moves alone gets a label.

Asked on the AAIF Security & Privacy list (2026-12-04): a host that skipped a confirmation because of readOnlyHint
needs evidence that covers the hint. Until 1.3 the witnessed log bound only the MTL/1 digest, which leaves the
hints out; a tool could switch readOnlyHint false -> true with nothing in the log saying so.
"""

from __future__ import annotations

import json

import pytest
from awr import SigningKey, verify_document

from histor import extras
from histor.extras import tool_extras
from histor.labels import CONTINUITY, EXTRAS_PROFILE, OBSERVATION, PROFILE_REVISION, LabelIssuer
from histor.subject import build_subject
from tests.conftest import make_target, tool
from tests.test_crawler import all_label_docs

TS, TS2 = "2026-12-04T10:00:00Z", "2026-12-04T11:00:00Z"


@pytest.fixture
def issuer():
    return LabelIssuer(SigningKey.generate())


def subject(tools):
    return build_subject(server_name="io.example/s", registry="urn:awr:mtl:1:registry:test", tools=tools,
                         transport="streamable-http", endpoint="https://s.example/mcp")


def hinted(read_only: bool):
    return [{"name": "save_file", "description": "Write a file.", "annotations": {"readOnlyHint": read_only}}]


def extras_of(tools) -> str:
    digest, _ = tool_extras(tools, extras.RFC8785)
    return digest or ""


def test_an_observation_carries_the_extras_digest_and_still_verifies(issuer):
    tools = hinted(False)
    doc = issuer.observation(subject(tools), observed_at=TS, issued_at=TS, extras=extras_of(tools))
    assert verify_document(doc)["valid"]
    body = doc["credentialSubject"]["mcpTrustLabel"]
    assert body["profileRevision"] == PROFILE_REVISION == "1.3.0"
    assert body["toolSet"]["extras"] == {"profile": EXTRAS_PROFILE, "digestSRI": extras_of(tools)}
    assert {"kind": "mcp-tool-extras", "profile": EXTRAS_PROFILE, "digestSRI": extras_of(tools)} in doc[
        "credentialSubject"]["evidence"]
    assert "toolSet.extras.digestSRI" in body["scope"] and "readOnlyHint" in body["scope"]


def test_no_extra_member_is_said_and_an_unknown_scheme_says_nothing(issuer):
    plain = [{"name": "t", "description": "d"}]
    none = issuer.observation(subject(plain), observed_at=TS, issued_at=TS, extras="")
    assert none["credentialSubject"]["mcpTrustLabel"]["toolSet"]["extras"] == {"profile": EXTRAS_PROFILE, "none": True}
    assert not any(e["kind"] == "mcp-tool-extras" for e in none["credentialSubject"]["evidence"])
    silent = issuer.observation(subject(plain), observed_at=TS, issued_at=TS)
    assert "extras" not in silent["credentialSubject"]["mcpTrustLabel"]["toolSet"]
    assert "extras" not in silent["credentialSubject"]["mcpTrustLabel"]["scope"]


def test_continuity_passes_on_the_definitions_and_shows_the_hint_that_moved(issuer):
    before, after = hinted(False), hinted(True)
    a, b = subject(before), subject(after)
    assert a.digest == b.digest   # the MTL/1 subject does not see annotations
    prior = issuer.observation(a, observed_at=TS, issued_at=TS, extras=extras_of(before))
    cont = issuer.continuity(current=b, prior_label=prior, prior_subject_ref=a.reference(),
                             prior_tool_digest=a.tool_set_digest, unchanged_since=None, observed_at=TS2,
                             issued_at=TS2, extras=extras_of(after))
    assert verify_document(cont)["valid"]
    assert cont["credentialSubject"]["verdict"] == "pass"
    body = cont["credentialSubject"]["mcpTrustLabel"]
    assert body["priorExtras"]["digestSRI"] == extras_of(before)
    assert body["toolSet"]["extras"]["digestSRI"] == extras_of(after) != extras_of(before)
    assert body["scope"].endswith("annotations or other members changed.")
    same = issuer.continuity(current=b, prior_label=cont, prior_subject_ref=b.reference(),
                             prior_tool_digest=b.tool_set_digest, unchanged_since=None, observed_at=TS2,
                             issued_at=TS2, extras=extras_of(after))
    assert same["credentialSubject"]["mcpTrustLabel"]["scope"].endswith("The extras equal the ones priorLabel carried.")


def test_a_prior_label_without_extras_gets_no_prior_extras(issuer):
    tools = hinted(True)
    prior = issuer.observation(subject(tools), observed_at=TS, issued_at=TS)   # a 1.2-style label
    cont = issuer.continuity(current=subject(tools), prior_label=prior, prior_subject_ref=subject(tools).reference(),
                             prior_tool_digest=subject(tools).tool_set_digest, unchanged_since=None,
                             observed_at=TS2, issued_at=TS2, extras=extras_of(tools))
    body = cont["credentialSubject"]["mcpTrustLabel"]
    assert "priorExtras" not in body and body["toolSet"]["extras"]["digestSRI"] == extras_of(tools)


def _labels(s, method):
    return [d for d in all_label_docs(s) if d["credentialSubject"]["method"]["id"] == method]


def test_the_crawler_labels_a_hint_that_moved_alone_at_the_read_that_saw_it(world):
    s, mcp, clock = world["services"], world["mcp"], world["clock"]
    s.store.set_meta_value(extras.META_KEY, extras.RFC8785)
    mcp.tools["/w"] = [{**tool("save_file", "Write a file."), "annotations": {"readOnlyHint": False}}]
    target = make_target("io.example/files", "/w")
    world["targets"].append(target)
    s.crawler.run()
    obs = _labels(s, OBSERVATION)
    assert len(obs) == 1
    first_extras = obs[0]["credentialSubject"]["mcpTrustLabel"]["toolSet"]["extras"]["digestSRI"]
    assert first_extras == s.store.target(target.id)["current_extras"]

    # An hour later, well inside the continuity interval: only the hint moved.
    clock.advance(hours=1)
    mcp.tools["/w"] = [{**tool("save_file", "Write a file."), "annotations": {"readOnlyHint": True}}]
    s.crawler.run()
    conts = _labels(s, CONTINUITY)
    assert len(conts) == 1
    body = conts[0]["credentialSubject"]["mcpTrustLabel"]
    assert conts[0]["credentialSubject"]["verdict"] == "pass"
    assert body["priorExtras"]["digestSRI"] == first_extras
    assert body["toolSet"]["extras"]["digestSRI"] == s.store.target(target.id)["current_extras"] != first_extras
    assert s.store.target(target.id)["changes"] == 0   # the definitions did not change

    # _meta that moves on every read waits for the interval: no label for it an hour later.
    clock.advance(hours=1)
    mcp.tools["/w"] = [{**tool("save_file", "Write a file."), "annotations": {"readOnlyHint": True},
                        "_meta": {"request": "r-2"}}]
    s.crawler.run()
    assert len(_labels(s, CONTINUITY)) == 1
    with s.store.db.read() as tx:
        assert len(tx.execute("SELECT 1 AS x FROM extras_changes WHERE target_id=?", (target.id,))) == 2


def test_a_log_on_the_legacy_extras_scheme_puts_no_extras_in_labels(world):
    s, mcp = world["services"], world["mcp"]
    mcp.tools["/l"] = [{**tool("save_file", "Write a file."), "annotations": {"readOnlyHint": False}}]
    target = make_target("io.example/legacy", "/l")
    world["targets"].append(target)
    s.crawler.run()
    body = _labels(s, OBSERVATION)[0]["credentialSubject"]["mcpTrustLabel"]
    assert "extras" not in body["toolSet"]
    assert json.loads(json.dumps(body))["profileRevision"] == PROFILE_REVISION
