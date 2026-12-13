"""Check the knowledge base against GitHub. For maintainers and CI only.

Home Assistant never runs this script. It makes sure that every project we
recommend still exists, is not archived and really is local.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

KNOWLEDGE = (
    Path(__file__).parent.parent / "custom_components/cloud_exit/data/knowledge.json"
)
API = "https://api.github.com/"


def get(path: str) -> Any:
    """Read from the GitHub API."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "knowledge-check",
    }
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    request = Request(API + quote(path, safe="/?=."), headers=headers)
    for last in (False, False, True):
        try:
            with urlopen(request, timeout=30) as reply:
                return json.load(reply)
        except HTTPError:
            raise
        except OSError:  # A dropped connection says nothing about the project.
            if last:
                raise
            time.sleep(2)
    return None


def manifest(repo: str, path: str) -> dict[str, Any]:
    """Read a manifest from a repository."""
    return json.loads(base64.b64decode(get(f"repos/{repo}/contents/{path}")["content"]))


def check(item: dict[str, Any], hybrid: set[str]) -> str | None:
    """Return what is wrong with an alternative."""
    repo, domain = item.get("repo"), item.get("domain")
    if repo:
        info = get(f"repos/{repo}")
        if info["archived"]:
            return "archived"
        if info["full_name"].lower() != repo.lower():
            return f"moved to {info['full_name']}"
        if item["type"] == "hacs" and domain:
            root = json.loads(
                base64.b64decode(get(f"repos/{repo}/contents/hacs.json")["content"])
            )
            folder = (
                "" if root.get("content_in_root") else f"custom_components/{domain}/"
            )
            found = manifest(repo, f"{folder}manifest.json")
            local = found.get("iot_class", "").startswith(("local", "assumed"))
            if not local and domain not in hybrid:
                return f"iot_class is {found.get('iot_class')}"
    elif item["type"] == "core" and domain:
        found = manifest(
            "home-assistant/core", f"homeassistant/components/{domain}/manifest.json"
        )
        if not re.match("local|assumed", found.get("iot_class", "")):
            return f"iot_class is {found.get('iot_class')}"
    return None


def main() -> int:
    """Check every alternative."""
    problems = 0
    knowledge = json.loads(KNOWLEDGE.read_text(encoding="utf-8"))
    alternatives = knowledge["alternatives"]
    # These offer both, so their manifest may say "cloud".
    hybrid = set(knowledge["entry_rules"])
    for key, item in alternatives.items():
        try:
            problem = check(item, hybrid)
        except HTTPError as err:
            problem = f"HTTP {err.code}"
        if problem:
            problems += 1
            print(f"{key}: {problem}")
    print(f"{len(alternatives)} alternatives checked, {problems} to review")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
