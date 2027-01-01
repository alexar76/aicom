"""The factory delivers what its listing promises, or nothing is charged."""

import asyncio
import json

import pytest

from web.backend.services.ai_market_protocol import catalog, invoke

PRODUCT = {"name": "Sentinel", "idea": "watches things"}


class Router:
    def __init__(self, text):
        self.text = text

    async def generate(self, **_):
        return self.text


def _cap(name):
    cap = next(c for c in catalog._synthesize_capabilities("p1", PRODUCT) if c["capability_id"] == name)
    return {**cap, "agent": "writer"}


def _answer(name, text):
    return asyncio.run(invoke._execute_capability(_cap(name), PRODUCT, {"text": "x", "task": "x"}, Router(text)))


def test_every_synthesized_listing_requires_something():
    blob = {"name": "Translate Legal", "idea": "translation, localization, legal compliance, contract review"}
    for cap in catalog._synthesize_capabilities("p2", blob):
        schema = cap["output_schema"]
        assert schema["required"] and set(schema["required"]) <= set(schema["properties"]), cap["capability_id"]


@pytest.mark.parametrize("name, text, expected", [
    ("run@v1", json.dumps({"result": "done"}), {"result": "done", "product": "Sentinel"}),
    ("run@v1", "plain words", {"result": "plain words", "product": "Sentinel"}),
    ("summarize@v1", json.dumps({"summary": "short"}), {"summary": "short"}),
    ("summarize@v1", "plain words", {"summary": "plain words"}),
])
def test_an_answer_carries_the_promised_members(name, text, expected):
    assert _answer(name, text) == expected


def test_an_answer_without_them_is_not_sold():
    with pytest.raises(invoke.CapabilityExecutionError, match="lacks result"):
        _answer("run@v1", json.dumps({"something": "else"}))
