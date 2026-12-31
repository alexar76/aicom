"""The contract reviewer's guides say the same thing in five languages, with the app's own button names."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "desktop-integrations" / "freelance-contract-reviewer"
LANGUAGES = {"en": "English", "ru": "Русский", "es": "Español", "fr": "Français", "zh": "简体中文"}
GUIDES = {code: APP / "docs" / ("user-guide.md" if code == "en" else f"user-guide.{code}.md") for code in LANGUAGES}
PAGES = [APP / "README.md", *sorted((APP / "docs").glob("*.md"))]


def guide(code: str) -> str:
    return GUIDES[code].read_text(encoding="utf-8")


def pack(code: str) -> dict[str, str]:
    return json.loads((APP / "language-packs" / f"{code}.json").read_text(encoding="utf-8"))


def glossary_rows() -> list[dict[str, str]]:
    text = (ROOT / "docs" / "localization-glossary.md").read_text(encoding="utf-8")
    section = text.split("## Contract checker terms", 1)[1].split("\n## ", 1)[0]
    rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in section.splitlines() if line.startswith("| ")]
    header, *body = rows
    return [dict(zip([h.lower() for h in header], row)) for row in body]


def outline(text: str) -> list[str]:
    """The order of headings, table rows, list items and code fences, without their words."""
    kinds = {"#": "heading", "|": "row", "-": "item", "`": "fence"}
    marks = []
    for line in text.splitlines():
        if re.match(r"\d+\. ", line):
            marks.append("step")
        elif line[:1] in kinds and (line[0] != "-" or line.startswith("- ")):
            marks.append(kinds[line[0]] + (str(len(line) - len(line.lstrip("#"))) if line[0] == "#" else ""))
    return marks


@pytest.mark.parametrize("code", [c for c in LANGUAGES if c != "en"])
def test_a_translation_has_the_structure_of_the_english_guide(code):
    assert outline(guide(code)) == outline(guide("en"))
    placeholders = re.compile(r"\[[A-Z]+_1\]")
    assert placeholders.findall(guide(code)) == placeholders.findall(guide("en"))


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_guide_is_written_in_its_language(code):
    cyrillic = len(re.findall(r"[А-Яа-яЁё]", guide(code).replace("Русский", "")))
    chinese = len(re.findall(r"[一-鿿]", guide(code).replace("简体中文", "")))
    assert (cyrillic > 500, chinese > 500) == (code == "ru", code == "zh")
    assert code == "ru" or cyrillic == 0
    assert code == "zh" or chinese == 0


@pytest.mark.parametrize("code", LANGUAGES)
def test_every_button_named_in_a_guide_exists_in_the_app(code):
    texts = set(pack(code).values())
    named = [b for b in re.findall(r"\*\*(.+?)\*\*", guide(code), re.S) if b != LANGUAGES[code] and b[-1] not in ".。"]
    assert len(named) >= 12
    assert [b for b in named if b not in texts] == []
    for key in ("needWallet", "noLibrary", "readEncoding", "readType"):
        assert f"| {pack(code)[key]} |" in guide(code), key


def test_the_packs_hold_the_same_texts():
    parameters = re.compile(r"\{\w+\}")
    english = pack("en")
    for code in LANGUAGES:
        assert pack(code).keys() == english.keys(), code
        for key, text in pack(code).items():
            assert set(parameters.findall(text)) == set(parameters.findall(english[key])), (code, key)


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_guide_uses_the_words_of_the_glossary(code):
    rows = glossary_rows()
    assert len(rows) >= 10
    words = re.sub(r"\s+", " ", guide(code).lower())
    if code == "zh":
        words = words.replace(" ", "")
    missing = []
    for row in rows:
        term = re.sub(r"\(.*?\)", "", row[code]).strip().lower()
        # Russian, Spanish and French change the ends of words, so the beginning of each word is compared.
        stems = [w if len(w) < 5 else w[: max(4, len(w) - 3)] for w in re.findall(r"[\w-]+", term)]
        if code == "en":
            stems = [w for w in stems if w != "to"]
        if not re.search(r"\w*\W+".join(map(re.escape, stems)), words):
            missing.append(row[code])
    assert missing == []


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.name)
def test_nothing_is_promised_as_anonymous_or_enclaved(path):
    text = path.read_text(encoding="utf-8").lower()
    assert not re.search(r"аноним|anónim|anonym|匿名|контракт", text)
    if "enclave" in text:
        assert re.search(r"no enclave|aucune enclave|ningún enclave", text)


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.name)
def test_links_and_pictures_resolve(path):
    for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
        if target.startswith("http"):
            continue
        name, _, anchor = target.partition("#")
        assert (path.parent / name).exists(), target
        if anchor:
            headings = re.findall(r"^#+ (.+)$", (path.parent / name).read_text(encoding="utf-8"), re.M)
            assert anchor in [re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in headings], target


@pytest.mark.parametrize("code", LANGUAGES)
def test_each_guide_links_to_the_other_four(code):
    first = guide(code).split("## ", 1)[0]
    assert set(re.findall(r"\((user-guide[^)]*)\)", first)) == {g.name for c, g in GUIDES.items() if c != code}


def test_the_sdk_page_shows_the_calls_of_the_app():
    page = (APP / "docs" / "sdk-integration.md").read_text(encoding="utf-8")
    code = (APP / "lib" / "src" / "contract_check.dart").read_text(encoding="utf-8")
    for call in ("intent: 'freelance contract clause library'", "category: 'legal'", "'clauses': [", "'text': "):
        assert call in page and call in code, call
    shown = re.search(r"final key in const \[(.+?)\]", code)[1]
    for key in re.findall(r"'(\w+)'", shown):
        assert f"`{key}`" in page, key
    lists = re.findall(r"output\['(\w+)'\]", code)
    assert ", ".join(f"`{name}`" for name in lists) in page


def test_the_generator_leaves_the_guides_alone():
    source = (ROOT / "scripts" / "bootstrap_desktop_product_docs.py").read_text(encoding="utf-8")
    entry = source.split('"freelance-contract-reviewer": {', 1)[1].split("\n    },", 1)[0]
    assert '"own_guide": True' in entry
