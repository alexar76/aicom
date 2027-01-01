"""output_schemas.json against the agents: every answer of a few recorded calls carries what its schema requires.

The table was derived from all answers of this suite (30 agents, some 8,000 answers on 2027-01-01); this keeps it from
drifting for the agents that answer without the network, and holds the whole table to being a promise at all.
"""

import pytest

from hestia_agents.manifests import AGENTS, OUTPUT_SCHEMAS, deploy_body, handler_source

TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool, "null": type(None)}
#: Agents whose published probe is answered without the network; the others' answers are checked where they are replayed.
OFFLINE = ("commit-referee", "confusables", "evm-signature", "id-check", "json-canonical", "mcp-diff", "merkle-proof", "money-compute",
           "rules-decide", "signature-verify", "stats-test", "x402-check")
OWN = {"rules-decide": {"policy": {"id": "p", "rules": [{"id": "r", "when": [{"fact": "x", "op": "==", "value": 1}], "then": {"decision": "allow"}}],
                                 "default": {"decision": "deny"}}, "facts": {"x": 1}},
       "json-canonical": {"document": {"b": 1, "a": [1, 2]}},
       "commit-referee": {"commitment": "00" * 32, "salt": "", "value": "value", "layout": "lenprefix"}}


def check(answer, schema):
    for member in schema["required"]:
        kind = schema["properties"][member].get("type")
        assert member in answer, member
        if kind:
            assert any(isinstance(answer[member], TYPES[k]) for k in ([kind] if isinstance(kind, str) else kind)), member


def test_every_entry_is_a_promise_and_reaches_the_manifest():
    known = {meta["capability_id"]: slug for slug, meta in AGENTS.items()}
    assert set(OUTPUT_SCHEMAS) <= set(known)
    for capability, schema in OUTPUT_SCHEMAS.items():
        assert schema["required"] and set(schema["required"]) <= set(schema["properties"]), capability
        assert deploy_body(known[capability])["capability"]["output_schema"] == schema
    assert set(known) - set(OUTPUT_SCHEMAS) <= {"base.gas@v1", "base.gas.now@v1"}


@pytest.mark.parametrize("slug", OFFLINE)
def test_answers_carry_the_required_members(slug):
    namespace = {"__name__": "handler"}
    exec(compile(handler_source(slug), slug, "exec"), namespace)  # noqa: S102 - our own source
    check(namespace["handle"](OWN.get(slug) or AGENTS[slug]["probe"]), OUTPUT_SCHEMAS[AGENTS[slug]["capability_id"]])
