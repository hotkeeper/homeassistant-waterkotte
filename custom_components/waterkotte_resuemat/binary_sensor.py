"""Operating status and fault indicators."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ResuematConfigEntry
from .entity import ResuematEntity

RUNNING = BinarySensorDeviceClass.RUNNING
PROBLEM = BinarySensorDeviceClass.PROBLEM
STATUS = (
    ("hot_water_running", "Hot water operation", 0x00CE, 0x01, RUNNING),
    ("heating_running", "Heating operation", 0x00CE, 0x02, RUNNING),
    ("stage_two_running", "Stage 2 operation", 0x00CE, 0x04, RUNNING),
    ("operation_interrupted", "Operation interrupted", 0x00CE, 0x10, PROBLEM),
    ("cooling_running", "Cooling operation", 0x00CE, 0x40, RUNNING),
    ("compressor_running", "Compressor", 0x00CF, 0x02, RUNNING),
    ("heating_pump_running", "Heating circulation pump", 0x00CF, 0x20, RUNNING),
    ("hot_water_output", "Hot water pump or valve output", 0x00CF, 0x40, RUNNING),
    ("source_pump_running", "Heat source pump", 0x00CF, 0x80, RUNNING),
    ("inlet_warning", "Inlet warning", 0x00C4, 0xFF, PROBLEM),
    ("outlet_warning", "Outlet warning", 0x00C5, 0xFF, PROBLEM),
    ("other_warning", "Other warning", 0x00C6, 0xFF, PROBLEM),
    ("fault", "Controller fault", 0x00C7, 0xFF, PROBLEM),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ResuematConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the mapped operating and fault indicators."""
    async_add_entities(ResuematStatus(entry, *status) for status in STATUS)


class ResuematStatus(ResuematEntity, BinarySensorEntity):
    """One or more bits in a status register."""

    def __init__(
        self,
        entry: ResuematConfigEntry,
        key: str,
        name: str,
        address: int,
        mask: int,
        device_class: BinarySensorDeviceClass,
    ) -> None:
        super().__init__(entry, key, name, address)
        self._mask = mask
        self._attr_device_class = device_class

    @property
    def is_on(self) -> bool:
        """Return whether any selected bit is set."""
        return bool(self.coordinator.data[self.address] & self._mask)
