"""Select entities."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CLEAN_MODES, DP_CLEAN_MODE, DP_WATER, WATER_MODES
from .controls import XplorerSelect
from .coordinator import XplorerConfigEntry


async def async_setup_entry(hass: HomeAssistant, entry: XplorerConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    c = entry.runtime_data
    async_add_entities([
        XplorerSelect(c, "water_mode", DP_WATER, WATER_MODES),
        XplorerSelect(c, "clean_mode", DP_CLEAN_MODE, CLEAN_MODES),
    ])
