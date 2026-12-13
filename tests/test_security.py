"""Guards for the promises made in SECURITY.md."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import re

import pytest

COMPONENT = Path(__file__).parent.parent / "custom_components" / "cloud_exit"
PYTHON_FILES = sorted(COMPONENT.glob("**/*.py"))

NETWORK = {
    "aiohttp", "ftplib", "http", "httpx", "paramiko", "requests", "smtplib",
    "socket", "ssl", "subprocess", "telnetlib", "urllib3", "websockets",
}  # fmt: skip
WRITES = {
    "async_call", "async_create_entry", "async_create_task_internal",
    "async_delete", "async_remove_device", "async_save", "async_set",
    "async_update_device", "async_update_entity", "async_update_entity_options",
    "async_update_entry", "call", "unlink", "write_bytes", "write_text",
}  # fmt: skip
# One module may write, and only this: names and rooms, and its own journal.
ALLOWED = {
    "swap.py": {"async_save", "async_update_device", "async_update_entity"},
    "config_flow.py": {"async_create_entry"},
}


def test_no_third_party_requirement() -> None:
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    assert manifest["requirements"] == []


@pytest.mark.parametrize("path", PYTHON_FILES, ids=lambda p: p.name)
def test_no_network_no_write_no_dynamic_code(path: Path) -> None:
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in NETWORK
        elif isinstance(node, ast.ImportFrom) and not node.level:
            assert (node.module or "").split(".")[0] not in NETWORK
            assert "aiohttp_client" not in (node.module or "")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                allowed = ALLOWED.get(path.name, set())
                assert node.func.attr not in WRITES - allowed, node.func.attr
            elif isinstance(node.func, ast.Name):
                assert node.func.id not in {"eval", "exec", "compile", "open"}


def test_exchanging_devices_removes_nothing() -> None:
    """The only thing that can be deleted is the journal of Cloud Exit."""
    source = (COMPONENT / "swap.py").read_text()
    assert re.findall(r"(\w[\w.]*)\.async_remove\w*", source) == ["self._store"]


def test_every_command_is_for_administrators() -> None:
    source = (COMPONENT / "websocket_api.py").read_text()
    commands = [
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.AsyncFunctionDef) and node.name.startswith("ws_")
    ]
    assert {node.name for node in commands} == {
        "ws_report", "ws_check", "ws_swap", "ws_undo",
    }  # fmt: skip
    for node in commands:
        assert "require_admin" in [ast.unparse(d)[-13:] for d in node.decorator_list]


def test_panel_cannot_inject_html_or_reach_the_network() -> None:
    source = (COMPONENT / "frontend" / "cloud-exit-panel.js").read_text()
    code = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    code = re.sub(r"^\s*//.*$", "", code, flags=re.MULTILINE)
    assert "customElements.define(" in code  # The whole file is still there.
    for forbidden in (
        "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write",
        "unsafeHTML", "eval(", "new Function", "fetch(", "XMLHttpRequest",
        "WebSocket(", "sendBeacon", "EventSource", "import(", "@import",
        "localStorage", "callService", "callApi", "fetchWithAuth",
    ):  # fmt: skip
        assert forbidden not in code, forbidden
    # The only addresses are this project's, opened by the user.
    assert set(re.findall(r"https?://[^\s\"'`$]+", code)) <= {
        "https://github.com/Anotuas/cloud-exit",
        "https://github.com/Anotuas/cloud-exit/issues/new",
    }
