"""build_seo_landings — graceful when courses/catalog.yaml is absent (trimmed GitHub mirror)."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_seo_landings as bsl  # noqa: E402


def test_load_courses_without_catalog_file(tmp_path, monkeypatch):
    monkeypatch.setattr(bsl, "CATALOG", tmp_path / "missing-catalog.yaml")
    # The SEO mirror's courses.yaml is the second source _load_courses reads.
    monkeypatch.setattr(bsl, "SEO_COURSES", tmp_path / "missing-seo-courses.yaml")
    monkeypatch.setattr(bsl, "ROOT", tmp_path)
    assert bsl._load_courses() == []


def test_build_oracles_skips_when_oracles_ts_missing(monkeypatch):
    monkeypatch.setattr(bsl, "ORACLES_TS", Path("/nonexistent/oracles.ts"))
    assert bsl._build_oracles("https://example.test", {}) == []


def test_build_learn_skips_when_no_courses(monkeypatch):
    monkeypatch.setattr(bsl, "_load_courses", lambda: [])
    assert bsl._build_learn("https://example.test", {}) == []


def test_pages_mirror_canonical_points_at_modeldev_not_github_io():
    cfg = {"default_base_url": "https://modeldev.modelmarket.dev", "brand": {}}
    pages = "https://alexar76.github.io/aicom"
    head = bsl._meta_head(
        base=pages,
        path="/learn/",
        title="Learn",
        description="Courses copied from modeldev.",
        cfg=cfg,
    )
    assert 'rel="canonical" href="https://modeldev.modelmarket.dev/learn/"' in head
    assert 'property="og:url" content="https://modeldev.modelmarket.dev/learn/"' in head
    assert 'hreflang="ru" href="https://modeldev.modelmarket.dev/ru/learn/"' in head
    assert f'href="{pages}/shared/seo.css' in head
    encyclopedia = bsl._meta_head(
        base=pages,
        path="/encyclopedia/ru/",
        title="Encyclopedia",
        description="A copy of the modeldev encyclopedia.",
        cfg=cfg,
        hreflang=False,
    )
    assert 'rel="canonical" href="https://modeldev.modelmarket.dev/encyclopedia/ru/"' in encyclopedia
    assert bsl._root_canonical_origin(pages) == "https://ecosystem.modelmarket.dev"
    assert bsl._root_canonical_origin("https://modeldev.modelmarket.dev") == "https://modeldev.modelmarket.dev"
