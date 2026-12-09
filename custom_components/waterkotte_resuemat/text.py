"""Daily schedule settings, including the controller's 24:00 end time."""

import re

from homeassistant.components.text import TextEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ResuematConfigEntry
from .entity import ResuematEntity

SCHEDULES = (
    ("heating_start", "Heating schedule start", 0x010E, False),
    ("heating_end", "Heating schedule end", 0x0111, True),
    ("heating_offset_start", "Heating offset schedule start", 0x0114, False),
    ("heating_offset_end", "Heating offset schedule end", 0x0117, True),
    ("hot_water_start", "Hot water schedule start", 0x0135, False),
    ("hot_water_end", "Hot water schedule end", 0x0138, True),
)
TIME_PATTERN = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ResuematConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the writable schedule settings."""
    async_add_entities(ResuematSchedule(entry, *setting) for setting in SCHEDULES)


class ResuematSchedule(ResuematEntity, TextEntity):
    """A controller schedule time in HH:MM format."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min = 5
    _attr_native_max = 5
    _attr_pattern: str

    def __init__(
        self,
        entry: ResuematConfigEntry,
        key: str,
        name: str,
        address: int,
        allow_midnight_end: bool,
    ) -> None:
        super().__init__(entry, key, name, address)
        pattern = f"(?:{TIME_PATTERN}|24:00)" if allow_midnight_end else TIME_PATTERN
        self._attr_pattern = f"^{pattern}$"

    @property
    def native_value(self) -> str | None:
        """Return the latest schedule time."""
        second, minute, hour = self.coordinator.data[self.address : self.address + 3]
        value = f"{hour:02d}:{minute:02d}"
        if second >= 60 or (hour == 24 and second != 0):
            return None
        return value if re.fullmatch(self._attr_pattern, value) else None

    async def async_set_value(self, value: str) -> None:
        """Write a minute-precision schedule time."""
        if not re.fullmatch(self._attr_pattern, value):
            raise ServiceValidationError("Enter a valid schedule time in HH:MM format")
        hour, minute = map(int, value.split(":"))
        await self.coordinator.async_write_setting(
            self.address, bytes([0, minute, hour])
        )
