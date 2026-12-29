"""Tests for deriving the card instruction form from the JSON Schema."""

import json
from pathlib import Path

import pytest

import skillcard
from skillcard import card_form, read_schema, schema_version, word_lists

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schema"


def test_schema_version_reads_the_current_schema() -> None:
    """The schema version matches the latest pointer."""
    assert schema_version() == (SCHEMA_DIR / "card/latest").read_text(encoding="utf-8").strip()


@pytest.mark.parametrize("version", [None, "", " ", 13])
def test_schema_version_rejects_missing_or_invalid_versions(monkeypatch, version) -> None:
    """A missing or invalid schema version raises an error."""
    monkeypatch.setattr(skillcard, "read_schema", lambda: {"version": version})
    with pytest.raises(ValueError, match="card.schema.json has no version"):
        schema_version()


def test_display_card_form() -> None:
    """Display the card form derived from the current schema."""
    print(json.dumps(card_form(read_schema()), indent=2, ensure_ascii=False))


def test_card_form_matches_the_existing_template() -> None:
    """The schema produces the same card form as the existing template."""
    schema = json.loads((SCHEMA_DIR / "card/1.3.0/card.schema.json").read_text(encoding="utf-8"))
    template = json.loads((SCHEMA_DIR / "card-template.json").read_text(encoding="utf-8"))
    fits = template["card"]["what_it_needs"]["compatibility"]["fits"]
    fits["agent_skills_specification"] = fits.pop("Agent Skills specification")
    fits["claude_code"] = fits.pop("Claude Code")

    assert card_form(schema) == template["card"]


def test_word_lists_are_derived_from_schema_enumerations() -> None:
    """Fixed word lists use schema paths and leave out generic fallback words."""
    lists = word_lists(read_schema())

    assert lists["what_it_does.outputs[].kind"] == [
        "information",
        "recommendation",
        "action",
    ]
    assert lists["what_it_touches.network_access[].sends[]"] == [
        "credential",
        "location",
        "user content",
        "file content",
        "query text",
    ]
    assert lists["which_files.files[].kind"] == ["script", "document", "data", "binary"]


def test_card_form_rejects_an_array_with_unsupported_alternatives() -> None:
    """Unsupported array alternatives raise an error."""
    schema = {
        "type": "object",
        "properties": {
            "items": {
                "anyOf": [
                    {"type": "array", "items": {"type": "string", "description": "item"}},
                    {"type": "object", "properties": {}},
                ]
            }
        },
    }

    with pytest.raises(ValueError, match="unsupported array alternatives"):
        card_form(schema)
