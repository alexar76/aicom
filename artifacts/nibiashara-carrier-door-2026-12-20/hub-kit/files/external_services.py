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

_AGENT402_PDF_INFO = {
    "id": "agent402-pdf-info",
    "name": "PDF Info by Agent402",
    "description": (
        "Get the page count, encryption status, file size, and metadata for a public PDF URL. "
        "Send the URL to https://agent402.tools/api/pdf-info and pay Agent402 directly via x402. "
        "The test quote was 0.001 USDC on Base. Check the live quote before paying."
    ),
    "documentation_url": "https://agent402.tools/tools/pdf-info",
    "endpoint": "https://agent402.tools/api/pdf-info",
    "method": "POST",
    "input_schema": {
        "type": "object",
        "properties": {"url": {"type": "string", "format": "uri", "description": "Public URL of the PDF."}},
        "required": ["url"],
    },
    "payment_networks": ("base",),
    "payment_protocol": "x402",
    "asset": "USDC",
    "payment_recipient": "provider",
    "test_quote_usdc": 0.001,
    "price_basis": "test_quote",
    "price_source": "paid_test",
    "price_observed_at": "2026-12-10T15:22:41.600Z",
    "hub_invoke": False,
}
_PDF_INFO_FIELDS = re.compile(r"\b(?:info|metadata|page count|how many pages|number of pages|encrypt\w*|file size)\b")

# Speech is Cheap's own x402 transcription API (https://docs.speechischeap.com/x402-v2.md), listed during the
# ModelMarket pilot with them (2026-12-09 to 2026-12-23 UTC). The buyer's wallet pays the provider; the
# transcribe_audio tool of the x402 MCP door gets the quote with the pilot tag. Test purchase 2026-12-08:
# 0.01 USDC for 11 s of audio (artifacts/speech-is-cheap-pilot-2026-12-08/receipt.json).
_SPEECH_IS_CHEAP = {
    "id": "speech-is-cheap-transcription",
    "name": "Transcription by Speech is Cheap",
    "description": (
        "Transcribe a recorded audio or video file at a public URL, in 100 languages. POST input_url and "
        "input_duration (seconds) to https://api.speechischeap.com/v2/x402/jobs/ for a quote and pay Speech is "
        "Cheap directly via x402 in USDC on Base: $0.002 per audio minute, one cent at least. The transcribe_audio "
        "tool at https://modelmarket.dev/tools/mcp/x402 gets the quote for you."
    ),
    "documentation_url": "https://docs.speechischeap.com/x402-v2.md",
    "endpoint": "https://api.speechischeap.com/v2/x402/jobs/",
    "method": "POST",
    "input_schema": {
        "type": "object",
        "properties": {
            "input_url": {"type": "string", "format": "uri", "description": "Public URL of the audio or video file."},
            "input_duration": {"type": "number", "minimum": 6, "maximum": 86400,
                               "description": "The file's length in seconds; it sets the price."},
            "language": {"type": "string", "description": "Lowercase language code such as en; optional."},
        },
        "required": ["input_url", "input_duration"],
    },
    "payment_networks": ("base",),
    "payment_protocol": "x402",
    "asset": "USDC",
    "payment_recipient": "provider",
    "test_quote_usdc": 0.01,
    "price_basis": "test_quote",
    "price_source": "paid_test",
    "price_observed_at": "2026-12-08T06:05:18Z",
    "hub_invoke": False,
}
_TRANSCRIBE_INTENT = re.compile(
    r"\b(?:transcri\w*|speech to text|stt|speechischeap|speech is cheap|subtitles?)\b"
    r"|транскри\w*|расшифр\w*|субтитр\w*|转写|转录|语音识别"
)

# Ni Biashara's FMCSA carrier lookup (https://agents.nibiashara.biz/catalog), listed for the ModelMarket pilot with
# them (Craig, 2026-12-20; to 2027-01-04 UTC) on the SKU that exists only for it, carrier-authority-check-03 at
# $0.03 (their standard SKU is $0.02). The buyer's wallet pays the provider; the check_carrier tool of the x402 MCP
# door gets the quote. Price from their unpaid 402 on 2026-12-20 (30000 atomic USDC on Base).
NB_CARRIER_ENDPOINT = "https://agents.nibiashara.biz/shelf/carrier-authority-check-03"
_NB_CARRIER = {
    "id": "nibiashara-carrier-check",
    "name": "US carrier check by Ni Biashara",
    "description": (
        "Live federal FMCSA record of a US motor carrier by USDOT or MC number: legal name, whether it is allowed "
        "to operate, authority, safety rating, fleet size, crash and inspection summary and plain risk flags. GET "
        f"{NB_CARRIER_ENDPOINT}?dot=<USDOT> for a quote and pay Ni Biashara directly via x402 in USDC on Base, "
        "three cents a lookup. The check_carrier tool at https://modelmarket.dev/tools/mcp/x402 gets the quote "
        "for you."
    ),
    "documentation_url": "https://agents.nibiashara.biz/catalog",
    "endpoint": NB_CARRIER_ENDPOINT,
    "method": "GET",
    "input_schema": {
        "type": "object",
        "properties": {
            "dot": {"type": "string", "pattern": "^[0-9]{1,8}$", "description": "USDOT number (this or mc)."},
            "mc": {"type": "string", "pattern": "^[0-9]{1,7}$", "description": "MC/docket number (this or dot)."},
        },
    },
    "payment_networks": ("base",),
    "payment_protocol": "x402",
    "asset": "USDC",
    "payment_recipient": "provider",
    "published_price_usd": 0.03,
    "price_basis": "per_request",
    "price_source": "payment-required",
    "price_observed_at": "2026-12-20T09:06:00Z",
    "hub_invoke": False,
}
_CARRIER_INTENT = re.compile(
    r"\b(?:fmcsa|usdot|us dot|dot number|mc number|motor carriers?|trucking (?:company|carrier)|carrier "
    r"(?:authority|check|vetting|safety|lookup)|(?:check|vet|verify) (?:a |the |this )?(?:us )?carriers?"
    r"|freight (?:carrier|broker)|nibiashara|ni biashara)\b"
    r"|перевозчик\w*|承运商|承运人"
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
        if ((budget is None or _NB_CARRIER["published_price_usd"] <= budget)
                and (not query or _CARRIER_INTENT.search(query))):
            rows.append(dict(_NB_CARRIER))
    # No current price is known until the buyer requests a quote. An explicit budget
    # filter should only return offers it can verify against that budget.
    if budget is None:
        words = " " + " ".join(re.findall(r"\w+", query)) + " "
        if is_modelmarket_apex(hub_url) and (
            not query or " agent402 " in words or (" pdf " in words and _PDF_INFO_FIELDS.search(query))
        ):
            rows.append(dict(_AGENT402_PDF_INFO))
        if is_modelmarket_apex(hub_url) and (not query or _TRANSCRIBE_INTENT.search(query)):
            rows.append(dict(_SPEECH_IS_CHEAP))
        if tutu_checkout_enabled(hub_url) and (
            not query or "日本" in query or any(f" {term} " in words for term in _TUTU_TERMS)
        ):
            rows.append(dict(_TUTU_ESIM))
        if is_modelmarket_apex(hub_url) and (
            not query or "日本" in query or any(f" {term} " in words for term in _ATLI_TERMS)
        ):
            rows.append(dict(_ATLI_ESIM))
    return rows
