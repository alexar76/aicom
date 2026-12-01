"""First-party API references curated by the ModelMarket operator.

CoinMarketCap was listed here until 2026-11-22. CMC support (ticket 1474981) declined any ModelMarket route for
its quotes on 2026-11-19 and on 2026-11-22 asked that ModelMarket not present CMC data or API access among its
offerings; the operator removed the reference."""

from __future__ import annotations

import re

from aimarket_hub.atli_esim import ATLI_CHECKOUT_URL
from aimarket_hub.semantic_search import normalize_text

ATLI_QUOTE_PATH = "/external-services/atli-esim/quote"
TUTU_QUOTE_PATH = "/external-services/tutu-esim/quote"
HALOWERK_OCR_PATH = "/external-services/halowerk-ocr/ocr"
HALOWERK_OCR_ENDPOINT = "https://doc.halowerk.com/ocr"
HALOWERK_OCR_ID = "halowerk-ocr"
HALOWERK_OCR_AMOUNT = 6000
HALOWERK_OCR_CODE_CHECK_HEADER = "X-ModelMarket-OCR-Code-Check"
HALOWERK_OCR_CODE_LABEL_MAX = 80
HALOWERK_OCR_CODE_FORMAT_MAX = 64

_OCR_INTENT = re.compile(
    r"\b(?:halowerk|ocr|optical character recognition|pdf to text|распознавание текста|распознать текст)\b"
    r"|(?:文字识别|提取文字|提取文本)"
)
_OCR_DOCUMENT = re.compile(r"\b(?:pdf|scans?|scanned|скан\w*|escanea\w*|numerise\w*)\b")
_OCR_ACTION = re.compile(
    r"\b(?:extract\w*|read|recogni[sz]\w*|digitiz\w*|распозна\w*|извле\w*|вытащи\w*|"
    r"прочита\w*|extrae\w*|reconoce\w*|extraire|reconnaitre|lire)\b"
)

# A synthetic one-page PDF containing only the words “OCR example”.
_OCR_EXAMPLE_PDF = (
    "JVBERi0xLjQKMSAwIG9iago8PCAvVHlwZSAvQ2F0YWxvZyAvUGFnZXMgMiAwIFIgPj4KZW5kb2JqCjIgMCBvYmoK"
    "PDwgL1R5cGUgL1BhZ2VzIC9LaWRzIFszIDAgUl0gL0NvdW50IDEgPj4KZW5kb2JqCjMgMCBvYmoKPDwgL1R5cGUg"
    "L1BhZ2UgL1BhcmVudCAyIDAgUiAvTWVkaWFCb3ggWzAgMCAyMDAgMTAwXSAvUmVzb3VyY2VzIDw8IC9Gb250IDw8"
    "IC9GMSA0IDAgUiA+PiA+PiAvQ29udGVudHMgNSAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwgL1R5cGUgL0ZvbnQg"
    "L1N1YnR5cGUgL1R5cGUxIC9CYXNlRm9udCAvSGVsdmV0aWNhID4+CmVuZG9iago1IDAgb2JqCjw8IC9MZW5ndGgg"
    "NDIgPj4Kc3RyZWFtCkJUIC9GMSAyNCBUZiAyMCA4MCBUZCAoT0NSIGV4YW1wbGUpIFRqIEVUCmVuZHN0cmVhbQpl"
    "bmRvYmoKeHJlZgowIDYKMDAwMDAwMDAwMCA2NTUzNSBmIAowMDAwMDAwMDA5IDAwMDAwIG4gCjAwMDAwMDAwNTgg"
    "MDAwMDAgbiAKMDAwMDAwMDExNSAwMDAwMCBuIAowMDAwMDAwMjQxIDAwMDAwIG4gCjAwMDAwMDAzMTEgMDAwMDAg"
    "biAKdHJhaWxlcgo8PCAvU2l6ZSA2IC9Sb290IDEgMCBSID4+CnN0YXJ0eHJlZgo0MDIKJSVFT0YK"
)


_SERVICES = (
    ({
        "id": "tavily",
        "name": "Tavily",
        "description": "Advanced web search with ranked sources and snippets.",
        "documentation_url": "https://docs.tavily.com/documentation/machine-payments/x402",
        "endpoint": "https://x402.tavily.com/search",
        "method": "POST",
        "payment_networks": ("base",),
        "published_price_usd": 0.01,
        "price_basis": "per_request",
    }, ("web search", "поиск в интернете", "веб поиск", "busqueda web", "recherche web", "网页搜索")),
    ({
        "id": "laso",
        "name": "Laso",
        "description": "Non-reloadable U.S. prepaid card. Check merchant acceptance before loading the card.",
        "documentation_url": "https://docs.laso.finance/guides/usa-prepaid-card",
        "endpoint": "https://laso.finance/get-card",
        "method": "GET",
        "payment_networks": ("base", "solana"),
        "published_price_usd": 5,
        "price_basis": "minimum_load",
    }, ("prepaid card", "virtual card", "предоплачен", "виртуальн", "tarjeta prepago", "carte prepayee", "预付卡")),
)

_TUTU_ESIM = {
    "id": "tutu-esim",
    "name": "Tutu eSIM",
    "description": "Japan travel eSIM, 1 GB for 7 days. Check the current price and pay on Tutu eSIM.",
    "documentation_url": "https://tutuesim.com/en/mcp/",
    "payment_protocol": "checkout",
    "payment_recipient": "provider",
    "price_basis": "per_plan",
    "quote_url": f"/ai-market/v2{TUTU_QUOTE_PATH}",
    "hub_invoke": False,
}
_ESIM_TERMS = frozenset({
    "esim", "e sim", "japan", "japon", "япония", "японию", "японии", "есим",
})
_TUTU_TERMS = _ESIM_TERMS | {"tutu", "jp 1 7"}
_ATLI_TERMS = _ESIM_TERMS | {"atli", "heyatli"}
_ATLI_ESIM = {
    "id": "atli-esim",
    "name": "Atli eSIM",
    "description": "Japan travel eSIM, 1 GB for 7 days. Pay at Atli. ModelMarket may earn a commission.",
    "documentation_url": "https://heyatli.com/esim-japan",
    "payment_protocol": "checkout",
    "payment_recipient": "provider",
    "price_basis": "per_plan",
    "quote_url": f"/ai-market/v2{ATLI_QUOTE_PATH}",
    "checkout_url": ATLI_CHECKOUT_URL,
    "affiliate_link": True,
    "hub_invoke": False,
}

_HALOWERK_OCR = {
    "id": HALOWERK_OCR_ID,
    "name": "HALOWERK OCR",
    "description": (
        "Extract text from a one-page scanned PDF using HALOWERK OCR (Tesseract). Returns text in reading "
        "order, layout blocks, tables and decoded QR codes and barcodes when present. The HTTP 402 quotes "
        "the file in Base USDC, payable directly to HALOWERK."
    ),
    "documentation_url": "https://doc.halowerk.com/llms.txt",
    "endpoint": f"/ai-market/v2{HALOWERK_OCR_PATH}",
    "provider_endpoint": HALOWERK_OCR_ENDPOINT,
    "method": "POST",
    "payment_networks": ("base",),
    "payment_protocol": "x402",
    "asset": "USDC",
    "payment_recipient": "provider",
    "published_price_usd": HALOWERK_OCR_AMOUNT / 1_000_000,
    "price_basis": "one_page_pdf",
    "price_source": "payment-required",
    "hub_invoke": False,
    "input_schema": {
        "type": "object",
        "properties": {
            "image_base64": {
                "type": "string", "contentEncoding": "base64", "contentMediaType": "application/pdf",
                "description": "One-page PDF encoded as base64.",
            },
            "mime": {"type": "string", "const": "application/pdf"},
            "code_check": {
                "type": "object",
                "description": (
                    f"Optional check on a settled result. {HALOWERK_OCR_CODE_CHECK_HEADER} returns JSON "
                    "with status match, missing, ambiguous, length_mismatch (actual_length), or "
                    "format_mismatch (one-based positions), and the label and format that were checked. "
                    "The provider's OCR response is passed through byte for byte."
                ),
                "properties": {
                    "label": {
                        "type": "string", "minLength": 1, "maxLength": HALOWERK_OCR_CODE_LABEL_MAX,
                        "description": "Case-sensitive label before a colon on one OCR text line.",
                    },
                    "format": {
                        "type": "string", "minLength": 1, "maxLength": HALOWERK_OCR_CODE_FORMAT_MAX,
                        "pattern": "^[LD]+$",
                        "description": "One character per position. L is an ASCII letter, D is an ASCII digit.",
                        "examples": ["LDLD"],
                    },
                },
                "required": ["label", "format"],
                "additionalProperties": False,
            },
        },
        "required": ["image_base64", "mime"],
        "additionalProperties": False,
    },
}


def halowerk_ocr_openapi() -> dict:
    """Publish the same input contract for known-origin discovery and catalogue search."""
    return {
        "security": [],
        "x-payment-info": {
            "protocols": [{"x402": {}}],
            "price": {"mode": "fixed", "currency": "USD", "amount": str(_HALOWERK_OCR["published_price_usd"])},
        },
        "requestBody": {"required": True, "content": {"application/json": {
            "schema": _HALOWERK_OCR["input_schema"],
            "example": {"image_base64": _OCR_EXAMPLE_PDF, "mime": "application/pdf"},
        }}},
        "responses": {
            "200": {
                "description": "HALOWERK OCR result and x402 settlement after payment.",
                "content": {"application/json": {"schema": {
                    "type": "object", "required": ["text", "document"], "properties": {
                        "text": {"type": "string", "description": "Recognized text in reading order."},
                        "document": {"type": "object", "description": "Provider document metadata."},
                    },
                }}},
            },
            "402": {
                "description": "Read Payment-Required, then resend the same body with Payment-Signature.",
                "headers": {"Payment-Required": {"schema": {"type": "string"}}},
            },
            "422": {"description": "Invalid input or no valid one-page quote. Send a one-page PDF."},
        },
    }


def is_modelmarket_apex(hub_url: str) -> bool:
    return hub_url.rstrip("/") == "https://modelmarket.dev"


def tutu_checkout_enabled(hub_url: str) -> bool:
    return is_modelmarket_apex(hub_url) or hub_url.rstrip("/") == "https://hub.modelmarket.dev"


def external_references(
    hub_url: str, intent: str = "", *, budget: float | None = None, halowerk_ocr_pilot: bool = False,
) -> list[dict]:
    """Directory entries with provider checkout or direct x402 payment."""
    query = normalize_text(intent[:500])
    rows = []
    if is_modelmarket_apex(hub_url):
        rows.extend(
            {**service, "payment_protocol": "x402", "asset": "USDC",
             "payment_recipient": "provider", "hub_invoke": False}
            for service, aliases in _SERVICES
            if (budget is None or service["published_price_usd"] <= budget)
            and (not query or any(phrase in query for phrase in (service["id"], *aliases)))
        )
        if (halowerk_ocr_pilot
                and (budget is None or _HALOWERK_OCR["published_price_usd"] <= budget)
                and (not query or _OCR_INTENT.search(query)
                     or (_OCR_DOCUMENT.search(query) and _OCR_ACTION.search(query)))):
            rows.append(dict(_HALOWERK_OCR))
    # No price is known until the buyer requests a quote. An explicit budget
    # filter should only return offers it can verify against that budget.
    if budget is None:
        words = " " + " ".join(re.findall(r"\w+", query)) + " "
        if tutu_checkout_enabled(hub_url) and (
            not query or "日本" in query or any(f" {term} " in words for term in _TUTU_TERMS)
        ):
            rows.append(dict(_TUTU_ESIM))
        if is_modelmarket_apex(hub_url) and (
            not query or "日本" in query or any(f" {term} " in words for term in _ATLI_TERMS)
        ):
            rows.append(dict(_ATLI_ESIM))
    return rows
