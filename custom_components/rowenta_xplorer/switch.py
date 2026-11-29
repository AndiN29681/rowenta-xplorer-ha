"""Switch entities."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DP_AUTO_BOOST, DP_DND, DP_Y_MOP
from .controls import XplorerSwitch
from .coordinator import XplorerConfigEntry


async def async_setup_entry(hass: HomeAssistant, entry: XplorerConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    c = entry.runtime_data
    async_add_entities([
        XplorerSwitch(c, "do_not_disturb", DP_DND),
        XplorerSwitch(c, "auto_boost", DP_AUTO_BOOST),
        XplorerSwitch(c, "y_mop", DP_Y_MOP),
    ])
