"""Button entities (consumable counter resets)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONSUMABLE_RESET, DP_FILTER, DP_MAIN_BRUSH, DP_MATERIAL_RESET, DP_SIDE_BRUSH
from .controls import XplorerButton
from .coordinator import XplorerConfigEntry


async def async_setup_entry(hass: HomeAssistant, entry: XplorerConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    c = entry.runtime_data
    async_add_entities([
        XplorerButton(c, f"reset_{key}", DP_MATERIAL_RESET, CONSUMABLE_RESET[dp])
        for key, dp in (("side_brush", DP_SIDE_BRUSH), ("main_brush", DP_MAIN_BRUSH),
                        ("filter", DP_FILTER))
    ])
