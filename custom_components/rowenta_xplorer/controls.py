"""Shared entity classes for select / switch / number / button / binary_sensor."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.button import ButtonEntity
from homeassistant.components.number import NumberEntity
from homeassistant.components.select import SelectEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from .entity import XplorerEntity


class XplorerSelect(XplorerEntity, SelectEntity):
    def __init__(self, coordinator, key: str, dp: str, options: list[str]) -> None:
        super().__init__(coordinator, key)
        self._dp = dp
        self._attr_translation_key = key
        self._attr_options = options

    @property
    def current_option(self) -> str | None:
        return self.dp(self._dp)

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set({self._dp: option})


class XplorerSwitch(XplorerEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, key: str, dp: str) -> None:
        super().__init__(coordinator, key)
        self._dp = dp
        self._attr_translation_key = key

    @property
    def is_on(self) -> bool | None:
        v = self.dp(self._dp)
        return None if v is None else bool(v)

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_set({self._dp: True})

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set({self._dp: False})


class XplorerNumber(XplorerEntity, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, key: str, dp: str, lo: int, hi: int) -> None:
        super().__init__(coordinator, key)
        self._dp = dp
        self._attr_translation_key = key
        self._attr_native_min_value = lo
        self._attr_native_max_value = hi
        self._attr_native_step = 1

    @property
    def native_value(self) -> float | None:
        return self.dp(self._dp)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set({self._dp: int(value)})


class XplorerButton(XplorerEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, key: str, dp: str, value) -> None:
        super().__init__(coordinator, key)
        self._dp = dp
        self._value = value
        self._attr_translation_key = key

    async def async_press(self) -> None:
        await self.coordinator.async_set({self._dp: self._value})


class XplorerBinarySensor(XplorerEntity, BinarySensorEntity):
    def __init__(self, coordinator, key: str, dp: str) -> None:
        super().__init__(coordinator, key)
        self._dp = dp
        self._attr_translation_key = key

    @property
    def is_on(self) -> bool | None:
        v = self.dp(self._dp)
        return None if v is None else bool(v)
