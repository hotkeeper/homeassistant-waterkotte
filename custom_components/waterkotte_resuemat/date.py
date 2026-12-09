"""Read and set the RESÜMAT controller's calendar date."""

import struct
from datetime import date

from homeassistant.components.date import DateEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ResuematConfigEntry
from .entity import ResuematEntity

CLOCK_DATE_ADDRESS = 0x0067
# The legacy Java codec reads the year offset as a signed byte.
CLOCK_DATE_FORMAT = struct.Struct("BBb")
BASE_YEAR = 2000


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ResuematConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the writable controller date."""
    async_add_entities([ResuematDate(entry)])


class ResuematDate(ResuematEntity, DateEntity):
    """Calendar date on the controller."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: ResuematConfigEntry) -> None:
        super().__init__(
            entry, "controller_date", "Controller date", CLOCK_DATE_ADDRESS
        )

    @property
    def native_value(self) -> date | None:
        """Return the last date read from the controller."""
        day, month, year = CLOCK_DATE_FORMAT.unpack_from(
            self.coordinator.data, self.address
        )
        try:
            return date(BASE_YEAR + year, month, day)
        except ValueError:
            return None

    async def async_set_value(self, value: date) -> None:
        """Write the controller date and read it back."""
        try:
            encoded = CLOCK_DATE_FORMAT.pack(
                value.day, value.month, value.year - BASE_YEAR
            )
        except struct.error as err:
            raise ServiceValidationError(
                "The controller date must be in 1872–2127"
            ) from err
        await self.coordinator.async_write_setting(self.address, encoded)
