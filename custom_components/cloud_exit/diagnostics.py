"""Diagnostics for Cloud Exit, without device, area or automation names."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import CloudExitConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: CloudExitConfigEntry
) -> dict[str, Any]:
    """Return figures that are safe to attach to a public issue."""
    report = entry.runtime_data.data
    return {
        "score": report["score"],
        "counts": report["counts"],
        "knowledge_updated": report["knowledge_updated"],
        "integrations": [
            {
                "domain": item["domain"],
                "custom": item["custom"],
                "devices": item["devices"],
                "automations": item["automations"],
                "alternatives": item["alternatives"],
            }
            for item in report["integrations"]
        ],
        "paths": report["paths"],
        "plan": [
            {
                "id": step["id"],
                "roles": step["roles"],
                "devices": len(step["devices"]),
                "score": step["score"],
                "automations_left": step["automations_left"],
                "found": len(step["route"]["found"]),
            }
            for step in report["plan"]["steps"]
        ],
        "stuck": sorted({s["domain"] for s in report["plan"]["stuck"]}),
        "shutdowns": [item["id"] for item in report["shutdowns"]],
    }
