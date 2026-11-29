"""Base entity."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PRODUCT_ID, DOMAIN
from .coordinator import XplorerCoordinator


class XplorerEntity(CoordinatorEntity[XplorerCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: XplorerCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_id}_{key}"
        entry = coordinator.config_entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_id)},
            name=entry.title,
            manufacturer="Rowenta",
            model="X-plorer Serie 75/95",
            model_id=entry.data.get(CONF_PRODUCT_ID) or None,
        )

    def dp(self, dp: str) -> Any:
        return (self.coordinator.data or {}).get(dp)
