"""Generate Skill Cards, documentation cards for agent skills."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

__version__ = "0.1.0.dev0"

# The name of the rule that turns the files of a skill into one hash. A hash is only compared
# with a hash made by the same rule. The rule itself is described in identify.py.
HASH_SCHEME = "skill-tree-v2"

# The sections of a card in the order of the schema, with the titles the schema gives them.
SECTIONS = {
    "what_it_does": "Overview",
    "what_it_needs": "Requirements",
    "what_it_touches": "Permissions",
    "what_is_known": "Checks and Evaluations",
    "who_stands_behind_it": "Ownership",
    "which_files": "Version",
    "about_this_card": "About this card",
}

# A field or slot that holds nothing carries one of these words and is never left blank.
#   none          nothing of this kind exists
#   not declared  the sources that were read do not say
#   not examined  nobody looked
#   unknown       the sources cannot answer
EMPTY_WORDS = ("none", "not declared", "not examined", "unknown")


def read_json(path: Path) -> dict:
    """Read one record of a run folder."""
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> None:
    """Write one record of a run folder as indented JSON."""
    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8")


def schema_dir() -> Path:
    """Return the ``schema/`` folder of this checkout, with the versioned card schemas."""
    folder = Path(__file__).resolve().parents[2] / "schema"
    if not (folder / "card" / "latest").is_file():
        raise FileNotFoundError(
            "the schema folder was not found, the pipeline runs from a checkout of the repository"
        )
    return folder


def schema_version_dir() -> Path:
    """Return the folder of the current card schema, its prose spec and its guides."""
    card_dir = schema_dir() / "card"
    version = (card_dir / "latest").read_text(encoding="utf-8").strip()
    return card_dir / version


def read_schema() -> dict:
    """Read the current card schema, the one place that writes down the shape of ``card.json``."""
    return read_json(schema_version_dir() / "card.schema.json")


def schema_version() -> str:
    """Return the version declared by the current card schema."""
    version = read_schema().get("version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("card.schema.json has no version")
    return version


def supported_schemas() -> tuple[str, ...]:
    """Return the schema names accepted by the pipeline."""
    return ("Skill Card v1.2", schema_version())


def _resolve_ref(slot: dict, defs: dict) -> dict:
    while "$ref" in slot:
        ref = slot["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/$defs/"):
            raise ValueError(f"unsupported schema reference {ref}")
        target = defs.get(ref.removeprefix("#/$defs/"))
        if not isinstance(target, dict):
            raise TypeError(f"unknown schema definition {ref}")
        slot = {**target, **{key: value for key, value in slot.items() if key != "$ref"}}
    return slot


def card_form(schema: dict) -> dict:
    """Derive the card's nested instruction form from its JSON Schema."""
    defs = schema.get("$defs", {})

    def form(slot: dict) -> object:
        slot = _resolve_ref(slot, defs)
        if slot.get("type") == "object":
            return {key: form(value) for key, value in slot["properties"].items()}

        alternatives = slot.get("anyOf", [])
        arrays = [item for item in alternatives if item.get("type") == "array"]
        if slot.get("type") == "array":
            arrays = [slot]
        if arrays:
            if len(arrays) != 1 or any(
                item.get("type") != "array" and item.get("$ref") != "#/$defs/empty_word"
                for item in alternatives
            ):
                raise ValueError("unsupported array alternatives in card schema")
            items = arrays[0]["items"]
            return [form(item) for item in items["oneOf"]] if "oneOf" in items else [form(items)]

        if "description" not in slot:
            raise ValueError("card schema slot has no instruction")

        return slot["description"]

    if schema.get("type") != "object":
        raise ValueError("card schema must describe an object")
    return {key: form(value) for key, value in schema["properties"].items()}


def word_lists(schema: dict) -> dict[str, list[str]]:
    """Derive the fixed word lists for the model from the schema's enum values."""
    lists: dict[str, list[str]] = {}
    defs = schema.get("$defs", {})

    def visit(slot: dict, path: str) -> None:
        slot = _resolve_ref(slot, defs)
        if "enum" in slot:
            words = [word for word in slot["enum"] if word != "other" and word not in EMPTY_WORDS]
            if words:
                lists[path] = words
            return
        if slot.get("type") == "object":
            for key, child in slot["properties"].items():
                visit(child, f"{path}.{key}" if path else key)
            return
        alternatives = [slot] if slot.get("type") == "array" else slot.get("anyOf", [])
        for alternative in alternatives:
            if alternative.get("type") == "array":
                visit(alternative["items"], f"{path}[]")

    if schema.get("type") != "object":
        raise ValueError("card schema must describe an object")
    for key, value in schema["properties"].items():
        visit(value, key)
    return lists


def read_frontmatter(text: str) -> dict:
    """Return the frontmatter of a SKILL.md as a dictionary, empty when there is none.

    The loader builds only text, lists and dictionaries. Scalars stay text as the author
    wrote them, so a version such as 1.10 is not read as a number.
    """
    lines = text.lstrip("﻿").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        return {}
    try:
        data = yaml.load("\n".join(lines[1:end]), Loader=yaml.BaseLoader)
    except (yaml.YAMLError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


def quoted(value: object, empty: str = "not declared") -> str:
    """Return a frontmatter value as the author wrote it, or the empty word when it is absent."""
    return value.strip() if isinstance(value, str) and value.strip() else empty
