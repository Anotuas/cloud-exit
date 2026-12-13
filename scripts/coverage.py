"""List what Cloud Exit misses, starting with what most homes use.

Maintainers only: it reads the public usage statistics of Home Assistant and the
manifests of the community integrations. Run it where Home Assistant is
installed, to look at gaps by popularity rather than by what your own home has.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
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
SYSTEM = ("entity", "hardware", "helper", "system", "virtual")
COMMUNITY = 300


def fetch(url: str) -> Any:
    """Read a public JSON file."""
    request = Request(url, headers={"User-Agent": "coverage-script"})
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def community_manifest(domain: str, repository: str | None) -> dict[str, Any] | None:
    """Read the manifest of a community integration, if it can be found."""
    for path in (f"custom_components/{domain}/manifest.json", "manifest.json"):
        try:
            return fetch(f"https://raw.githubusercontent.com/{repository}/HEAD/{path}")
        except URLError, ValueError:
            continue
    return None


def main() -> None:
    """Print the gaps, the most common first."""
    knowledge = load_knowledge()
    components = Path(homeassistant.__file__).parent / "components"
    manifests = {
        path.parent.name: json.loads(path.read_text())
        for path in components.glob("*/manifest.json")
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
            lambda domain: community_manifest(domain, repositories.get(domain)), popular
        )
        for domain, manifest in zip(popular, found, strict=True):
            if manifest and domain not in manifests:
                manifests[domain] = manifest
                usage[domain] = installs[domain]

    gaps: dict[str, list[tuple[int, str]]] = {
        "Left out, check that it brings no device": [],
        "Connection not known": [],
        "Cloud, without any alternative": [],
    }
    left_out, not_known, no_route = gaps.values()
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
    for title, items in gaps.items():
        print(f"\n## {title}")
        for count, domain in sorted(items, reverse=True)[:30]:
            print(f"{count:>8}  {domain}")


if __name__ == "__main__":
    main()
