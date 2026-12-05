"""WARDEN as a LiteLLM custom guardrail for MCP tool calls through the LiteLLM AI Gateway.

LiteLLM runs a guardrail in mode ``pre_mcp_call`` before each MCP tool call, as ``async_pre_call_hook`` with
``call_type == "call_mcp_tool"`` and the call in ``data["mcp_tool_name"]``, ``data["mcp_arguments"]`` and
``data["mcp_server_name"]`` (litellm/proxy/utils.py, ``_convert_mcp_to_llm_format``). This class asks the WARDEN
gateway (``warden-mcp gateway``) ``POST /v1/pre`` and raises to block anything but ``allow``.

LiteLLM never hands this hook a tool's result, so WARDEN cannot know what a conversation has read: every call is
judged as made after outside text (no chat id), the strict reading, and a call WARDEN would ask about is refused with
WARDEN's reason. If the gateway cannot be reached the call is refused (``fail_open: true`` turns that off, and logs
it). Other call types pass untouched.

config.yaml::

    guardrails:
      - guardrail_name: warden
        litellm_params:
          guardrail: warden_guardrail.WardenGuardrail   # this file next to config.yaml
          mode: pre_mcp_call
          default_on: true
          api_base: http://127.0.0.1:8787               # the WARDEN gateway
          api_key: os.environ/WARDEN_GATEWAY_TOKEN

Standard library only (no extra install in the LiteLLM image).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import urllib.error
import urllib.request
from typing import Any

try:  # inside LiteLLM
    from litellm.integrations.custom_guardrail import CustomGuardrail
except ImportError:  # tests, or reading the file without LiteLLM installed
    class CustomGuardrail:  # type: ignore[no-redef]
        def __init__(self, **kwargs: Any) -> None:
            self.guardrail_name = kwargs.get("guardrail_name")

try:  # LiteLLM answers this one with a 400 and the message; any other exception becomes a 500 "internal error"
    from litellm.exceptions import GuardrailRaisedException as _RefusalBase
except ImportError:
    _RefusalBase = Exception  # type: ignore[misc,assignment]

log = logging.getLogger("warden.litellm")


class WardenRefusal(_RefusalBase):  # type: ignore[misc,valid-type]
    """The WARDEN gateway refused the tool call (or could not judge it)."""

    def __init__(self, message: str, guardrail_name: str = "warden") -> None:
        self.message = message
        if _RefusalBase is Exception:
            Exception.__init__(self, message)
            return
        try:
            _RefusalBase.__init__(self, guardrail_name=guardrail_name, message=message,
                                  should_wrap_with_default_message=False)
        except TypeError:  # an older LiteLLM without should_wrap_with_default_message
            _RefusalBase.__init__(self, guardrail_name=guardrail_name, message=message)

    def __str__(self) -> str:
        return self.message


def _post(url: str, token: str, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body, default=str).encode(), method="POST",
                                 headers={"content-type": "application/json", "authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - operator-configured gateway URL
        return json.loads(resp.read().decode() or "{}")


class WardenGuardrail(CustomGuardrail):
    def __init__(self, api_base: str | None = None, api_key: str | None = None, timeout: float = 10.0,
                 fail_open: bool = False, **kwargs: Any) -> None:
        self.api_base = (api_base or os.getenv("WARDEN_GATEWAY_URL") or "http://127.0.0.1:8787").rstrip("/")
        self.api_key = api_key or os.getenv("WARDEN_GATEWAY_TOKEN") or ""
        self.timeout = float(timeout)
        self.fail_open = bool(fail_open)
        super().__init__(**kwargs)

    async def async_pre_call_hook(self, user_api_key_dict: Any, cache: Any, data: dict, call_type: Any) -> dict:
        if str(getattr(call_type, "value", call_type)) != "call_mcp_tool":
            return data
        tool = str(data.get("mcp_tool_name") or "")
        server = str(data.get("mcp_server_name") or "litellm")
        args = data.get("mcp_arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except ValueError:
                raise WardenRefusal(f"WARDEN: the arguments of {tool} are not JSON; the call is refused.") from None
        if not isinstance(args, dict):
            args = {} if args is None else None
        if args is None:
            raise WardenRefusal(f"WARDEN: the arguments of {tool} are not a JSON object; the call is refused.")
        # A tool name LiteLLM prefixed with its server ("<server>-<tool>") keeps the prefix: WARDEN's policy sees what
        # the model saw. The chat id stays empty on purpose (see the module docstring).
        body = {"chat_id": "", "user_id": str(data.get("user_api_key_user_id") or ""), "server": server,
                "tool_name": tool, "tool_input": args}
        try:
            answer = await asyncio.to_thread(_post, f"{self.api_base}/v1/pre", self.api_key, body, self.timeout)
        except urllib.error.HTTPError as exc:
            raise WardenRefusal(f"WARDEN gateway answered HTTP {exc.code}: {tool} was not run.") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            if self.fail_open:
                log.warning("WARDEN gateway unreachable (%s): %s runs unchecked (fail_open)", type(exc).__name__, tool)
                return data
            raise WardenRefusal(f"WARDEN gateway unreachable ({type(exc).__name__}): {tool} was not run.") from None
        if answer.get("decision") != "allow":
            raise WardenRefusal(answer.get("refusal") or answer.get("message") or f"Refused by the WARDEN flow guard: {tool}.")
        return data
