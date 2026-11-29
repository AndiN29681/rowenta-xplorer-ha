"""Vacuum entity."""

from __future__ import annotations

import time
from typing import Any

import voluptuous as vol

from homeassistant.components.vacuum import (
    StateVacuumEntity,
    VacuumActivity,
    VacuumEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    DOMAIN,
    DP_CHARGE,
    DP_CLEAN,
    DP_CMD,
    DP_FAN,
    DP_FAULT,
    DP_PAUSE,
    DP_SEEK,
    DP_STATE,
    FAN_MODES,
    fault_codes,
    room_clean_command,
)
from .coordinator import XplorerConfigEntry
from .entity import XplorerEntity

SERVICE_CLEAN_ROOMS = "clean_rooms"

STATE_TO_ACTIVITY = {
    "sweep": VacuumActivity.CLEANING,
    "mop": VacuumActivity.CLEANING,
    "pointing": VacuumActivity.CLEANING,
    "areaing": VacuumActivity.CLEANING,
    "totaling": VacuumActivity.CLEANING,
    "curpointing": VacuumActivity.CLEANING,
    "selectroom": VacuumActivity.CLEANING,
    "remotectl": VacuumActivity.CLEANING,
    "pause": VacuumActivity.PAUSED,
    "tocharge": VacuumActivity.RETURNING,
    "chargring": VacuumActivity.DOCKED,
    "fullcharge": VacuumActivity.DOCKED,
    "idle": VacuumActivity.IDLE,
    "dormant": VacuumActivity.IDLE,
    "fault": VacuumActivity.ERROR,
}


async def async_setup_entry(hass: HomeAssistant, entry: XplorerConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([XplorerVacuum(entry.runtime_data)])
    entity_platform.async_get_current_platform().async_register_entity_service(
        SERVICE_CLEAN_ROOMS,
        {
            vol.Required("rooms"): vol.All(cv.ensure_list, [vol.All(vol.Coerce(int), vol.Range(min=1, max=126))]),
            vol.Optional("map_id"): vol.Coerce(int),
        },
        "async_clean_rooms",
    )


class XplorerVacuum(XplorerEntity, StateVacuumEntity):
    _attr_name = None  # use device name
    _attr_fan_speed_list = FAN_MODES
    _attr_supported_features = (
        VacuumEntityFeature.START
        | VacuumEntityFeature.PAUSE
        | VacuumEntityFeature.STOP
        | VacuumEntityFeature.RETURN_HOME
        | VacuumEntityFeature.FAN_SPEED
        | VacuumEntityFeature.LOCATE
        | VacuumEntityFeature.STATE
        | VacuumEntityFeature.SEND_COMMAND
    )

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "vacuum")

    @property
    def activity(self) -> VacuumActivity | None:
        return STATE_TO_ACTIVITY.get(self.dp(DP_STATE))

    @property
    def fan_speed(self) -> str | None:
        return self.dp(DP_FAN)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "robot_state": self.dp(DP_STATE),
            "faults": fault_codes(self.dp(DP_FAULT)),
            "map_id": self.coordinator.map_id,
            "rooms": self.coordinator.room_ids,
        }

    async def async_clean_rooms(self, rooms: list[int], map_id: int | None = None) -> None:
        """Clean the given room (segment) IDs, as shown on the map."""
        map_id = map_id or self.coordinator.map_id
        if not map_id:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="map_id_unknown")
        known = self.coordinator.room_ids
        unknown = [r for r in rooms if known and r not in known]
        if unknown:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="unknown_rooms",
                translation_placeholders={"rooms": ", ".join(map(str, unknown)),
                                          "known": ", ".join(map(str, known))})
        await self.coordinator.async_set(
            {DP_CMD: room_clean_command(map_id, list(dict.fromkeys(rooms)), int(time.time() * 1000))})

    async def async_start(self) -> None:
        if self.dp(DP_STATE) == "pause":
            await self.coordinator.async_set({DP_PAUSE: False})
        else:
            await self.coordinator.async_set({DP_CLEAN: True})

    async def async_pause(self) -> None:
        await self.coordinator.async_set({DP_PAUSE: True})

    async def async_stop(self, **kwargs: Any) -> None:
        await self.coordinator.async_set({DP_CLEAN: False})

    async def async_return_to_base(self, **kwargs: Any) -> None:
        await self.coordinator.async_set({DP_CHARGE: True})

    async def async_locate(self, **kwargs: Any) -> None:
        await self.coordinator.async_set({DP_SEEK: True})

    async def async_set_fan_speed(self, fan_speed: str, **kwargs: Any) -> None:
        await self.coordinator.async_set({DP_FAN: fan_speed})

    async def async_send_command(self, command: str, params: dict[str, Any] | list[Any] | None = None,
                                 **kwargs: Any) -> None:
        """`set_dp` with params {"dp": 104, "value": "smart"} – for experiments."""
        if command != "set_dp" or not isinstance(params, dict) or "dp" not in params:
            raise HomeAssistantError('Use command "set_dp" with params {"dp": <id>, "value": <v>}')
        await self.coordinator.async_set({str(params["dp"]): params.get("value")})
