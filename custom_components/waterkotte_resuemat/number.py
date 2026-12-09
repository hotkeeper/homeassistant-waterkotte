"""Adjustable numeric settings from the 8126 register map."""

import math
import struct

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ResuematConfigEntry
from .entity import ResuematEntity

C = UnitOfTemperature.CELSIUS
K = UnitOfTemperature.KELVIN
TEMPERATURE = NumberDeviceClass.TEMPERATURE

# Key, name, address, minimum, maximum, unit, device class, wire format.
SETTINGS = (
    (
        "heating_outdoor_threshold",
        "Heating outdoor threshold",
        0x00F4,
        10,
        30,
        C,
        TEMPERATURE,
        "<f",
    ),
    (
        "heating_curve_base",
        "Heating curve base return target",
        0x00F8,
        15,
        50,
        C,
        TEMPERATURE,
        "<f",
    ),
    (
        "heating_curve_slope",
        "Heating curve slope",
        0x00FC,
        0,
        100,
        PERCENTAGE,
        None,
        "<f",
    ),
    (
        "heating_curve_limit",
        "Heating curve upper limit",
        0x0100,
        10,
        72,
        C,
        TEMPERATURE,
        "<f",
    ),
    ("room_target", "Reference room target", 0x0105, 15, 30, C, TEMPERATURE, "<f"),
    (
        "room_influence",
        "Reference room influence",
        0x0109,
        0,
        200,
        PERCENTAGE,
        None,
        "B",
    ),
    ("external_offset", "External heating offset", 0x010A, -5, 5, K, None, "<f"),
    (
        "stage_two_limit",
        "Stage 2 heating upper limit",
        0x011A,
        10,
        60,
        C,
        TEMPERATURE,
        "<f",
    ),
    ("heating_hysteresis", "Heating hysteresis", 0x011E, 1, 3, K, None, "<f"),
    (
        "pump_overrun",
        "Heating pump overrun",
        0x0122,
        0,
        120,
        UnitOfTime.MINUTES,
        NumberDeviceClass.DURATION,
        "B",
    ),
    (
        "cooling_outdoor_threshold",
        "Cooling outdoor threshold",
        0x0124,
        10,
        30,
        C,
        TEMPERATURE,
        "<f",
    ),
    (
        "cooling_curve_base",
        "Cooling curve base return target",
        0x0128,
        10,
        26,
        C,
        TEMPERATURE,
        "<f",
    ),
    (
        "cooling_curve_slope",
        "Cooling curve slope",
        0x012C,
        0,
        50,
        PERCENTAGE,
        None,
        "<f",
    ),
    (
        "cooling_curve_limit",
        "Cooling curve lower limit",
        0x0130,
        10,
        26,
        C,
        TEMPERATURE,
        "<f",
    ),
    # The 8126 manual specifies 30 °C for channel 4.04; the XML gives the 60 °C maximum.
    ("hot_water_target", "Hot water target", 0x013B, 30, 60, C, TEMPERATURE, "<f"),
    ("pool_target", "Pool water target", 0x013F, 20, 35, C, TEMPERATURE, "<f"),
    ("hot_water_hysteresis", "Hot water hysteresis", 0x0143, 5, 10, K, None, "<f"),
    ("pool_hysteresis", "Pool water hysteresis", 0x0147, 0.5, 5, K, None, "<f"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ResuematConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the writable numeric settings."""
    async_add_entities(ResuematNumber(entry, *setting) for setting in SETTINGS)


class ResuematNumber(ResuematEntity, NumberEntity):
    """A bounded integer or floating-point setting."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(
        self,
        entry: ResuematConfigEntry,
        key: str,
        name: str,
        address: int,
        minimum: float,
        maximum: float,
        unit: str,
        device_class: NumberDeviceClass | None,
        wire_format: str,
    ) -> None:
        super().__init__(entry, key, name, address)
        self._attr_native_min_value = minimum
        self._attr_native_max_value = maximum
        self._attr_native_step = 1 if wire_format == "B" else 0.1
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._wire_format = wire_format

    @property
    def native_value(self) -> float | None:
        """Return the current setting."""
        if self._wire_format == "B":
            return self.coordinator.data[self.address]
        value = self._read_float()
        return round(value, 1) if value is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Validate and write the requested setting."""
        if (
            not math.isfinite(value)
            or not self.native_min_value <= value <= self.native_max_value
        ):
            raise ServiceValidationError(
                f"Value must be between {self.native_min_value} "
                f"and {self.native_max_value}"
            )
        if self._wire_format == "B":
            if value != int(value):
                raise ServiceValidationError("Value must be a whole number")
            value = int(value)
        await self.coordinator.async_write_setting(
            self.address, struct.pack(self._wire_format, value)
        )
