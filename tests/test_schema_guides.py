"""Tests for the filling guides that belong to each schema version."""

from pathlib import Path

from skillcard import schema_version_dir

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schema"


def test_the_active_schema_version_folder_comes_from_latest() -> None:
    """The schema, its prose spec and its guides all resolve through the latest pointer."""
    latest = (SCHEMA_DIR / "card/latest").read_text(encoding="utf-8").strip()
    assert schema_version_dir() == SCHEMA_DIR / "card" / latest


def test_each_schema_version_has_its_own_guides() -> None:
    """Every schema version keeps a complete set of filling guides beside its schema."""
    for version in ("1.2.0", "1.3.0"):
        guides = sorted((SCHEMA_DIR / "card" / version / "guides").glob("*-filling-guide.md"))
        assert len(guides) == 7


def test_the_version_guide_matches_its_schema_version() -> None:
    """The v1.2 guide describes the earlier hash rule, not the v1.3 symbol-link rule."""
    v12 = (SCHEMA_DIR / "card/1.2.0/guides/version-filling-guide.md").read_text(encoding="utf-8")
    v13 = (SCHEMA_DIR / "card/1.3.0/guides/version-filling-guide.md").read_text(encoding="utf-8")
    assert "skill-tree-v2" not in v12
    assert "skill-tree-v2" in v13
