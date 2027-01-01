"""A repair that goes out as one call is shown the files it must change, and edits that miss are asked for again."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import MagicMock

import pytest

from agents.dev_edits import apply_edits
from core.repair_batches import current_files_note, files_for_one_call
from web.backend.services.duplicate_module_check import strip_orphan_tailwind_classnames

PAGE = ('<!DOCTYPE html>\n<html><head><link rel="stylesheet" href="style.css"></head><body>\n'
        '<h1><span id="typed"></span><span class="cursor">▌</span></h1>\n'
        '<p>“Our denial rate dropped from 18% to 2%. It’s like magic.”</p>\n'
        '<details><summary>Is it compliant with HIPAA?</summary><p>Absolutely.</p></details>\n</body></html>\n')


@pytest.fixture
def page(tmp_path):
    root = tmp_path / "code" / "prod-abcdef123456"
    (root / "node_modules").mkdir(parents=True)
    (root / "index.html").write_text(PAGE, encoding="utf-8")
    (root / "style.css").write_text(".cursor { animation: blink 1s; }\n", encoding="utf-8")
    (root / "code_manifest.json").write_text("{}", encoding="utf-8")
    (root / "node_modules" / "x.js").write_text("x", encoding="utf-8")
    return root


def _edit(find, replace):
    return {"path": "index.html", "find": find, "replace": replace}


def test_the_named_file_is_shown_or_a_small_tree_whole(page):
    assert list(files_for_one_call(page, "Edit index.html in place.")) == ["index.html"]
    assert list(files_for_one_call(page, "Remove the promise.")) == ["index.html", "style.css"]
    assert files_for_one_call(page / "missing", "x") == {} and current_files_note({}) == ""
    assert PAGE in current_files_note({"index.html": PAGE})


def test_a_big_tree_is_shown_up_to_the_budget(page, monkeypatch):
    monkeypatch.setenv("AIFACTORY_ATTACH_FILE_CHARS", "4000")
    (page / "app.js").write_text("x" * 3990, encoding="utf-8")
    assert list(files_for_one_call(page, "Remove the promise.")) == ["index.html", "style.css"]


def test_typographic_quotes_do_not_make_an_edit_miss(page):
    _, changed, problems = apply_edits(
        page, [_edit('"Our denial rate dropped from 18% to 2%. It\'s like magic."', "Sample review.")],
        log=MagicMock(), product_id="p")
    assert changed == ["index.html"] and problems == [] and "<p>Sample review.</p>" in (page / "index.html").read_text("utf-8")


def test_two_lookalike_places_are_still_refused(page):
    (page / "index.html").write_text("<p>It’s</p><p>It‘s</p>", encoding="utf-8")
    _, changed, problems = apply_edits(page, [_edit("It's", "x")], log=MagicMock(), product_id="p")
    assert changed == [] and len(problems) == 1


def test_an_edit_already_made_is_not_a_problem(page):
    edit = _edit("<p>Absolutely.</p>", "<p>Describe your own data protection.</p>")
    for _ in range(2):
        _, _, problems = apply_edits(page, [edit], log=MagicMock(), product_id="p")
        assert problems == []


def test_a_class_the_page_styles_itself_is_not_stripped(page):
    (page / "index.html").write_text(PAGE.replace('class="cursor"', 'class="cursor flex"'), encoding="utf-8")
    strip_orphan_tailwind_classnames(page, ["index.html"])
    assert 'class="cursor"' in (page / "index.html").read_text("utf-8")


def _developer(page, answers, monkeypatch):
    from agents.base_agent import AgentInput
    from agents.dev import DeveloperAgent

    monkeypatch.setenv("AIFACTORY_DATA_ROOT", str(page.parent.parent))
    agent = DeveloperAgent(MagicMock())
    prompts = []

    async def generate(prompt, **kwargs):
        prompts.append(prompt + kwargs.get("system_prompt", ""))
        return json.dumps(answers[min(len(prompts), len(answers)) - 1])

    monkeypatch.setattr(agent, "_generate", generate)
    request = AgentInput("t", page.name, "developer", {
        "product_id": page.name, "idea": "A page", "delivery_profile": "marketing_landing", "operator_reopen": True,
        "qa_gate_blocked": True, "admin_instructions": "Edit index.html in place: remove the HIPAA promise and the 18% figure."})
    return asyncio.run(agent.execute(request)), prompts


def test_the_developer_sees_the_page_and_is_asked_again_for_what_missed(page, monkeypatch):
    first = {"edits": [_edit("<summary>Is it compliant with HIPAA?</summary>", "<summary>How is data protected?</summary>"),
                       _edit("<p>Our denial rate fell a lot.</p>", "<p>Sample review.</p>")]}
    second = {"edits": [_edit("“Our denial rate dropped from 18% to 2%. It’s like magic.”", "Sample review.")]}
    output, prompts = _developer(page, [first, second], monkeypatch)
    assert output.success, output.error
    assert "Is it compliant with HIPAA?" in prompts[0] and "1 of your edits did not apply" in prompts[1]
    assert "How is data protected?" in prompts[1]  # the second call sees the file as the first one left it
    text = (page / "index.html").read_text("utf-8")
    assert "HIPAA" not in text and "18%" not in text and 'class="cursor"' in text and len(prompts) == 2


def test_it_asks_again_only_once(page, monkeypatch):
    missing = {"edits": [_edit("<p>Absolutely.</p>", "<p>Yours to describe.</p>"), _edit("nowhere on the page", "x")]}
    output, prompts = _developer(page, [missing], monkeypatch)
    assert output.success and len(prompts) == 2
