"""Binary sensors."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DP_MOP_INSTALLED
from .controls import XplorerBinarySensor
from .coordinator import XplorerConfigEntry


async def async_setup_entry(hass: HomeAssistant, entry: XplorerConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([XplorerBinarySensor(entry.runtime_data, "mop_installed", DP_MOP_INSTALLED)])
