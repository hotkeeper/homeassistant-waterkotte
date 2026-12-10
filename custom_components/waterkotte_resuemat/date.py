"""Read and set the RESÜMAT controller's calendar date."""

from datetime import date

from homeassistant.components.date import DateEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ResuematConfigEntry
from .entity import ResuematEntity
from .protocol import BASE_YEAR, CLOCK_DATE_ADDRESS, decode_clock_date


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
        try:
            return decode_clock_date(
                self.coordinator.data[self.address : self.address + 3]
            )
        except ValueError:
            return None

    async def async_set_value(self, value: date) -> None:
        """Write the controller date and read it back."""
        if not -128 <= value.year - BASE_YEAR <= 127:
            raise ServiceValidationError("The controller date must be in 1872–2127")
        await self.coordinator.async_write_clock(value)
