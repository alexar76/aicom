"""Project Pages (/aicom/) must prefix atlas CSS/JS or the landing renders unstyled."""
from __future__ import annotations

import tempfile
from pathlib import Path

from scripts.build_ecosystem_atlas import build


def _assert_no_bare_ecosystem_atlas(html: str) -> None:
    assert 'href="/ecosystem-atlas/' not in html
    assert 'src="/ecosystem-atlas/' not in html


def test_github_project_pages_prefix_atlas_assets():
    with tempfile.TemporaryDirectory(prefix="atlas-pages-") as tmp:
        out = Path(tmp)
        build(out, "https://alexar76.github.io/aicom")
        html = (out / "index.html").read_text()
        assert 'href="/aicom/ecosystem-atlas/assets/site.css' in html
        assert 'src="/aicom/ecosystem-atlas/assets/scene.js' in html
        assert '<link rel="canonical" href="https://ecosystem.modelmarket.dev/">' in html
        assert '<meta property="og:url" content="https://ecosystem.modelmarket.dev/">' in html
        ru = (out / "ru" / "index.html").read_text()
        assert '<link rel="canonical" href="https://ecosystem.modelmarket.dev/ru/">' in ru
        _assert_no_bare_ecosystem_atlas(html)
        assert (out / "ecosystem-atlas/assets/site.css").is_file()
        assert (out / "ecosystem-atlas/assets/scene.js").is_file()


def test_github_project_pages_language_switcher_keeps_base_and_preference():
    """Switcher must target /aicom/… and must not forever fight navigator.language."""
    with tempfile.TemporaryDirectory(prefix="atlas-lang-") as tmp:
        out = Path(tmp)
        build(out, "https://alexar76.github.io/aicom")
        ru = (out / "ru" / "index.html").read_text()
        assert 'href="/aicom/" lang="en"' in ru
        assert 'href="/aicom/ru/" lang="ru"' in ru
        assert 'href="/aicom/es/" lang="es"' in ru
        assert 'href="/aicom/fr/" lang="fr"' in ru
        assert 'href="/aicom/zh/" lang="zh"' in ru
        assert "aicom-ecosystem-lang" in ru
        assert "localStorage.getItem(key)" in ru
        # Once a choice (or deep locale) is stored, do not redirect away.
        assert "if(stored)" in ru and "return;" in ru
        assert "if(c!=='en')" in ru


def test_apex_host_keeps_root_absolute_atlas_assets():
    with tempfile.TemporaryDirectory(prefix="atlas-apex-") as tmp:
        out = Path(tmp)
        build(out, "https://ecosystem.modelmarket.dev")
        html = (out / "index.html").read_text()
        assert 'href="/ecosystem-atlas/assets/site.css' in html
        assert 'src="/ecosystem-atlas/assets/scene.js' in html
        assert 'href="/aicom/' not in html
        assert '<link rel="canonical" href="https://ecosystem.modelmarket.dev/">' in html
        assert "aicom-ecosystem-lang" in html
