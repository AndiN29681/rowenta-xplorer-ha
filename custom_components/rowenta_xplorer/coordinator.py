"""Local polling coordinator for the Rowenta X-plorer (Tuya 3.3)."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from datetime import timedelta
from typing import Any

import tinytuya

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_PROTOCOL_VERSION,
    DEFAULT_PROTOCOL_VERSION,
    DOMAIN,
    DP_COMM_RAW,
    SCAN_INTERVAL_SECONDS,
)

_LOGGER = logging.getLogger(__name__)

XplorerConfigEntry = ConfigEntry["XplorerCoordinator"]


def make_device(host: str, device_id: str, local_key: str,
                version: float = DEFAULT_PROTOCOL_VERSION) -> tinytuya.Device:
    dev = tinytuya.Device(device_id, host, local_key, version=version)
    dev.set_socketTimeout(5)
    dev.set_socketRetryLimit(2)
    return dev


def read_status(dev: tinytuya.Device) -> dict[str, Any]:
    """Blocking: return the dps dict or raise on a Tuya error."""
    result = dev.status()
    if not isinstance(result, dict) or "Error" in result:
        raise ConnectionError(f"{(result or {}).get('Error', 'no response')}")
    return result.get("dps", {})


class XplorerCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Holds the merged DP state and sends commands."""

    config_entry: XplorerConfigEntry

    def __init__(self, hass: HomeAssistant, entry: XplorerConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.device_id: str = entry.data[CONF_DEVICE_ID]
        self._device = make_device(
            entry.data[CONF_HOST],
            self.device_id,
            entry.data[CONF_LOCAL_KEY],
            entry.data.get(CONF_PROTOCOL_VERSION, DEFAULT_PROTOCOL_VERSION),
        )
        # tinytuya.Device is not thread-safe; serialise all access.
        self._lock = asyncio.Lock()
        self.data = {}
        # Learned from the map (image entity) or from room commands echoed on DP 127.
        self.map_id: int | None = None
        self.room_ids: list[int] = []

    def _merge(self, dps: dict) -> dict[str, Any]:
        """The robot only reports a subset of DPs per response; keep the rest."""
        new = {str(k): v for k, v in dps.items()}
        echo = new.get(DP_COMM_RAW)
        if isinstance(echo, str):
            try:
                for cmd in json.loads(base64.b64decode(echo)).get("data", {}).get("cmds", []):
                    if cmd.get("infoType") == 21023 and cmd.get("data", {}).get("mapId"):
                        self.map_id = int(cmd["data"]["mapId"])
            except (ValueError, TypeError, AttributeError):
                pass
        return {**(self.data or {}), **new}

    async def _async_update_data(self) -> dict[str, Any]:
        async with self._lock:
            try:
                dps = await self.hass.async_add_executor_job(read_status, self._device)
            except Exception as err:  # noqa: BLE001
                raise UpdateFailed(f"Robot not reachable: {err}") from err
        return self._merge(dps)

    async def async_set(self, values: dict[str, Any]) -> None:
        """Write one or more DPs, then refresh."""
        async with self._lock:
            def _send() -> Any:
                if len(values) == 1:
                    (dp, val), = values.items()
                    return self._device.set_value(int(dp), val)
                return self._device.set_multiple_values(
                    {int(k): v for k, v in values.items()}
                )

            try:
                result = await self.hass.async_add_executor_job(_send)
            except Exception as err:  # noqa: BLE001
                raise HomeAssistantError(f"Command failed: {err}") from err
        if isinstance(result, dict) and "Error" in result:
            raise HomeAssistantError(f"Command failed: {result['Error']}")
        if isinstance(result, dict) and result.get("dps"):
            self.async_set_updated_data(self._merge(result["dps"]))
        await self.async_request_refresh()
