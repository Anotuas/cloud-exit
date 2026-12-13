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
                "missing": step["route"]["missing"],
                # Whether the models suit, not which ones they are.
                "fits": [
                    {"state": fit["state"], "devices": fit["count"]}
                    for fit in step["route"]["fits"]
                ],
                "ruled_out": len(step["ruled_out"]),
            }
            for step in report["plan"]["steps"]
        ],
        "leftovers": [item["integrations"] for item in report["plan"]["leftovers"]],
        "twins": len(report["plan"]["twins"]),
        "swap": {
            "offers": len(report["swap"]["offers"]),
            "matched": sorted(o["why"] for o in report["swap"]["offers"] if o["why"]),
            "targets": len(report["swap"]["targets"]),
            "done": len(report["swap"]["done"]),
        },
        "stuck": sorted({s["domain"] for s in report["plan"]["stuck"]}),
        "shutdowns": [item["id"] for item in report["shutdowns"]],
    }
