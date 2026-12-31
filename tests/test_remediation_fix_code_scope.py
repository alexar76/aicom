"""Code findings (MOMUS's `code` target) reach the fixer as `code:<area>` with one file to patch.

The fixer never takes a path from a ticket — except this one path, and only from the part MOMUS signed (the Blame
summary carries the finding title `<path>: <rule> in <function>`), only inside the ticket's own area, only for an
area the host enabled, and never past the denylist."""

from __future__ import annotations

import json

import pytest

from web.backend.services import remediation_fix as rf


def ticket(component="code:ai-service-mesh", path="ai-service-mesh/backend/ai_service_mesh/security.py",
           rule="VX-FWD-HEADER-TRUST", function="client_ip"):
    return {"finding_id": "mom-c1", "component": component,
            "blame": {"finding_id": "mom-c1", "component": component,
                      "summary": f"{path}: {rule} in {function} — auto remediation"},
            "evidence": {"reference_artifacts": ["skopos/skopos/app_auth.py"]}}  # unsigned: never used


@pytest.fixture(autouse=True)
def areas(monkeypatch):
    monkeypatch.setenv(rf.CODE_AREAS_ENV, "ai-service-mesh,web")


def test_the_signed_title_names_the_one_file():
    assert rf.code_scope(ticket()) == ["ai-service-mesh/backend/ai_service_mesh/security.py"]


@pytest.mark.parametrize("bad", [
    ticket(component="code:metis"),                                        # area not enabled here
    ticket(path="web/backend/x.py"),                                       # file outside the ticket's area
    ticket(path="ai-service-mesh/../skopos/skopos/app_auth.py"),           # escape
    ticket(component="oracles"),                                           # not a code component
    {**ticket(), "blame": {"summary": "free-form text"}},                  # no title to read
])
def test_anything_else_gets_no_scope(bad):
    assert rf.code_scope(bad) == []


def test_the_denylist_still_wins(monkeypatch):
    monkeypatch.setenv(rf.CODE_AREAS_ENV, "momus,skopos")
    assert rf.code_scope(ticket(component="code:momus", path="momus/momus/app.py")) == []
    assert rf.code_scope(ticket(component="code:skopos", path="skopos/skopos/remediation/a2a_ingress.py")) == []


def test_check_ticket_admits_an_enabled_code_component(monkeypatch):
    monkeypatch.setattr(rf, "verify_blame", lambda blame, key: (True, "test"))
    assert rf.check_ticket(ticket()) == ("code:ai-service-mesh", "mom-c1")
    with pytest.raises(rf.FixRefused):
        rf.check_ticket(ticket(component="code:metis"))


def test_read_scope_reads_only_that_file(tmp_path, monkeypatch):
    f = tmp_path / "ai-service-mesh" / "backend" / "ai_service_mesh" / "security.py"
    f.parent.mkdir(parents=True)
    f.write_text("def client_ip(request):\n    return request.client.host\n")
    (tmp_path / "ai-service-mesh" / "other.py").write_text("x = 1\n")
    monkeypatch.setenv("AIFACTORY_APP_ROOT", str(tmp_path))
    monkeypatch.setattr(rf, "_audit_once", lambda: None)
    assert list(rf._read_scope("code:ai-service-mesh", ticket())) == [
        "ai-service-mesh/backend/ai_service_mesh/security.py"]


def test_code_findings_read_the_code_root_not_the_service_tree(tmp_path, monkeypatch):
    stale, fresh = tmp_path / "stale", tmp_path / "fresh"
    for root, text in ((stale, "OLD\n"), (fresh, "NEW\n")):
        f = root / "ai-service-mesh" / "backend" / "ai_service_mesh" / "security.py"
        f.parent.mkdir(parents=True)
        f.write_text(text)
    monkeypatch.setenv("AIFACTORY_APP_ROOT", str(stale))
    monkeypatch.setenv(rf.CODE_ROOT_ENV, str(fresh))
    monkeypatch.setattr(rf, "_audit_once", lambda: None)
    got = rf._read_scope("code:ai-service-mesh", ticket())
    assert list(got.values()) == ["NEW\n"]


def test_a_patch_that_only_silences_the_check_is_refused():
    before = {"web/x.py": "def f(url):\n    check(url)\n    return client.post(url)\n"}
    gamed = {"web/x.py": "def f(url):\n    check(url)\n    # vx-ok: connect to the address that was checked\n"
                         "    return client.post(url)\n"}
    assert "vx-ok" in rf.added_silencing_marks(before, gamed)
    assert "nosemgrep" in rf.added_silencing_marks(before, {"web/x.py": before["web/x.py"] + "x = 1  # nosemgrep\n"})
    kept = {"web/x.py": "# vx-ok: reviewed by a person in 2026-10\n" + before["web/x.py"]}
    assert rf.added_silencing_marks(kept, {"web/x.py": kept["web/x.py"] + "y = 2\n"}) == ""   # existing mark, kept


# --- guides and the rule self-check (2026-11-16: 3 of 5 verified branches were wrong) -----------------------------

from pathlib import Path  # noqa: E402

from web.backend.services import remediation_code_guides as guides  # noqa: E402
from web.backend.services.remediation_patch_checks import dropped_call_parts, new_stdlib_mistakes  # noqa: E402

REPO = str(Path(__file__).resolve().parents[1])
WEB = "web/backend/api/ai_market_protocol_v2.py"
SEARCH = ticket(component="code:web", path=WEB, rule="VX-918-CHECK-THEN-CONNECT", function="search_v2")

BEFORE = '''
async def search_v2(intent):
    fed_url = _federation_hub_url()
    if not _federation_url_is_safe(fed_url):
        return {}
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{fed_url}/ai-market/v2/search")
'''
SECOND_LOOKUP = '''
def _resolve_pinned_host(url):
    parsed = urlparse(url)
    infos = socket.getaddrinfo(parsed.hostname or "", 443, type=socket.SOCK_STREAM)
    if not infos:
        raise ValueError("no answer")
    return parsed.scheme, infos[0][4][0], 443

async def search_v2(intent):
    fed_url = _federation_hub_url()
    if not _federation_url_is_safe(fed_url):
        return {}
    scheme, pinned_ip, port = _resolve_pinned_host(fed_url)
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{scheme}://{pinned_ip}:{port}/ai-market/v2/search")
'''
PINNED = '''
async def search_v2(intent):
    fed_url = _federation_hub_url()
    if not _federation_url_is_safe(fed_url):
        return {}
    target, pin_headers, extensions = pin_target(fed_url + "/ai-market/v2/search")
    async with httpx.AsyncClient() as client:
        r = await client.get(target, headers=pin_headers, extensions=extensions)
'''


def test_the_rule_is_read_from_the_signed_summary_only():
    assert guides.rule_and_function(SEARCH) == ("VX-918-CHECK-THEN-CONNECT", "search_v2")
    assert guides.rule_and_function({**SEARCH, "blame": {}, "title": "x.py: VX-306-OPEN-WITHOUT-KEY in f"}) == ("", "")


def test_the_guide_shows_this_repo_s_own_fix_and_what_not_to_do():
    block = guides.guide_block(SEARCH, REPO, rf.read_is_denied, rf.redact_secrets)
    assert "def pin_target(" in block and "def _validated_ips(" in block and "sni_hostname" in block
    assert "def safe_get(" not in block                 # functions, not whole files
    assert "getaddrinfo (or a helper) again" in block and "vx-ok" in block
    assert guides.guide_block(ticket(rule="VX-NOPE"), REPO) == ""


def test_every_guide_reference_exists_in_the_checkout():
    for rule, guide in guides.GUIDES.items():
        for rel, names in [*guide["references"], *(h[:2] for h in guide.get("helpers", {}).values())]:
            text = (Path(REPO) / rel).read_text(encoding="utf-8")
            for name in names:
                assert f"def {name}(" in text, (rule, rel, name)


def test_a_rewrite_that_still_matches_the_rule_is_caught_before_a_push():
    left = guides.still_matches(SEARCH, {WEB: BEFORE}, {WEB: SECOND_LOOKUP}, REPO)
    assert "VX-918-CHECK-THEN-CONNECT in search_v2" in left and "second lookup" in left
    assert guides.still_matches(SEARCH, {WEB: BEFORE}, {WEB: PINNED}, REPO) == ""
    marked = BEFORE.replace("        r = await", "        # vx-ok: pinned\n        r = await")
    assert guides.still_matches(SEARCH, {WEB: BEFORE}, {WEB: marked}, REPO)   # a new mark does not count


#: The helpers of the two November branches a person had to reject on 2026-12-26, cut to what was wrong.
FAIL_OPEN = """
def _pin_federation_target(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return url, {}, {}
    addrs = [i[4][0] for i in infos]
    if any(_is_non_public(a) for a in addrs):
        return url, {}, {}
    return urlunsplit((parts.scheme, addrs[0], parts.path, parts.query, "")), {"Host": host}, {"sni_hostname": host}
""" + PINNED.replace("pin_target(", "_pin_federation_target(")
CRASHES = "from urllib.parse import urlsplit, urlunsplit\n" + FAIL_OPEN.replace(
    "return url, {}, {}", "raise ValueError('refused')").replace(
    'parts.path, parts.query, ""', "parts.path, parts.params, parts.query, parts.fragment")


def test_a_rewrite_that_opens_a_new_finding_is_refused():
    left = guides.still_matches(SEARCH, {WEB: BEFORE}, {WEB: FAIL_OPEN}, REPO)
    assert "adds a new finding" in left and "VX-918-UNPINNED-RETURN in _pin_federation_target" in left
    assert guides.still_matches(SEARCH, {WEB: FAIL_OPEN}, {WEB: FAIL_OPEN + "\n"}, REPO) == ""   # there before


def test_a_rewrite_that_would_fail_on_its_first_call_is_refused():
    assert guides.still_matches(SEARCH, {WEB: BEFORE}, {WEB: CRASHES}, REPO) == ""      # no rule sees it
    said = new_stdlib_mistakes({WEB: BEFORE}, {WEB: CRASHES})
    assert "SplitResult has no 'params'" in said and "urlunsplit() takes 5 parts, not 6" in said


@pytest.mark.parametrize("code,said", [
    ("import socket\nsocket.getaddrinf('x', 1)\n", "'socket' has no 'getaddrinf'"),
    ("from ipaddress import ip_adress\n", "'ipaddress' has no 'ip_adress'"),
    ("from urllib.parse import urlparse\ndef f(u):\n    p = urlparse(u)\n    return p.host\n", "ParseResult has no 'host'"),
    ("import urllib.parse as up\ndef f(u):\n    return up.urlsplit(u).params\n", "SplitResult has no 'params'"),
    ("import urllib.parse\ndef f(u):\n    p = urllib.parse.urlparse(u)\n    return p.params, p.hostname\n", ""),
    ("import os, xml.etree\nos.path.join('a')\nxml.etree.ElementTree\n", ""),
    ("import socket\ndef f(socket):\n    return socket.anything\n", ""),            # the parameter, not the module
    ("from urllib.parse import urlsplit\ndef f(u, p):\n    p = p or urlsplit(u)\n    return p.params\n", ""),
    ("import httpx\nhttpx.nothing_known_about_it\n", ""),
])
def test_standard_library_names_are_checked_without_running_the_patch(code, said):
    got = new_stdlib_mistakes({WEB: ""}, {WEB: code})
    assert (said in got) if said else got == ""
    assert new_stdlib_mistakes({WEB: code}, {WEB: code + "\n"}) == ""                  # not the patch's doing


def test_our_own_services_pass_the_standard_library_check():
    for root in ("web/backend/services", "core", "scripts"):
        for path in (Path(REPO) / root).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            assert new_stdlib_mistakes({}, {str(path): text}) == "", path


CALL = '''
HUB = "/hub/v1"
async def invoke(url, visitor=Header(alias="X-AIMarket-Sandbox-Visitor")):
    """/ai-market/v2/invoke is the hub's route."""
    headers = {"X-AIMarket-Sandbox-Visitor": visitor}
    return await client.post(f"{url}/ai-market/v2/invoke", headers=headers)
'''


@pytest.mark.parametrize("old,new,said", [
    ('f"{url}/ai-market/v2/invoke"', "url", "'/ai-market/v2/invoke' is gone from invoke"),     # deepseek-v4-pro
    ('{"X-AIMarket-Sandbox-Visitor"', '{"X-Sandbox-Visitor"', "'X-AIMarket-Sandbox-Visitor' is gone"),   # qwen4-max
    ('client.post(f"{url}/ai-market/v2/invoke"', 'client.post(await pin(url + "/ai-market/v2/invoke")', ""),
    ('HUB = "/hub/v1"', 'HUB = "/hub/v1"\nVISITOR = "X-AIMarket-Sandbox-Visitor"', ""),
])
def test_a_pinning_patch_keeps_what_the_request_says(old, new, said):
    # 2026-12-26: two safe patches that broke the call, from the two models tried in place of minimax-m3
    got = dropped_call_parts({WEB: CALL}, {WEB: CALL.replace(old, new)})
    assert (said in got) if said else got == ""


def test_a_name_that_moved_to_a_constant_or_a_helper_is_not_lost():
    moved = CALL.replace('{"X-AIMarket-Sandbox-Visitor": visitor}', "{VISITOR: visitor}").replace(
        'HUB = "/hub/v1"', 'HUB = "/hub/v1"\nVISITOR = "X-AIMarket-Sandbox-Visitor"')
    helper = CALL.replace('f"{url}/ai-market/v2/invoke"', "route(url)") + \
        '\ndef route(url):\n    return url + "/ai-market/v2/invoke"\n'
    assert dropped_call_parts({WEB: CALL}, {WEB: moved}) == "" == dropped_call_parts({WEB: CALL}, {WEB: helper})


def test_a_file_that_imports_the_package_with_the_fix_is_told_to_call_it():
    uses_hub = "from aimarket_hub.crawler import _url_is_safe\n" + BEFORE
    block = guides.guide_block(SEARCH, REPO, rf.read_is_denied, rf.redact_secrets, files={WEB: uses_hub})
    assert "def prepare_safe_request_async(" in block and "Do not write your own copy" in block
    assert "def _validated_ips(" not in block                                          # one way, not three
    plain = guides.guide_block(SEARCH, REPO, rf.read_is_denied, rf.redact_secrets, files={WEB: BEFORE})
    assert "def _validated_ips(" in plain and "prepare_safe_request_async" not in plain
    for text in (block, plain):
        assert "except OSError: return url" in text.replace("\n", " ")


def test_the_prompt_for_a_code_finding_carries_the_guide():
    prompt = rf.build_prompt(SEARCH, {WEB: BEFORE}, guide=guides.guide_block(SEARCH, REPO))
    assert "HOW THIS CLASS OF BUG IS FIXED IN THIS REPOSITORY" in prompt and prompt.index("RULES") < prompt.index(
        "HOW THIS CLASS") < prompt.index("OUTPUT")


# ── "already right", where the source itself is what was scanned ─────────────
def _says_already_right(source, quote):
    reply = json.dumps({"summary": "the address is pinned", "files": {},
                        "already_correct": {"file": WEB, "quote": quote}})
    with pytest.raises(rf.FixRefused) as err:
        rf.refuse_if_already_correct(reply, SEARCH, {WEB: source})
    return err.value


def test_the_rule_itself_answers_whether_a_code_finding_is_gone(monkeypatch):
    monkeypatch.setattr(rf, "code_root", lambda: REPO)
    wrong = _says_already_right(BEFORE, "    if not _federation_url_is_safe(fed_url):")
    assert wrong.code == "" and "the finding is still there" in wrong.reason
    right = _says_already_right(PINNED, '    target, pin_headers, extensions = pin_target(fed_url + "/ai-market/v2/search")')
    assert right.code == rf.ALREADY_CORRECT and "does not match the file any more" in right.reason


def test_a_rule_that_could_not_run_is_not_reported_as_an_answer(monkeypatch, tmp_path):
    monkeypatch.setattr(rf, "code_root", lambda: str(tmp_path))
    said = _says_already_right(BEFORE, "    if not _federation_url_is_safe(fed_url):")
    assert "MOMUS has not checked it" in said.reason
