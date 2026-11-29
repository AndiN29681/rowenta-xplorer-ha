"""Map image entity (only when map credentials are configured in the options)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.image import ImageEntity
from homeassistant.const import CONF_EMAIL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import XplorerConfigEntry
from .entity import XplorerEntity
from .map_coordinator import XplorerMapCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: XplorerConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    if not entry.options.get(CONF_EMAIL):
        return
    map_coord = XplorerMapCoordinator(hass, entry, entry.runtime_data)
    await map_coord.async_refresh()
    async_add_entities([XplorerMapImage(hass, entry.runtime_data, map_coord)])


class XplorerMapImage(XplorerEntity, ImageEntity):
    _attr_translation_key = "map"
    _attr_content_type = "image/png"

    def __init__(self, hass: HomeAssistant, device, map_coord: XplorerMapCoordinator) -> None:
        XplorerEntity.__init__(self, device, "map")
        ImageEntity.__init__(self, hass)
        self._map = map_coord

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._map.async_add_listener(self._map_updated))
        self._map_updated()

    @callback
    def _map_updated(self) -> None:
        if self._map.data is not None:
            self._attr_image_last_updated = self._map.data.updated
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return self._map.last_update_success and self._map.data is not None

    async def async_image(self) -> bytes | None:
        return self._map.data.png if self._map.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self._map.data:
            return None
        d = self._map.data.data
        return {
            "map_id": d.map_id,
            "rooms": d.room_ids,
            "forbidden_zones": len(d.forbidden),
            "route_points": len(d.route),
        }
