"""Config flow: app login (fetches local key) or manual entry."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_EMAIL, CONF_HOST, CONF_NAME, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .cloud import DeviceInfo, TuyaApiError, XplorerCloud
from .const import CONF_DEVICE_ID, CONF_LOCAL_KEY, CONF_PRODUCT_ID, DOMAIN
from .coordinator import make_device, read_status

_LOGGER = logging.getLogger(__name__)


def _cloud_discover(email: str, password: str) -> list[DeviceInfo]:
    api = XplorerCloud()
    api.login(email, password)
    return [d for d in api.discover() if d.local_key]


def _cloud_check_map(email: str, password: str, device_id: str) -> None:
    api = XplorerCloud()
    api.login(email, password)
    api.storage_config(device_id)


class XplorerOptionsFlow(OptionsFlow):
    """Map: store the app account so the map can be fetched from the cloud."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input.get(CONF_EMAIL, "").strip()
            password = user_input.get(CONF_PASSWORD, "")
            if not email:  # empty e-mail → map off
                return self.async_create_entry(data={})
            if not password:
                password = self.config_entry.options.get(CONF_PASSWORD, "")
            try:
                await self.hass.async_add_executor_job(
                    _cloud_check_map, email, password, self.config_entry.data[CONF_DEVICE_ID]
                )
            except TuyaApiError as err:
                errors["base"] = "invalid_auth" if err.code == "USER_PASSWD_WRONG" else "cloud_error"
            except OSError:
                errors["base"] = "cannot_connect_cloud"
            else:
                return self.async_create_entry(data={CONF_EMAIL: email, CONF_PASSWORD: password})

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Optional(CONF_EMAIL, description={
                    "suggested_value": self.config_entry.options.get(CONF_EMAIL, "")}): str,
                vol.Optional(CONF_PASSWORD): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            }),
            errors=errors,
        )


class XplorerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> XplorerOptionsFlow:
        return XplorerOptionsFlow()

    def __init__(self) -> None:
        self._devices: dict[str, DeviceInfo] = {}
        self._chosen: DeviceInfo | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=["cloud", "manual"])

    # ── App login ───────────────────────────────────────────
    async def async_step_cloud(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                devices = await self.hass.async_add_executor_job(
                    _cloud_discover, user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                )
            except TuyaApiError as err:
                errors["base"] = "invalid_auth" if err.code == "USER_PASSWD_WRONG" else "cloud_error"
                _LOGGER.warning("Cloud login failed: %s", err)
            except OSError:
                errors["base"] = "cannot_connect_cloud"
            else:
                if not devices:
                    errors["base"] = "no_devices"
                else:
                    self._devices = {d.dev_id: d for d in devices}
                    if len(devices) == 1:
                        self._chosen = devices[0]
                        return await self.async_step_host()
                    return await self.async_step_pick()

        return self.async_show_form(
            step_id="cloud",
            data_schema=vol.Schema({
                vol.Required(CONF_EMAIL): str,
                vol.Required(CONF_PASSWORD): str,
            }),
            errors=errors,
        )

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._chosen = self._devices[user_input[CONF_DEVICE_ID]]
            return await self.async_step_host()
        return self.async_show_form(
            step_id="pick",
            data_schema=vol.Schema({
                vol.Required(CONF_DEVICE_ID): vol.In(
                    {k: f"{d.name} ({k})" for k, d in self._devices.items()}
                )
            }),
        )

    async def async_step_host(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._chosen is not None
        errors: dict[str, str] = {}
        if user_input is not None:
            return await self._async_finish(
                user_input[CONF_HOST], self._chosen.dev_id, self._chosen.local_key,
                self._chosen.name or "Rowenta X-plorer", self._chosen.product_id, "host", errors,
            )
        return self.async_show_form(
            step_id="host",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            description_placeholders={"name": self._chosen.name},
            errors=errors,
        )

    # ── Manual ──────────────────────────────────────────────
    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._async_finish(
                user_input[CONF_HOST], user_input[CONF_DEVICE_ID].strip(),
                user_input[CONF_LOCAL_KEY].strip(), user_input[CONF_NAME], "", "manual", errors,
            )
            if result is not None:
                return result
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema({
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_DEVICE_ID): str,
                vol.Required(CONF_LOCAL_KEY): str,
                vol.Optional(CONF_NAME, default="Rowenta X-plorer"): str,
            }),
            errors=errors,
        )

    # ── Shared ──────────────────────────────────────────────
    async def _async_finish(self, host: str, device_id: str, local_key: str, name: str,
                            product_id: str, step_id: str,
                            errors: dict[str, str]) -> ConfigFlowResult | None:
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_LOCAL_KEY: local_key})

        dev = make_device(host, device_id, local_key)
        try:
            await self.hass.async_add_executor_job(read_status, dev)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Local connection to %s failed: %s", host, err)
            errors["base"] = "cannot_connect"
            if step_id == "host":
                return self.async_show_form(
                    step_id="host",
                    data_schema=vol.Schema({vol.Required(CONF_HOST, default=host): str}),
                    description_placeholders={"name": name},
                    errors=errors,
                )
            return None

        return self.async_create_entry(
            title=name,
            data={
                CONF_HOST: host,
                CONF_DEVICE_ID: device_id,
                CONF_LOCAL_KEY: local_key,
                CONF_PRODUCT_ID: product_id,
            },
        )
