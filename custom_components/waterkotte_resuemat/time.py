"""Read and set the RESÜMAT controller's local time."""

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ResuematConfigEntry
from .entity import ResuematEntity
from .protocol import CLOCK_TIME_ADDRESS, decode_clock_time


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ResuematConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the writable controller time."""
    async_add_entities([ResuematTime(entry)])


class ResuematTime(ResuematEntity, TimeEntity):
    """Local time on the controller, with second precision."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: ResuematConfigEntry) -> None:
        super().__init__(
            entry, "controller_time", "Controller time", CLOCK_TIME_ADDRESS
        )

    @property
    def native_value(self) -> time | None:
        """Return the last time read from the controller."""
        try:
            return decode_clock_time(
                self.coordinator.data[self.address : self.address + 3]
            )
        except ValueError:
            return None

    async def async_set_value(self, value: time) -> None:
        """Write the local time and verify the running clock."""
        await self.coordinator.async_write_setting(
            self.address, bytes((value.second, value.minute, value.hour))
        )
