"""Sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfArea, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONSUMABLE_MAX,
    DP_BATTERY,
    DP_CUR_AREA,
    DP_CUR_TIME,
    DP_FAULT,
    DP_FILTER,
    DP_MAIN_BRUSH,
    DP_SIDE_BRUSH,
    DP_STATE,
    DP_TOTAL_AREA,
    DP_TOTAL_COUNT,
    DP_TOTAL_TIME,
    ROBOT_STATES,
    fault_codes,
)
from .coordinator import XplorerConfigEntry
from .entity import XplorerEntity


def _remaining_pct(dp: str) -> Callable[[Any], float | None]:
    """Consumable DPs count used seconds up to a max (assumption, see README)."""
    def conv(v: Any) -> float | None:
        if v is None:
            return None
        return round(max(0.0, 100.0 * (1 - int(v) / CONSUMABLE_MAX[dp])), 1)
    return conv


def _fault(v: Any) -> str | None:
    codes = fault_codes(v)
    return "ok" if not codes else ",".join(f"E{c}" for c in codes)


@dataclass(frozen=True, kw_only=True)
class XplorerSensorDescription(SensorEntityDescription):
    dp: str
    convert: Callable[[Any], Any] = lambda v: v


SENSORS: tuple[XplorerSensorDescription, ...] = (
    XplorerSensorDescription(
        key="battery", translation_key="battery", dp=DP_BATTERY,
        device_class=SensorDeviceClass.BATTERY, native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    XplorerSensorDescription(
        key="robot_state", translation_key="robot_state", dp=DP_STATE,
        device_class=SensorDeviceClass.ENUM, options=ROBOT_STATES,
    ),
    XplorerSensorDescription(
        key="cleaning_time", translation_key="cleaning_time", dp=DP_CUR_TIME,
        device_class=SensorDeviceClass.DURATION, native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
    ),
    XplorerSensorDescription(
        key="cleaning_area", translation_key="cleaning_area", dp=DP_CUR_AREA,
        device_class=SensorDeviceClass.AREA, native_unit_of_measurement=UnitOfArea.SQUARE_METERS,
    ),
    XplorerSensorDescription(
        key="total_cleaning_time", translation_key="total_cleaning_time", dp=DP_TOTAL_TIME,
        device_class=SensorDeviceClass.DURATION, native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING, entity_category=EntityCategory.DIAGNOSTIC,
    ),
    XplorerSensorDescription(
        key="total_cleaning_area", translation_key="total_cleaning_area", dp=DP_TOTAL_AREA,
        device_class=SensorDeviceClass.AREA, native_unit_of_measurement=UnitOfArea.SQUARE_METERS,
        state_class=SensorStateClass.TOTAL_INCREASING, entity_category=EntityCategory.DIAGNOSTIC,
    ),
    XplorerSensorDescription(
        key="total_cleaning_count", translation_key="total_cleaning_count", dp=DP_TOTAL_COUNT,
        state_class=SensorStateClass.TOTAL_INCREASING, entity_category=EntityCategory.DIAGNOSTIC,
    ),
    *(
        XplorerSensorDescription(
            key=key, translation_key=key, dp=dp, convert=_remaining_pct(dp),
            native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
            entity_category=EntityCategory.DIAGNOSTIC,
        )
        for key, dp in (
            ("side_brush_remaining", DP_SIDE_BRUSH),
            ("main_brush_remaining", DP_MAIN_BRUSH),
            ("filter_remaining", DP_FILTER),
        )
    ),
    XplorerSensorDescription(
        key="fault", translation_key="fault", dp=DP_FAULT, convert=_fault,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: XplorerConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities(XplorerSensor(entry.runtime_data, d) for d in SENSORS)


class XplorerSensor(XplorerEntity, SensorEntity):
    entity_description: XplorerSensorDescription

    def __init__(self, coordinator, description: XplorerSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.convert(self.dp(self.entity_description.dp))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.dp in CONSUMABLE_MAX:
            return {"raw": self.dp(self.entity_description.dp),
                    "max": CONSUMABLE_MAX[self.entity_description.dp]}
        return None
