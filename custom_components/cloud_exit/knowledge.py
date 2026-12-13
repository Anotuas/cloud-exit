"""Load and validate the bundled knowledge base.

The knowledge base is a plain JSON file shipped with the integration. It is
never downloaded at runtime. It is still validated on load, because community
contributions end up in it and its links are shown to administrators.
"""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol

KNOWLEDGE_FILE = Path(__file__).parent / "data" / "knowledge.json"

ALTERNATIVE_TYPES = ("core", "hacs", "server", "firmware", "radio", "hardware")
NEEDS = ("bluetooth", "esphome", "matter", "mqtt", "zigbee", "zwave")


def _https_url(value: Any) -> str:
    """Accept only absolute https links without credentials."""
    if not isinstance(value, str):
        raise vol.Invalid("expected a URL")
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or "@" in parts.netloc:
        raise vol.Invalid("expected an absolute https URL")
    return value


def _iso_date(value: Any) -> str:
    """Accept an ISO 8601 calendar date."""
    try:
        date.fromisoformat(value)
    except (TypeError, ValueError) as err:
        raise vol.Invalid("expected an ISO date") from err
    return value


_SLUG = vol.Match(r"^[a-z0-9_]+$")
_TEXT = vol.All(str, vol.Length(min=1, max=400))
_LOCALIZED = vol.Schema({vol.Required("en"): _TEXT, vol.Required("fr"): _TEXT})

_ALTERNATIVE = vol.Schema(
    {
        vol.Required("name"): vol.Any(_TEXT, _LOCALIZED),
        vol.Required("type"): vol.In(ALTERNATIVE_TYPES),
        vol.Required("url"): _https_url,
        vol.Required("effort"): vol.All(int, vol.Range(min=1, max=4)),
        vol.Required("needs"): [vol.In(NEEDS)],
        vol.Optional("kinds"): vol.All([_SLUG], vol.Length(min=1)),
        vol.Required("setup"): _LOCALIZED,
        vol.Required("limits"): vol.Any(None, _LOCALIZED),
        vol.Optional("domain"): _SLUG,
        vol.Optional("repo"): vol.Match(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$"),
    }
)

_REACH = vol.In(("local", "cloud"))
_CATEGORY = vol.Match(r"^[a-z0-9_]+(\.[a-z0-9_]+)?$")

# What is behind a bridge such as MQTT. Every condition given has to match.
_BRIDGE = vol.Schema(
    {
        vol.Required("name"): _TEXT,
        vol.Required("through"): vol.All([_SLUG], vol.Length(min=1)),
        vol.Optional("identifier"): _TEXT,
        vol.Optional("app"): _TEXT,
        vol.Optional("manufacturer"): _TEXT,
        vol.Optional("parent"): _TEXT,
        vol.Required("reach"): vol.In(("local", "cloud", "unknown", "brand")),
        vol.Optional("integration"): _SLUG,
        vol.Optional("source"): _https_url,
    }
)

_SCHEMA = vol.Schema(
    {
        vol.Required("schema"): 1,
        vol.Required("updated"): _iso_date,
        vol.Required("ignored"): [_SLUG],
        vol.Required("online_by_nature"): [_SLUG],
        vol.Required("online_categories"): [_CATEGORY],
        vol.Required("corrections"): {_SLUG: _REACH},
        vol.Required("watchers"): {
            vol.Required("categories"): [_CATEGORY],
            vol.Required("domains"): [_SLUG],
        },
        vol.Required("bridges"): [_BRIDGE],
        vol.Required("entry_rules"): {
            _SLUG: {
                vol.Required("key"): _SLUG,
                vol.Exclusive("in", "test"): vol.All([str], vol.Length(min=1)),
                vol.Exclusive("present", "test"): True,
                vol.Required("then"): _REACH,
                vol.Required("else"): _REACH,
            }
        },
        vol.Required("alternatives"): {_SLUG: _ALTERNATIVE},
        vol.Required("integrations"): {
            _SLUG: {
                # For what is not an integration, such as an app.
                vol.Optional("name"): _TEXT,
                vol.Required("alternatives"): [_SLUG],
                vol.Optional("note"): _LOCALIZED,
            }
        },
        vol.Required("shutdowns"): [
            {
                vol.Required("id"): _SLUG,
                vol.Required("date"): _iso_date,
                vol.Required("integrations"): vol.All([_SLUG], vol.Length(min=1)),
                vol.Optional("match"): {
                    vol.Optional("manufacturer"): [str],
                    vol.Optional("model_or_name"): [str],
                },
                vol.Required("title"): _LOCALIZED,
                vol.Required("text"): _LOCALIZED,
                vol.Required("source"): _https_url,
            }
        ],
    }
)


def validate_knowledge(raw: Any) -> dict[str, Any]:
    """Validate the structure and the cross references."""
    knowledge: dict[str, Any] = _SCHEMA(raw)
    for domain, info in knowledge["integrations"].items():
        for alternative in info["alternatives"]:
            if alternative not in knowledge["alternatives"]:
                raise vol.Invalid(f"{domain}: unknown alternative {alternative}")
    for bridge in knowledge["bridges"]:
        if "integration" in bridge and (
            bridge["integration"] not in knowledge["integrations"]
        ):
            raise vol.Invalid(f"{bridge['name']}: unknown integration")
    return knowledge


def load_knowledge(path: Path = KNOWLEDGE_FILE) -> dict[str, Any]:
    """Read the knowledge base from disk. Call it in the executor."""
    return validate_knowledge(json.loads(path.read_text(encoding="utf-8")))
