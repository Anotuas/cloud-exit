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

from .fit import plain

KNOWLEDGE_FILE = Path(__file__).parent / "data" / "knowledge.json"

ALTERNATIVE_TYPES = (
    "setting",
    "core",
    "hacs",
    "server",
    "firmware",
    "radio",
    "hardware",
)
RADIOS = ("matter", "zigbee", "zwave")
_LISTS = ("yes", "no", "firmware")
NEEDS = ("bluetooth", "esphome", "infrared", "matter", "mqtt", "zigbee", "zwave")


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

# A model, or the start of one when it ends with "*".
_MODEL = vol.All(_TEXT, vol.Match(r"^[A-Za-z0-9][\w .+/()-]+\*?$"))
_MODELS = vol.All([_MODEL], vol.Length(min=1))

# The models that a local way suits, as published by the people who make it.
_FITS = vol.All(
    vol.Schema(
        {
            vol.Required("source"): _https_url,
            vol.Optional("yes"): _MODELS,
            vol.Optional("no"): _MODELS,
            # The first firmware that works.
            vol.Optional("firmware"): {_MODEL: vol.Match(r"^\d+(\.\d+)+$")},
            # What to check when the model is not listed, or not known.
            vol.Required("about"): _LOCALIZED,
        }
    ),
    vol.Any(*({vol.Required(key): object, vol.Extra: object} for key in _LISTS)),
)

_ALTERNATIVE = vol.Schema(
    {
        vol.Required("name"): vol.Any(_TEXT, _LOCALIZED),
        vol.Required("type"): vol.In(ALTERNATIVE_TYPES),
        vol.Required("url"): _https_url,
        vol.Required("effort"): vol.All(int, vol.Range(min=1, max=4)),
        vol.Required("needs"): [vol.In(NEEDS)],
        # The kinds of devices it is for. Any kind when left out.
        vol.Optional("roles"): vol.All([_SLUG], vol.Length(min=1)),
        vol.Optional("not_for"): vol.All([_SLUG], vol.Length(min=1)),
        # Comes after these ones in a plan.
        vol.Optional("after"): vol.All([_SLUG], vol.Length(min=1)),
        # Used by many brands, so finding one on the network is not enough.
        vol.Optional("shared"): True,
        vol.Optional("warning"): _LOCALIZED,
        # What to search for in a shop, and what to check before buying. With
        # `radios`, the words come from the kind of device and from the home.
        vol.Exclusive("search", "shop"): _LOCALIZED,
        vol.Exclusive("radios", "shop"): vol.All([vol.In(RADIOS)], vol.Length(min=1)),
        vol.Optional("check"): _LOCALIZED,
        vol.Required("setup"): _LOCALIZED,
        vol.Required("limits"): vol.Any(None, _LOCALIZED),
        vol.Optional("fits"): _FITS,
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

# What a device is for, from its entities. The first match wins.
_KIND = vol.Match(r"^[a-z_]+(\.[a-z0-9_]+)?$")
_ROLE = vol.Schema(
    {
        vol.Required("id"): _SLUG,
        vol.Required("kinds"): vol.All([_KIND], vol.Length(min=1)),
        vol.Required("categories"): [_CATEGORY],
        vol.Required("replace"): [_SLUG],
        # Connections that make no sense for it: a boiler has no remote control.
        vol.Optional("not_by"): [vol.In(NEEDS)],
        vol.Optional("search"): _LOCALIZED,
        vol.Optional("check"): _LOCALIZED,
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
                # False when the local mode is more than a setting.
                vol.Optional("mode"): False,
            }
        },
        vol.Required("roles"): vol.All([_ROLE], vol.Length(min=1)),
        vol.Required("appliance_categories"): [_CATEGORY],
        vol.Required("equipment"): {
            vol.Required(need): {
                vol.Required("buy"): bool,
                vol.Required("name"): _LOCALIZED,
                vol.Required("text"): _LOCALIZED,
                vol.Required("url"): _https_url,
                vol.Optional("search"): _LOCALIZED,
                vol.Optional("check"): _LOCALIZED,
            }
            for need in NEEDS
        },
        # Where to look for what has to be bought. The words are added at the end.
        vol.Required("shop"): {
            vol.Required("name"): _TEXT,
            vol.Required("default"): _https_url,
            vol.Required("countries"): {vol.Match(r"^[A-Z]{2}$"): _https_url},
        },
        vol.Required("alternatives"): {_SLUG: _ALTERNATIVE},
        vol.Required("integrations"): {
            _SLUG: {
                # For what is not an integration, such as an app.
                vol.Optional("name"): _TEXT,
                vol.Required("alternatives"): [_SLUG],
                # Alternatives that only suit some of the devices of this brand.
                vol.Optional("only"): {_SLUG: vol.All([_SLUG], vol.Length(min=1))},
                # What the model says about a device, when its entities mislead.
                vol.Optional("models"): {_SLUG: _MODELS},
                vol.Optional("note"): _LOCALIZED,
                # The kinds of devices that the note is about. All when left out.
                vol.Optional("note_roles"): vol.All([_SLUG], vol.Length(min=1)),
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
    known = knowledge["alternatives"].keys()
    roles = {role["id"] for role in knowledge["roles"]}
    used = {
        domain: {*info["alternatives"], *info.get("only", {})}
        for domain, info in knowledge["integrations"].items()
    }
    used |= {role["id"]: set(role["replace"]) for role in knowledge["roles"]}
    used |= {
        key: set(item.get("after", ()))
        for key, item in knowledge["alternatives"].items()
    }
    for place, alternatives in used.items():
        if unknown := alternatives - known:
            raise vol.Invalid(f"{place}: unknown alternative {min(unknown)}")
    covered = [
        item.get(field, ())
        for item in knowledge["alternatives"].values()
        for field in ("roles", "not_for")
    ]
    covered += [
        names
        for info in knowledge["integrations"].values()
        for names in (
            *info.get("only", {}).values(),
            info.get("note_roles", ()),
            info.get("models", ()),
        )
    ]
    if unknown := {name for names in covered for name in names} - roles:
        raise vol.Invalid(f"unknown role {min(unknown)}")
    for key, item in knowledge["alternatives"].items():
        listed = [
            plain(m) for name in _LISTS for m in item.get("fits", {}).get(name, ())
        ]
        if twice := {model for model in listed if listed.count(model) > 1}:
            raise vol.Invalid(f"{key}: {min(twice)} is listed twice")
    for bridge in knowledge["bridges"]:
        if "integration" in bridge and (
            bridge["integration"] not in knowledge["integrations"]
        ):
            raise vol.Invalid(f"{bridge['name']}: unknown integration")
    return knowledge


def load_knowledge(path: Path = KNOWLEDGE_FILE) -> dict[str, Any]:
    """Read the knowledge base from disk. Call it in the executor."""
    return validate_knowledge(json.loads(path.read_text(encoding="utf-8")))
