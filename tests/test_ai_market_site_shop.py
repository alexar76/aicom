"""An agent can list finished sites for free and buy one: a frozen archive, a link only the sale opens, no made-up claims."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from web.backend.services.ai_market_protocol import catalog, invoke, site_shop

SITE = "prod-aaaabbbbcccc"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


@pytest.fixture
def shop(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFACTORY_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("AIFACTORY_SECRETS_DIR", str(tmp_path / "secrets"))
    monkeypatch.setenv("AIFACTORY_PUBLIC_URL", "https://factory.example")
    monkeypatch.setenv("AIFACTORY_RESELLER_KEYS", "hub=key-of-the-hub")
    monkeypatch.delenv("AIFACTORY_AI_MARKET_PLACEHOLDERS", raising=False)
    monkeypatch.setattr("core.crypto_config.crypto_enabled", lambda *a, **k: True)
    monkeypatch.setattr(catalog, "list_shipped_products", lambda: [])
    products = {SITE: {"id": SITE, "state": "COMPLETED"}}
    monkeypatch.setattr("web.backend.api.products._get_products_map", lambda: products)
    code = tmp_path / "code" / SITE
    (code / "node_modules" / "x").mkdir(parents=True)
    (code / "index.html").write_text("<h1>Dental</h1>", encoding="utf-8")
    (code / "style.css").write_text("h1{}", encoding="utf-8")
    (code / "node_modules" / "x" / "a.js").write_text("x", encoding="utf-8")
    (code / ".env").write_text("SECRET=1", encoding="utf-8")
    (code / "code_manifest.json").write_text('{"full_path": "/app/data/code"}', encoding="utf-8")
    for private in (".vercel/project.json", "docs/badges/coverage.svg", "docs/use-cases.md", ".github/workflows/ci.yml",
                    "LICENSE", "README.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md"):
        (code / private).parent.mkdir(parents=True, exist_ok=True)
        (code / private).write_text("{}", encoding="utf-8")
    (tmp_path / "p.png").write_bytes(PNG)
    shop = type("Shop", (), {"root": tmp_path, "code": code, "products": products})
    return shop


def _approve(shop, **over):
    args = {"title": "Dental lab", "description": "One page for a dental lab.", "price_usd": 4.99, "preview": shop.root / "p.png"}
    return site_shop.approve(SITE, **{**args, **over})


def _call(product, capability, **headers):
    return asyncio.run(invoke.invoke_capability_v1(
        product_id=product, capability_id=capability, body_input=headers.pop("body", {}), base_url="https://factory.example", **headers))


def _client():
    from web.backend.api.ai_market_sites import router

    app = FastAPI()
    app.include_router(router, prefix="/ai-market")
    return TestClient(app)


def test_nothing_is_listed_until_a_site_is_approved(shop):
    assert site_shop.capabilities() == [] and catalog.list_capabilities() == []


@pytest.mark.parametrize("path, text, reason", [
    ("backend/main.py", "x = 1", "server part"),
    ("index.html", '<img src="docs/gallery/hero.svg">', "docs/"),
    ("index.html", "<p>lorem ipsum</p>", "not finished"),
])
def test_what_a_buyer_could_not_use_is_refused(shop, path, text, reason):
    (shop.code / path).parent.mkdir(exist_ok=True)
    (shop.code / path).write_text(text, encoding="utf-8")
    with pytest.raises(site_shop.SiteShopError, match=reason):
        _approve(shop)
    assert site_shop.capabilities() == []


def test_the_archive_holds_the_site_and_nothing_private(shop):
    first, again = site_shop.build_archive(shop.code), site_shop.build_archive(shop.code)
    assert first == again
    names = zipfile.ZipFile(io.BytesIO(first)).namelist()
    assert sorted(names) == ["LICENSE.txt", "TEMPLATE-NOTICE.txt", "index.html", "style.css"]


def test_the_list_is_free_and_names_the_listing_that_sells_each_site(shop):
    record = _approve(shop)
    status, body, _ = _call(site_shop.LIST_PRODUCT_ID, site_shop.LIST_CAPABILITY_ID, body={"text": "x" * 9000})
    assert status == 200 and body["success"] and body["price_usd"] == 0 and body["receipt"]["payment_kind"] == "free"
    site = body["result"]["sites"][0]
    assert site["sha256"] == record["sha256"] and site["buy"] == {"product_id": SITE, "capability_id": "site.files@v1"}
    assert "samples" in body["result"]["notice"]
    assert _call(site_shop.LIST_PRODUCT_ID, site_shop.LIST_CAPABILITY_ID, body={"query": "dental page"})[1]["result"]["sites"]
    assert not _call(site_shop.LIST_PRODUCT_ID, site_shop.LIST_CAPABILITY_ID, body={"query": "yacht"})[1]["result"]["sites"]


def test_files_are_sold_not_given(shop):
    _approve(shop)
    status, body, headers = _call(SITE, site_shop.FILES_CAPABILITY_ID)
    assert status == 402 and body["payment_required"]["amount"] == "4.9900" and "download" not in json.dumps(body)
    assert _call(SITE, site_shop.FILES_CAPABILITY_ID, x_api_key="a guess")[0] == 402


def test_a_buyer_gets_the_approved_file_even_after_the_product_changed(shop):
    record = _approve(shop)
    (shop.code / "index.html").write_text("<h1>Changed later</h1>", encoding="utf-8")
    status, body, _ = _call(SITE, site_shop.FILES_CAPABILITY_ID, x_api_key="key-of-the-hub")
    answer = body["result"]
    assert status == 200 and body["success"]
    required = catalog.get_capability(SITE, site_shop.FILES_CAPABILITY_ID)["output_schema"]["required"]
    assert set(required) <= set(answer)
    got = _client().get(answer["download_url"].removeprefix("https://factory.example"))
    assert got.status_code == 200 and hashlib.sha256(got.content).hexdigest() == record["sha256"] == answer["sha256"]
    assert zipfile.ZipFile(io.BytesIO(got.content)).read("index.html") == b"<h1>Dental</h1>"


def test_a_link_cannot_be_forged_stretched_or_used_late(shop):
    _approve(shop)
    token = _call(SITE, site_shop.FILES_CAPABILITY_ID, x_api_key="key-of-the-hub")[1]["result"]["download_url"].rsplit("/", 1)[1]
    site, sha, expires, mac = token.split(".")
    assert site_shop.archive_for_token(token)
    assert site_shop.archive_for_token(token, now=int(expires) + 1) is None
    for bad in (f"{site}.{sha}.{int(expires) + 9}.{mac}", f"{site}.{'0' * 64}.{expires}.{mac}", f"{site}.{sha}.{expires}.x", "a.b", "é.b.c.d"):
        assert site_shop.archive_for_token(bad) is None, bad
        assert _client().get(f"/ai-market/sites/download/{bad}").status_code == 404


def test_a_damaged_archive_is_not_delivered(shop):
    record = _approve(shop)
    site_shop.archive_path(SITE, record["sha256"]).write_bytes(b"broken")
    _, body, _ = _call(SITE, site_shop.FILES_CAPABILITY_ID, x_api_key="key-of-the-hub")
    assert body["success"] is False and body["receipt"]["amount_usd"] == 0 and "download_url" not in body["result"]


def test_withdrawn_is_off_sale_and_sold_links_still_work(shop):
    _approve(shop)
    token = _call(SITE, site_shop.FILES_CAPABILITY_ID, x_api_key="key-of-the-hub")[1]["result"]["download_url"].rsplit("/", 1)[1]
    assert site_shop.withdraw(SITE) and not site_shop.withdraw(SITE)
    assert catalog.list_capabilities() == [] and site_shop.archive_for_token(token)
    assert _client().get(f"/ai-market/sites/{SITE}/preview.png").status_code == 404


def test_the_picture_is_public_while_the_site_is_on_sale(shop):
    assert _client().get(f"/ai-market/sites/{SITE}/preview.png").status_code == 404
    _approve(shop)
    got = _client().get(f"/ai-market/sites/{SITE}/preview.png")
    assert got.status_code == 200 and got.content == PNG


@pytest.mark.parametrize("site_id", ["../../etc", "prod-../x", "prod-zzzzzzzzzzzz"])
def test_unknown_products_are_refused(shop, site_id):
    with pytest.raises(site_shop.SiteShopError):
        site_shop.approve(site_id, title="t", description="d", price_usd=1)


def test_unfinished_pages_and_visitors_pages_are_refused(shop):
    (shop.code / "index.html").write_text("<p>Three benefit sections with supporting copy</p>", encoding="utf-8")
    with pytest.raises(site_shop.SiteShopError, match="not finished"):
        _approve(shop)
    (shop.code / "index.html").write_text("<p>ok</p>", encoding="utf-8")
    shop.products[SITE]["visitor_submission"] = True
    with pytest.raises(site_shop.SiteShopError, match="visitor"):
        _approve(shop)
    assert site_shop.capabilities() == []


def test_the_manifest_carries_the_listings_signed(shop):
    _approve(shop)
    manifest = catalog.build_manifest(base_url="https://factory.example")
    assert [t["capability_id"] for t in manifest["tools"]] == ["sites.list@v1", "site.files@v1"] and manifest["signature"]
