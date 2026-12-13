"""Constants for Cloud Exit."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Final

DOMAIN: Final = "cloud_exit"
LOGGER = logging.getLogger(__package__)

UPDATE_INTERVAL: Final = timedelta(hours=1)

PANEL_URL: Final = "cloud-exit"
PANEL_ELEMENT: Final = "cloud-exit-panel"
PANEL_FILE: Final = "cloud-exit-panel.js"
STATIC_URL: Final = f"/{DOMAIN}_static/{PANEL_FILE}"
