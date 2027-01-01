"""Finished sites an agent can buy: a free list, and one paid listing per site that delivers its files.

The operator approves a site with the command below. Approval freezes the archive: what is sold is the exact file that
was looked at, named by its SHA-256, and a later change to the product reaches buyers only through a new approval.

    python3 -m web.backend.services.ai_market_protocol.site_shop approve prod-… --title "…" --description "…" --price 4.99
    python3 -m web.backend.services.ai_market_protocol.site_shop withdraw prod-…
    python3 -m web.backend.services.ai_market_protocol.site_shop list
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import io
import json
import logging
import re
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any

from core.json_state import write_text_atomic
from core.paths import data_root

from web.backend.services.ai_market_protocol.config import base_public_url

logger = logging.getLogger(__name__)

AGENT = "site-shop"  # names the executor of these listings (catalog.has_executor)
LIST_PRODUCT_ID = "factory-sites"
LIST_CAPABILITY_ID = "sites.list@v1"
FILES_CAPABILITY_ID = "site.files@v1"
LINK_TTL_S = 7 * 24 * 3600
MAX_ARCHIVE_BYTES = 20 * 1024 * 1024

NOTICE = (
    "This is a template. Customer names, reviews, logos and figures on it are samples, not facts: replace them, and the "
    "contact address, with your own before you publish."
)
LICENSE = (
    "You may use, change and publish this site, for yourself or for a client, in commercial work too. You may not resell "
    "the unchanged files as a template. Fonts and libraries the page loads keep their own licences. No warranty."
)

_PRODUCT_ID = re.compile(r"prod-[a-z0-9]{6,40}")
# The factory's own records: server paths and earlier versions of the page, nothing a buyer needs.
_FACTORY_RECORDS = frozenset({"code_manifest.json", "implementation_plan.json"})
# Our own Vercel project, and the repository papers the factory writes around a page: a second licence, badges nobody
# checked, use cases with made-up people and figures. A page needs none of them.
_LEFT_OUT = (".vercel/", ".github/", "docs/")
_PAPERS = frozenset({"README.md", "LICENSE", "LICENSE.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md", ".gitignore"})
_MORE_THAN_A_PAGE = ("backend/", "docker-compose.yml")
START = "To see the site, open index.html. To publish it, upload the folder to any static host."
# What the fast generator leaves where the content should be.
_UNFINISHED = ("supporting copy", "Above-the-fold value proposition", "lorem ipsum")


class SiteShopError(ValueError):
    """The site cannot be offered or delivered; the message says why."""


# --- the approved list -----------------------------------------------------------------------------------------------

def _shop_dir() -> Path:
    """Where approved sites are kept. Reading never creates it; an approval does."""
    return data_root() / "state" / "ai_market" / "sites"


def _read() -> dict[str, dict[str, Any]]:
    path = _shop_dir() / "approved.json"
    if not path.is_file():
        return {}
    try:
        sites = json.loads(path.read_text(encoding="utf-8")).get("sites")
    except (OSError, ValueError, AttributeError):
        logger.warning("site shop: %s is unreadable; nothing is offered", path)
        return {}
    return sites if isinstance(sites, dict) else {}


def _write(sites: dict[str, dict[str, Any]]) -> None:
    write_text_atomic(_shop_dir() / "approved.json", json.dumps({"sites": sites}, ensure_ascii=False, indent=2))


def archive_path(site_id: str, sha256: str) -> Path:
    if not _PRODUCT_ID.fullmatch(site_id) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise SiteShopError("unknown site")
    return _shop_dir() / f"{site_id}-{sha256}.zip"


def preview_path(site_id: str) -> Path:
    if not _PRODUCT_ID.fullmatch(site_id):
        raise SiteShopError("unknown site")
    return _shop_dir() / f"{site_id}.png"


def approved_sites() -> list[dict[str, Any]]:
    """Approved sites whose frozen archive is in place, cheapest first."""
    out = []
    for site_id, site in _read().items():
        try:
            if archive_path(site_id, str(site["sha256"])).is_file() and float(site["price_usd"]) > 0:
                out.append({**site, "site_id": site_id})
        except (SiteShopError, KeyError, TypeError, ValueError):
            logger.warning("site shop: the record of %r is incomplete; not offered", site_id)
    return sorted(out, key=lambda s: (float(s["price_usd"]), s["site_id"]))


# --- approval --------------------------------------------------------------------------------------------------------

def build_archive(source: Path) -> bytes:
    """The product's files without secrets, runtime state or the factory's own records. Same files, same bytes."""
    from web.backend.services.customer_package import write_product_source

    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED) as archive:
        write_product_source(archive, source)
    out = io.BytesIO()
    with zipfile.ZipFile(raw) as full, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as clean:
        names = [i for i in full.infolist() if i.filename.rsplit("/", 1)[-1] not in _FACTORY_RECORDS
                 and i.filename not in _PAPERS and not i.filename.startswith(_LEFT_OUT)]
        if any(i.filename.startswith(_MORE_THAN_A_PAGE) for i in names):
            raise SiteShopError("the product has a server part; only pages that work on their own are sold")
        if "index.html" not in {i.filename for i in names}:
            raise SiteShopError("no index.html at the top of the product")
        page = full.read("index.html").decode("utf-8", "replace")
        if re.search(r"""(?:src|href)\s*=\s*["'](?:\./)?(?:docs|\.github)/""", page):
            raise SiteShopError("the page uses files from docs/, which are not delivered")
        unfinished = [p for p in _UNFINISHED if p.lower() in page.lower()]
        if unfinished:
            raise SiteShopError(f"the page is not finished: it still says {unfinished[0]!r}")
        for info in names:
            clean.writestr(info, full.read(info))
        for name, text in (("TEMPLATE-NOTICE.txt", f"{NOTICE}\n\n{START}"), ("LICENSE.txt", LICENSE)):
            clean.writestr(zipfile.ZipInfo(name), text + "\n", zipfile.ZIP_DEFLATED)
    data = out.getvalue()
    if len(data) > MAX_ARCHIVE_BYTES:
        raise SiteShopError(f"the archive is {len(data)} bytes, more than {MAX_ARCHIVE_BYTES}")
    return data


def approve(site_id: str, *, title: str, description: str, price_usd: float, preview: Path | None = None) -> dict[str, Any]:
    from core.paths import code_dir
    from core.product_origin import is_visitor_submission
    from web.backend.api.products import _get_products_map

    if not _PRODUCT_ID.fullmatch(site_id):
        raise SiteShopError("unknown site")
    product = _get_products_map().get(site_id)
    if not isinstance(product, dict):
        raise SiteShopError("no such product")
    if is_visitor_submission(product):
        raise SiteShopError("a visitor ordered this page; it is not ours to sell")
    if not title.strip() or not description.strip() or not 0 < price_usd <= 1000:
        raise SiteShopError("a title, a description and a price between 0 and 1000 are needed")
    source = code_dir(site_id)
    if source.is_symlink() or not source.is_dir():
        raise SiteShopError("the product has no files")
    data = build_archive(source)
    sha = hashlib.sha256(data).hexdigest()
    path = archive_path(site_id, sha)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)
    if preview is not None:
        if preview.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            raise SiteShopError("the preview must be a PNG")
        shutil.copyfile(preview, preview_path(site_id))
    with zipfile.ZipFile(path) as archive:
        files = len(archive.namelist())
    record = {
        "title": title.strip()[:120], "description": description.strip()[:600], "price_usd": round(price_usd, 2),
        "sha256": sha, "size_bytes": len(data), "files": files,
        "approved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    sites = _read()
    sites[site_id] = record
    _write(sites)
    return record


def withdraw(site_id: str) -> bool:
    """Take a site off sale. Its archive stays, so links already sold keep working until they expire."""
    sites = _read()
    found = sites.pop(site_id, None) is not None
    if found:
        _write(sites)
    return found


# --- listings --------------------------------------------------------------------------------------------------------

_SITE_FIELDS = {
    "site_id": {"type": "string"}, "title": {"type": "string"}, "sha256": {"type": "string"},
    "size_bytes": {"type": "integer"}, "files": {"type": "integer"},
}


def capabilities() -> list[dict[str, Any]]:
    """The list and one listing per approved site, in the catalogue's format. Nothing approved, nothing listed."""
    sites = approved_sites()
    if not sites:
        return []
    common = {"version": "v1", "success_rate_30d": 1.0, "agent": AGENT, "prompt_template": "", "fixed_price": True}
    out = [{
        **common, "capability_id": LIST_CAPABILITY_ID, "product_id": LIST_PRODUCT_ID, "name": "sites.list",
        "description": "Free. Finished landing pages you can buy as files (HTML, CSS, JavaScript): title, description, "
                       "price, a picture, and the listing that sells each one. Sample reviews and figures are marked as such.",
        "input_schema": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Words to look for in the title and description. Optional."}}},
        "output_schema": {"type": "object", "required": ["sites", "notice"], "properties": {
            "notice": {"type": "string"},
            "sites": {"type": "array", "items": {
                "type": "object", "required": ["site_id", "title", "description", "price_usd", "buy"],
                "properties": {**_SITE_FIELDS, "description": {"type": "string"}, "price_usd": {"type": "number"},
                               "preview_image": {"type": "string"}, "page": {"type": "string"},
                               "buy": {"type": "object", "required": ["product_id", "capability_id"], "properties": {
                                   "product_id": {"type": "string"}, "capability_id": {"type": "string"}}}}}}}},
        "price_per_call_usd": 0.0, "p50_latency_ms": 100, "suggested_next": [],
        "representative_queries": ["ready-made landing page to buy", "website template with source files"],
    }]
    for site in sites:
        out.append({
            **common, "capability_id": FILES_CAPABILITY_ID, "product_id": site["site_id"], "name": "site.files",
            "description": f"{site['title']}: the files of a finished site. {site['description']} You get a download link, "
                           f"the SHA-256 and the licence. {NOTICE}",
            "input_schema": {"type": "object", "properties": {}},
            "output_schema": {
                "type": "object",
                "required": ["site_id", "download_url", "sha256", "size_bytes", "expires_at", "license", "notice"],
                "properties": {**_SITE_FIELDS, "download_url": {"type": "string"}, "expires_at": {"type": "string"},
                               "license": {"type": "string"}, "notice": {"type": "string"}}},
            "price_per_call_usd": float(site["price_usd"]), "p50_latency_ms": 100, "suggested_next": [],
            "representative_queries": [f"buy the {site['title']} site"[:160], "buy a finished landing page with its source"],
        })
    return out


def execute(cap: dict[str, Any], inp: dict[str, Any]) -> dict[str, Any]:
    """The answer of one of the listings above. Raises SiteShopError when it cannot be delivered."""
    base = base_public_url()
    if cap["capability_id"] == LIST_CAPABILITY_ID:
        words = str(inp.get("query") or "").lower().split()[:12]
        sites = [s for s in approved_sites() if all(w in f"{s['title']} {s['description']}".lower() for w in words)]
        return {"notice": NOTICE, "sites": [{
            **{k: s[k] for k in ("site_id", "title", "description", "price_usd", "sha256", "size_bytes", "files")},
            **({"preview_image": f"{base}/ai-market/sites/{s['site_id']}/preview.png"}
               if preview_path(s["site_id"]).is_file() else {}),
            "page": f"{base}/product/{s['site_id']}",
            "buy": {"product_id": s["site_id"], "capability_id": FILES_CAPABILITY_ID},
        } for s in sites]}
    site = next((s for s in approved_sites() if s["site_id"] == cap["product_id"]), None)
    if site is None:
        raise SiteShopError("this site is no longer for sale")
    data = archive_path(site["site_id"], site["sha256"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != site["sha256"]:
        raise SiteShopError("the stored archive is damaged; nothing is delivered")
    expires = int(time.time()) + LINK_TTL_S
    return {
        **{k: site[k] for k in ("site_id", "title", "sha256", "size_bytes", "files")},
        "download_url": f"{base}/ai-market/sites/download/{_token(site['site_id'], site['sha256'], expires)}",
        "expires_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(expires)),
        "license": LICENSE, "notice": NOTICE,
    }


# --- download links -------------------------------------------------------------------------------------------------

def _mac(payload: str) -> str:
    from web.backend.services.ai_market_protocol.signing import _load_or_create_keypair

    private, _ = _load_or_create_keypair()
    key = hmac.new(private, b"aicom site shop: download links v1", hashlib.sha256).digest()
    return base64.urlsafe_b64encode(hmac.new(key, payload.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def _token(site_id: str, sha256: str, expires: int) -> str:
    payload = f"{site_id}.{sha256}.{expires}"
    return f"{payload}.{_mac(payload)}"


def archive_for_token(token: str, *, now: float | None = None) -> Path | None:
    """The frozen archive a sold link points at, or None for a link that is forged, expired or points at nothing."""
    parts = token.split(".")
    if len(parts) != 4 or not token.isascii():
        return None
    site_id, sha256, expires, mac = parts
    if not hmac.compare_digest(mac, _mac(f"{site_id}.{sha256}.{expires}")):
        return None
    if int(expires) < (time.time() if now is None else now):
        return None
    path = archive_path(site_id, sha256)
    return path if path.is_file() else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="site_shop", description="Sites agents can buy")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("approve", help="freeze a product's files and put them on sale")
    add.add_argument("site_id")
    add.add_argument("--title", required=True)
    add.add_argument("--description", required=True)
    add.add_argument("--price", type=float, required=True)
    add.add_argument("--preview", type=Path)
    sub.add_parser("withdraw", help="take a site off sale").add_argument("site_id")
    sub.add_parser("list", help="what is on sale")
    args = parser.parse_args(argv)
    try:
        if args.command == "approve":
            print(json.dumps(approve(args.site_id, title=args.title, description=args.description,
                                     price_usd=args.price, preview=args.preview), ensure_ascii=False))
        elif args.command == "withdraw":
            print("withdrawn" if withdraw(args.site_id) else "it was not on sale")
        else:
            print(json.dumps(approved_sites(), ensure_ascii=False, indent=1))
    except SiteShopError as error:
        print(f"refused: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
