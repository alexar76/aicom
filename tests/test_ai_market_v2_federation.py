"""The widget's federated calls connect only to an address that passed the check (VX-918).

Run through the routes, with DNS and the transport replaced. Two automated fixes of this file were
rejected on 2026-12-26: one went back to the name when the second answer was private, the other
raised on every ordinary address. Both passed the source scan, so these tests look at the request.
"""

from __future__ import annotations

import socket
import sys
import threading
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
for entry in (ROOT, ROOT / "aimarket-hub"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from aimarket_hub import dns_limits  # noqa: E402
from web.backend.api import ai_market_protocol_v2 as v2  # noqa: E402

PUBLIC, PUBLIC_2, PRIVATE = "93.184.216.34", "93.184.216.35", "10.0.0.5"
HUB = "hub.example.com"


@pytest.fixture
def market(monkeypatch):
    """(client, dns, sent): ``dns`` is a list of answers, the last one repeats; ``sent`` the requests made."""
    monkeypatch.setenv("AIMARKET_WIDGET_FEDERATE_SEARCH", "1")
    monkeypatch.setenv("AIMARKET_FEDERATION_HUB_URL", f"https://{HUB}")
    dns: list = [[PUBLIC]]
    sent: list[httpx.Request] = []
    real_client, real_getaddrinfo = httpx.AsyncClient, socket.getaddrinfo

    def getaddrinfo(host, port, *args, **kwargs):
        if host != HUB:
            return real_getaddrinfo(host, port, *args, **kwargs)
        answer = dns.pop(0) if len(dns) > 1 else dns[0]
        if isinstance(answer, Exception):
            raise answer
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port or 0)) for ip in answer]

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"matches": [{"id": "x"}], "success": True})

    async def nothing_local(*args, **kwargs):
        return {"matches": []}

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(v2.httpx, "AsyncClient",
                        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(v2, "discover_capabilities", nothing_local)
    monkeypatch.setattr(v2, "list_factory_capabilities", lambda *a, **k: [])
    monkeypatch.setattr(v2, "enforce_invoke_limits", lambda *a, **k: None)
    app = FastAPI()
    app.include_router(v2.router)
    return TestClient(app), dns, sent


def _search(client):
    return client.get("/v2/search", params={"intent": "weather"})


def _invoke(client, headers=None):
    return client.post("/v2/invoke", headers=headers or {}, json={
        "product_id": "prod-1", "capability_id": "cap-1", "input": {}, "source_hub": "modelmarket"})


CALLS = pytest.mark.parametrize("call,path", [(_search, "/ai-market/v2/search"), (_invoke, "/ai-market/v2/invoke")])


@CALLS
def test_the_request_goes_to_the_checked_address_under_the_hub_s_name(market, call, path):
    client, _, sent = market
    assert call(client).status_code == 200
    (request,) = sent
    assert (request.url.host, request.url.path, request.url.scheme) == (PUBLIC, path, "https")
    assert request.headers["host"] == HUB
    assert request.extensions["sni_hostname"] == HUB


def _refused(reply):
    assert reply.json()["error"] == "federation_url_unsafe"
    assert PRIVATE not in reply.text


@CALLS
@pytest.mark.parametrize("answers", [
    [[PRIVATE]],
    [[PUBLIC], [PRIVATE]],                       # turns private between the check and the connection
    [[PUBLIC], [PUBLIC_2, PRIVATE]],             # one private address among public ones
    [[PUBLIC], socket.gaierror("no such name")],
])
def test_nothing_is_sent_when_any_answer_is_private_or_missing(market, call, path, answers):
    client, dns, sent = market
    dns[:] = answers
    _refused(call(client))
    assert sent == []


@CALLS
def test_a_later_answer_is_never_asked_for(market, call, path):
    client, dns, sent = market
    dns[:] = [[PUBLIC], [PUBLIC_2], [PRIVATE]]
    assert call(client).status_code == 200
    assert [r.url.host for r in sent] == [PUBLIC_2]      # the answer that was checked last is the one used
    assert dns == [[PRIVATE]]


@CALLS
@pytest.mark.parametrize("url", ["http://127.0.0.1:8080", "http://169.254.169.254", "http://[::1]", "ftp://hub.example.com"])
def test_an_internal_or_malformed_address_is_refused(market, monkeypatch, call, path, url):
    client, _, sent = market
    monkeypatch.setenv("AIMARKET_FEDERATION_HUB_URL", url)
    _refused(call(client))
    assert sent == []


@CALLS
def test_without_the_guard_the_call_is_refused(market, monkeypatch, call, path):
    client, _, sent = market
    monkeypatch.setitem(sys.modules, "aimarket_hub.outbound_http", None)
    _refused(call(client))
    assert sent == []


def test_busy_dns_is_not_reported_as_a_bad_address(market, monkeypatch):
    client, _, sent = market
    monkeypatch.setattr(dns_limits, "_slots", threading.BoundedSemaphore(1))
    assert dns_limits._slots.acquire(blocking=False)
    reply = _invoke(client)
    assert (reply.status_code, reply.json()["error"]) == (502, "federation_unreachable")
    assert "error" not in _search(client).json()         # search falls back to the factory's own answer
    assert sent == []


def test_a_port_and_a_path_of_the_hub_survive(market, monkeypatch):
    client, _, sent = market
    monkeypatch.setenv("AIMARKET_FEDERATION_HUB_URL", f"https://{HUB}:8443/hub/")
    _search(client)
    assert (sent[0].url.port, sent[0].url.path, sent[0].headers["host"]) == (
        8443, "/hub/ai-market/v2/search", f"{HUB}:8443")


def test_the_caller_s_headers_still_reach_the_hub_and_cannot_change_its_name(market):
    client, _, sent = market
    _invoke(client, {"X-Payment-Channel": "ch-1", "X-AIMarket-Sandbox-Visitor": "v-1", "Host": "evil.example"})
    headers = sent[0].headers
    assert (headers["x-payment-channel"], headers["x-aimarket-sandbox-visitor"], headers["host"]) == ("ch-1", "v-1", HUB)


def test_a_search_without_a_budget_does_not_send_an_empty_one(market):
    # The hub answers 422 to `budget=`, so until 2026-12-26 every search without a budget came back empty.
    client, _, sent = market
    assert _search(client).json()["catalog"] == "federated"
    client.get("/v2/search", params={"intent": "weather", "budget": 0.5})
    assert "budget" not in sent[0].url.params and sent[1].url.params["budget"] == "0.5"
