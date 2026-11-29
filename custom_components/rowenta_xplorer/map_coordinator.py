"""Fetches the map from Tuya cloud storage and renders it to PNG."""

from __future__ import annotations

import logging
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .cloud import TuyaApiError, XplorerCloud, presigned_url
from .const import DOMAIN, DP_STATE
from .coordinator import XplorerConfigEntry, XplorerCoordinator
from .map import MapData, MapError, decode_layout, decode_route, render_png

_LOGGER = logging.getLogger(__name__)

INTERVAL_ACTIVE = timedelta(seconds=30)
INTERVAL_IDLE = timedelta(minutes=15)
ACTIVE_STATES = {
    "sweep", "mop", "pointing", "areaing", "totaling", "curpointing", "selectroom",
    "remotectl", "tocharge",
}
SESSION_ERRORS = {"USER_SESSION_INVALID", "USER_SESSION_LOSS"}


@dataclass
class MapImage:
    png: bytes
    data: MapData
    updated: datetime


class MapFetcher:
    """Blocking helper (runs in the executor). Keeps session + storage creds."""

    def __init__(self, email: str, password: str, device_id: str) -> None:
        self._email = email
        self._password = password
        self._device_id = device_id
        self._api: XplorerCloud | None = None
        self._storage: dict | None = None
        self._storage_until = 0.0

    def _login(self) -> None:
        self._api = XplorerCloud()
        self._api.login(self._email, self._password)
        self._storage = None

    def _ensure_storage(self) -> dict:
        if self._api is None:
            self._login()
        if self._storage is None or time.time() > self._storage_until:
            try:
                st = self._api.storage_config(self._device_id)
            except TuyaApiError as err:
                if err.code not in SESSION_ERRORS:
                    raise
                self._login()
                st = self._api.storage_config(self._device_id)
            self._storage = st
            exp = st.get("expiration", "")
            try:
                until = datetime.strptime(exp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                self._storage_until = until.timestamp() - 600
            except ValueError:
                self._storage_until = time.time() + 3600
        return self._storage

    def _get(self, rel: str) -> bytes:
        st = self._ensure_storage()
        prefix = (st.get("pathConfig") or {}).get("common", "")
        url = presigned_url(
            f"{prefix}/{rel}", st["ak"], st["sk"], st["token"],
            st.get("bucket", "ty-eu-storage-permanent"), st.get("region", "tuyaeu.com"),
        )
        with urllib.request.urlopen(url, timeout=20) as resp:
            return resp.read()

    def fetch(self) -> MapImage:
        try:
            lay = self._get("layout/lay.bin")
        except urllib.error.HTTPError as err:
            if err.code != 403:
                raise
            self._storage = None  # credentials expired early → retry once
            lay = self._get("layout/lay.bin")
        data = decode_layout(lay)
        try:
            data.route = decode_route(self._get("route/rou.bin"))
        except (urllib.error.HTTPError, MapError) as err:
            _LOGGER.debug("No route: %s", err)
        return MapImage(png=render_png(data), data=data, updated=datetime.now(timezone.utc))


class XplorerMapCoordinator(DataUpdateCoordinator[MapImage]):
    config_entry: XplorerConfigEntry

    def __init__(self, hass: HomeAssistant, entry: XplorerConfigEntry,
                 device: XplorerCoordinator) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN}_map",
                         update_interval=INTERVAL_IDLE)
        self._device = device
        self._fetcher = MapFetcher(entry.options[CONF_EMAIL], entry.options[CONF_PASSWORD],
                                   device.device_id)
        self._was_active = False
        entry.async_on_unload(device.async_add_listener(self._device_updated))

    @callback
    def _device_updated(self) -> None:
        active = (self._device.data or {}).get(DP_STATE) in ACTIVE_STATES
        self.update_interval = INTERVAL_ACTIVE if active else INTERVAL_IDLE
        if active != self._was_active:
            self._was_active = active
            # refresh right away when cleaning starts or ends
            self.hass.async_create_task(self.async_request_refresh())

    async def _async_update_data(self) -> MapImage:
        try:
            img = await self.hass.async_add_executor_job(self._fetcher.fetch)
            self._device.map_id = img.data.map_id or self._device.map_id
            self._device.room_ids = img.data.room_ids
            return img
        except TuyaApiError as err:
            raise UpdateFailed(f"Cloud error: {err}") from err
        except (OSError, MapError) as err:
            raise UpdateFailed(f"Map not available: {err}") from err
