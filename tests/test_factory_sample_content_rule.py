"""New products keep their reviews and logo strips, but the factory is told to mark them as samples, not invent customers."""

from pathlib import Path

from agents import dev_delivery

ROOT = Path(__file__).resolve().parents[1]


def _landing_instructions() -> str:
    source = Path(dev_delivery.__file__).read_text(encoding="utf-8")
    start = source.index("=== MUST SHIP")
    return source[start:source.index("=== SVG & VECTOR", start)]


def test_the_developer_is_told_to_mark_sample_content():
    text = _landing_instructions()
    assert "Sample content is marked as sample" in text
    for word in ("YOUR LOGO", "a rating", "HIPAA", "hello@example.com"):
        assert word in text, word


def test_the_architect_and_the_marketing_agent_follow_the_same_rule():
    prompts = ROOT / "agents" / "prompts"
    assert "Social proof marked as sample content" in (prompts / "architect_role_prompt.md").read_text(encoding="utf-8")
    assert "invented customers, quotes, results" in (prompts / "marketing_system_prompt.md").read_text(encoding="utf-8")


def test_no_product_card_carries_a_rating_nobody_gave():
    source = (ROOT / "web" / "backend" / "api" / "products.py").read_text(encoding="utf-8")
    assert '"rating": None' in source and '"rating": 4.5' not in source
