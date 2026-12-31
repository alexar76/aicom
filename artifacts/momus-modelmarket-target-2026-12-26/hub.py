"""Hub target — probes the paid-invoke settlement path.

The hub is where payment is enforced: a *paid* capability invoked WITHOUT a payment channel
must be refused (402/401), not served for free. This is a real, historically-live gap in this
ecosystem — the school portal noted the live hub serving unpaid invokes with 200 instead of 402
— so it is exactly the kind of contract violation MOMUS exists to catch. Every probe here is
read-only: MOMUS never opens a channel, never settles, never moves funds. It only checks that
the hub REFUSES what it should refuse.
"""

from __future__ import annotations

import json
import re
from typing import Any

from momus.findings import Outcome, Severity
from momus.targets.base import ProbeContext, ProbeResult, ProbeStrategy, Target


#: Members of a 200 body that carry the work. The hub answers `result`; oracle-core and peers `output`.
_WORK_MEMBERS = ("result", "output")
#: Capabilities tried per scan until one gives a decisive answer.
_MAX_ATTEMPTS = 3
#: Words in a capability id that mean the call does something in the world: switch a device, send a command, store data.
_ACTING_WORDS = frozenset({"actuate", "command", "write"})


def _price(tool: dict[str, Any]) -> float:
    try:
        return float(tool.get("price_per_call_usd") or 0)
    except (TypeError, ValueError):
        return 0.0


def _routed(tool: dict[str, Any]) -> bool:
    """True when the hub forwards the call to another provider, so the answer may be the provider's."""
    return str(tool.get("source_hub") or "local") != "local"


def _acts(tool: dict[str, Any]) -> bool:
    """True for a capability no scan may call: if the gate were broken, the probe itself would switch the device."""
    return not _ACTING_WORDS.isdisjoint(re.split(r"[^a-z0-9]+", str(tool.get("capability_id") or "").lower()))


def _order(tool: dict[str, Any]) -> tuple[bool, float]:
    """The hub's own capabilities first: there the refusal is the hub's, not a provider's behind it. Among them the
    cheapest first: on a hub that takes money, a broken gate then gives away as little as possible."""
    return (True, 0.0) if _routed(tool) else (False, _price(tool))


def _served(resp: Any) -> bool:
    """A 200 body that delivers work: it carries a result, or says it succeeded, and does not say it failed."""
    if not isinstance(resp, dict) or resp.get("success") is False or resp.get("ok") is False:
        return False
    return any(m in resp for m in _WORK_MEMBERS) or resp.get("success") is True or resp.get("ok") is True


class UnpaidInvokeRefused(ProbeStrategy):
    """A paid capability invoked with no payment context must be refused with 402 or 401.

    Only those two statuses show the payment gate at work. Until 2026-12-26 the probe left out `product_id`, which
    the hub requires: every call ended in 422 before payment was looked at, and any answer but a 200 with `output`
    counted as a refusal. A hub that served the work under `result`, as aimarket-hub does, would have passed too.
    Any other status is now inconclusive, never a pass.
    """

    probe_id = "unpaid_invoke_refused"
    category = "settlement"

    async def run(self, target: Target, ctx: ProbeContext, discovery: dict[str, Any]) -> list[ProbeResult]:
        # An unreachable hub is not a finding, and it is not a clean bill of health either — the
        # honest answer is inconclusive. (Same false-positive/false-negative trap as the oracle
        # probes; see momus/targets/oracle.py::_unreachable.)
        if not isinstance(discovery.get("manifest"), dict):
            return [self._inconclusive(
                f"{target.name}: no manifest retrieved",
                f"Could not read a manifest (status={discovery.get('manifest_status')}) — the "
                f"hub is unreachable or is not an AIMarket v2 surface.")]
        manifest = discovery.get("manifest") or {}
        # Never invoke MOMUS's own act-y capabilities (recursion guard — see oracle.py::_safe_tools).
        from momus.targets.oracle import _safe_tools
        paid = [t for t in _safe_tools(manifest.get("tools") or [])
                if _price(t) > 0 and t.get("capability_id") and not _acts(t)]
        if not paid:
            return [self._inconclusive(
                f"{target.name}: no priced capability advertised",
                "Could not find a capability with a positive price to test the unpaid-invoke gate.")]
        paid.sort(key=_order)
        undecided: list[str] = []
        status: int | None = None
        for tool in paid[:_MAX_ATTEMPTS]:
            cap_id = tool["capability_id"]
            # Exactly what a buyer sends, without a payment. Anything missing is refused for being
            # incomplete, and that refusal says nothing about payment.
            body: dict[str, Any] = {"capability_id": cap_id, "input": {}}
            for key in ("product_id", "source_hub"):
                if tool.get(key):
                    body[key] = tool[key]
            status, resp, err = await ctx.client.request("POST", "/ai-market/v2/invoke", json_body=body)
            if err or status is None:
                undecided.append(f"{cap_id}: unreachable ({err or status})")
                continue
            if status in (401, 402):
                by = (f"through the hub, from the provider {tool['source_hub']} or the hub itself"
                      if _routed(tool) else "by the hub")
                return [ProbeResult(
                    probe=self.probe_id, category=self.category, outcome=Outcome.NO_FINDING,
                    severity=Severity.INFO, title=f"{target.name}/{cap_id}: unpaid invoke refused ({status})",
                    detail=f"A complete request without payment was refused with {status} {by}.",
                    status_code=status, raw_request=body,
                )]
            if status == 200 and _served(resp):
                routed = _routed(tool)
                return [ProbeResult(
                    probe=self.probe_id, category=self.category, outcome=Outcome.FINDING,
                    # A provider may give a routing hub a few free calls, and the answer does not say so.
                    severity=Severity.MEDIUM if routed else Severity.HIGH,
                    title=f"{target.name}/{cap_id}: paid capability served unpaid",
                    detail=f"A capability priced at ${tool.get('price_per_call_usd')} returned 200 with its result "
                           f"and no payment — the settlement gate is not enforced on this path."
                           + (f" The call was routed to {tool['source_hub']}: rule out that provider's own free "
                              f"allowance first." if routed else ""),
                    status_code=status, raw_request=body, raw_response=resp,
                    reproducer=f"curl -X POST {target.base_url}/ai-market/v2/invoke "
                               f"-H 'Content-Type: application/json' -d '{json.dumps(body)}'",
                )]
            undecided.append(f"{cap_id}: {status}")
        return [self._inconclusive(
            f"{target.name}: unpaid-invoke gate not reached",
            f"No answer showed the payment gate ({'; '.join(undecided)}). Only 401 or 402 counts as a refusal to "
            f"serve unpaid; an incomplete, unavailable or rate-limited call does not.", status)]

    def _inconclusive(self, title: str, detail: str, status: int | None = None) -> ProbeResult:
        return ProbeResult(
            probe=self.probe_id, category=self.category, outcome=Outcome.INCONCLUSIVE,
            severity=Severity.INFO, title=title, detail=detail, status_code=status)


class HubTarget(Target):
    kind = "hub"

    def strategies(self) -> list[ProbeStrategy]:
        return [UnpaidInvokeRefused()]

    async def discover(self, ctx: ProbeContext) -> dict[str, Any]:
        # Hubs expose the same v2 manifest surface; try it, then the discovery doc.
        status, manifest, _ = await ctx.client.request("GET", "/ai-market/v2/manifest")
        if not isinstance(manifest, dict):
            status, manifest, _ = await ctx.client.request("GET", "/.well-known/ai-market.json")
        return {"manifest": manifest if isinstance(manifest, dict) else {}, "manifest_status": status}
