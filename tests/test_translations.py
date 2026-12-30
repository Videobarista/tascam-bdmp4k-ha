"""The translations are complete, and every error the integration raises has a text."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

import pytest

INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "tascam_bdmp4k_ha"

# strings.json points to a text it already has with a reference, as hassfest asks;
# translations/en.json, which Home Assistant reads, holds the text itself.
REFERENCE = re.compile(r"^\[%key:component::tascam_bdmp4k_ha::(.+)%\]$")


def _load(name: str) -> dict[str, Any]:
    return json.loads((INTEGRATION / name).read_text(encoding="utf-8"))


def _texts(data: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """Return all texts by their full key."""
    texts: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            texts |= _texts(value, f"{prefix}{key}.")
        else:
            texts[f"{prefix}{key}"] = value
    return texts


def _resolve(data: dict[str, Any], strings: dict[str, Any]) -> dict[str, Any]:
    """Return the data with every reference replaced by the text it points to."""
    resolved: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            resolved[key] = _resolve(value, strings)
        elif match := REFERENCE.match(value):
            target: Any = strings
            for part in match.group(1).split("::"):
                target = target[part]
            assert isinstance(target, str), value
            assert not REFERENCE.match(target), f"{value} points to another reference"
            resolved[key] = target
        else:
            resolved[key] = value
    return resolved


def _english() -> dict[str, Any]:
    """Return strings.json with its references resolved."""
    strings = _load("strings.json")
    return _resolve(strings, strings)


def test_strings_use_references() -> None:
    """The reconfigure step points to the texts of the user step instead of copying them."""
    reconfigure = _load("strings.json")["config"]["step"]["reconfigure"]
    prefix = "[%key:component::tascam_bdmp4k_ha::config::step::user"
    for kind in ("data", "data_description"):
        for field, text in reconfigure[kind].items():
            assert text == f"{prefix}::{kind}::{field}%]"


def test_english_equals_strings() -> None:
    """Home Assistant reads translations/en.json; strings.json is its source."""
    assert _load("translations/en.json") == _english()


@pytest.mark.parametrize("language", ["nl"])
def test_translation_is_complete(language: str) -> None:
    """A translation has the same keys and placeholders as the English texts."""
    english = _texts(_english())
    translated = _texts(_load(f"translations/{language}.json"))
    assert translated.keys() == english.keys()
    for key, text in english.items():
        assert re.findall(r"{\w+}", translated[key]) == re.findall(r"{\w+}", text), key
        assert not REFERENCE.match(translated[key]), key


def test_every_exception_is_translated() -> None:
    """The translation keys in the code are exactly those in strings.json."""
    code = "".join(
        (INTEGRATION / name).read_text(encoding="utf-8")
        for name in ("entity.py", "media_player.py")
    )
    used = set(re.findall(r'(?:\bkey|translation_key)\s*=\s*"(\w+)"', code))
    assert used == set(_load("strings.json")["exceptions"])
