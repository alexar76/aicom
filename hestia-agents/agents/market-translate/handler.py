"""Translate with the operator-funded Dynamis route, then try advertised free chat offers.

The agent owns no model. It asks the hub's search for chat-completion offers and keeps those it
may use:
  * the offer takes `messages` (a chat model);
  * it is free (an agent on the hearth holds no money);
  * the hub sees its route live.
Among those it prefers the hub's relevance score, then lower p50 latency, then more observed
calls. It calls the first through the hub and moves to the next when an answer is empty or fails;
it tries at most four. The answer identifies the model that translated the text.
"""

HUB = "https://modelmarket.dev"
DYNAMIS = "https://dynamis.modelmarket.dev/v1/internal/hestia/translate"
LANGUAGES = {"en": "English", "ru": "Russian", "es": "Spanish", "fr": "French",
             "zh": "Simplified Chinese"}
SEARCH = "/ai-market/v2/search?intent=chat%20completion%20with%20a%20language%20model&limit=20"


def _offers():
    reply = fetch(HUB + SEARCH)  # noqa: F821
    if not reply.ok:
        raise RuntimeError("the market search answered " + str(reply.status))
    usable = []
    for m in reply.json().get("matches") or []:
        if "messages" not in (m.get("input_required") or []):
            continue
        if m.get("access_mode") != "public_free" or (m.get("routed_price_usd") or 0) > 0:
            continue
        if m.get("route_status") != "live" or m.get("offerable") is False:
            continue
        usable.append(m)
    usable.sort(key=lambda m: (-(m.get("score") or 0), m.get("p50_latency_ms") or 10 ** 6,
                               -(m.get("observations_30d") or 0)))
    return usable


def _text_of(result):
    choices = result.get("choices") if isinstance(result, dict) else None
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    return str(message.get("content") or "").strip()


def handle(payload):
    text = str(payload.get("text") or "").strip()
    target = payload.get("to") or "en"
    if not text:
        raise ValueError("text is required")
    if len(text) > 600:
        raise ValueError("text is limited to 600 characters")
    if target not in LANGUAGES:
        raise ValueError("to must be one of en, ru, es, fr, zh")
    primary = fetch(DYNAMIS, method="POST", json={"text": text, "to": target})  # noqa: F821
    if primary.ok:
        direct = primary.json()
        if direct.get("translation"):
            return {**direct, "tried_before": []}
    messages = [
        {"role": "system",
         "content": "You are a translator. Reply with the translation only: no notes, no quotes."},
        {"role": "user", "content": "Translate into " + LANGUAGES[target] + ":\n\n" + text},
    ]
    tried = ["Dynamis: HTTP " + str(primary.status)]
    for offer in _offers()[:4]:
        body = {"product_id": offer["product_id"], "capability_id": offer["capability_id"],
                "source_hub": offer.get("source_hub") or "local",
                "input": {"messages": messages, "max_tokens": 400, "temperature": 0.2},
                "max_price_usd": 0}
        reply = fetch(HUB + "/ai-market/v2/invoke", method="POST", json=body)  # noqa: F821
        name = offer["capability_id"] + " @ " + str(offer.get("source_hub") or "local")
        if reply.status == 0:
            tried.append(name + ": no answer within 5 s")
            continue
        if not reply.ok:
            tried.append(name + ": HTTP " + str(reply.status))
            continue
        result = reply.json().get("result")
        translation = _text_of(result)
        if not translation:
            tried.append(name + ": empty answer")
            continue
        return {
            "translation": translation[:2000],
            "to": target,
            "served_by": {
                "capability_id": offer["capability_id"],
                "product_id": offer["product_id"],
                "source_hub": offer.get("source_hub") or "local",
                "model": str(result.get("model") or ""),
            },
            "tried_before": tried,
        }
    raise RuntimeError("no free chat model on the market answered: "
                       + ("; ".join(tried) or "none found"))
