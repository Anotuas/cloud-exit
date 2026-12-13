"""Test helpers of Home Assistant, whichever package provides them.

Home Assistant publishes `pytest-homeassistant` itself since 2026. Older
versions are covered by `pytest-homeassistant-custom-component`.
"""

try:
    from pytest_homeassistant.common import (
        MockConfigEntry,
        MockModule,
        mock_integration,
    )
except ImportError:
    from pytest_homeassistant_custom_component.common import (
        MockConfigEntry,
        MockModule,
        mock_integration,
    )

__all__ = ["MockConfigEntry", "MockModule", "mock_integration"]
