"""Probe a Dynamis model through the hearth's operator-funded diagnostic route."""

CHECK = "https://dynamis.modelmarket.dev/v1/internal/hestia/check"


def handle(payload):
    kind = payload.get("kind") or "embed"
    if kind not in ("embed", "chat"):
        raise ValueError("kind must be embed or chat")
    request = {
        "kind": kind,
        "text": str(payload.get("text") or "hello from HESTIA")[:500],
        "provider": str(payload.get("provider") or "")[:40],
        "max_tokens": min(max(int(payload.get("max_tokens") or 24), 1), 64),
    }
    response = fetch(CHECK, method="POST", json=request)  # noqa: F821 — the sandbox provides fetch()
    if response.ok:
        return response.json()
    return {"ok": False, "status": response.status, "kind": kind,
            "provider": request["provider"], "model": "", "error": response.text[:200]}
