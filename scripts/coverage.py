"""List what Cloud Exit misses, starting with what most homes use.

Maintainers only: it reads the public usage statistics of Home Assistant and the
manifests of the community integrations. Run it where Home Assistant is
installed, to look at gaps by popularity rather than by what your own home has.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

import homeassistant

sys.path.insert(0, str(Path(__file__).parents[1]))

from custom_components.cloud_exit.engine import Reach, classify
from custom_components.cloud_exit.knowledge import load_knowledge

ANALYTICS = "https://analytics.home-assistant.io"
CATALOG = "https://data-v2.hacs.xyz/integration/data.json"
RAW = "https://raw.githubusercontent.com"
SYSTEM = ("entity", "hardware", "helper", "system", "virtual")
COMMUNITY = 300


def read(url: str) -> str:
    """Read a public text file."""
    request = Request(url, headers={"User-Agent": "coverage-script"})
    with urlopen(request, timeout=60) as response:
        return response.read().decode()


def fetch(url: str) -> Any:
    """Read a public JSON file."""
    return json.loads(read(url))


def community(domain: str, repository: str | None) -> tuple[dict[str, Any], str] | None:
    """Read the manifest and the setup code of a community integration."""
    for folder in (f"custom_components/{domain}/", ""):
        base = f"{RAW}/{repository}/HEAD/{folder}"
        try:
            found = fetch(f"{base}manifest.json")
        except URLError, ValueError:
            continue
        try:
            return found, read(f"{base}config_flow.py")
        except URLError, ValueError:
            return found, ""
    return None


def has_two_modes(code: str) -> bool:
    """Tell whether the setup of an integration mentions both connections."""
    words = {
        word
        for name in re.findall(r"\b\w*(?:cloud|local|lan)\w*\b", code.lower())
        for word in name.split("_")
    }
    return "cloud" in words and not words.isdisjoint({"local", "lan"})


def main() -> None:
    """Print the gaps, the most common first."""
    knowledge = load_knowledge()
    components = Path(homeassistant.__file__).parent / "components"
    manifests = {
        path.parent.name: json.loads(path.read_text())
        for path in components.glob("*/manifest.json")
    }
    code = {
        path.parent.name: path.read_text()
        for path in components.glob("*/config_flow.py")
    }
    usage = dict(fetch(f"{ANALYTICS}/current_data.json")["integrations"])

    installs = {
        domain: item.get("total", 0)
        for domain, item in fetch(f"{ANALYTICS}/custom_integrations.json").items()
    }
    repositories = {i.get("domain"): i["full_name"] for i in fetch(CATALOG).values()}
    popular = sorted(installs, key=installs.get, reverse=True)[:COMMUNITY]
    with ThreadPoolExecutor(12) as pool:
        found = pool.map(
            lambda domain: community(domain, repositories.get(domain)), popular
        )
        for domain, item in zip(popular, found, strict=True):
            if item and domain not in manifests:
                manifests[domain], code[domain] = item
                usage[domain] = installs[domain]

    gaps: dict[str, list[tuple[int, str]]] = {
        "Left out, check that it brings no device": [],
        "Connection not known": [],
        "Cloud, without any alternative": [],
        "May have a local and a cloud mode, without a rule": [],
    }
    left_out, not_known, no_route, two_modes = gaps.values()
    for domain, manifest in manifests.items():
        count = usage.get(domain, 0)
        reach = classify(domain, manifest, knowledge)
        listed = domain in knowledge["ignored"]
        if manifest.get("integration_type") in SYSTEM:
            continue
        if reach is Reach.IGNORED and not listed:
            left_out.append((count, domain))
        elif reach is Reach.UNKNOWN:
            not_known.append((count, domain))
        elif reach is Reach.CLOUD and domain not in knowledge["integrations"]:
            no_route.append((count, domain))
        if (
            reach in (Reach.CLOUD, Reach.LOCAL)
            and domain not in knowledge["entry_rules"]
            and has_two_modes(code.get(domain, ""))
        ):
            two_modes.append((count, domain))
    for title, items in gaps.items():
        print(f"\n## {title}")
        for count, domain in sorted(items, reverse=True)[:30]:
            print(f"{count:>8}  {domain}")


if __name__ == "__main__":
    main()
