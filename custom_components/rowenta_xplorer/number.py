"""Number entities."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DP_VOLUME
from .controls import XplorerNumber
from .coordinator import XplorerConfigEntry


async def async_setup_entry(hass: HomeAssistant, entry: XplorerConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([XplorerNumber(entry.runtime_data, "volume", DP_VOLUME, 0, 10)])
