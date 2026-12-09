"""Common settings and device identity for RESÜMAT entities."""

import math
import struct

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ResuematConfigEntry
from .const import DOMAIN, NAME
from .coordinator import ResuematCoordinator
from .protocol import FIRMWARE


class ResuematEntity(CoordinatorEntity[ResuematCoordinator]):
    """An entity backed by the controller's register map."""

    _attr_has_entity_name = True

    def __init__(
        self, entry: ResuematConfigEntry, key: str, name: str, address: int
    ) -> None:
        super().__init__(entry.runtime_data)
        self.address = address
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer="WATERKOTTE",
            model="RESÜMAT",
            name=NAME,
            sw_version=str(FIRMWARE),
        )

    def _read_float(self) -> float | None:
        value = struct.unpack_from("<f", self.coordinator.data, self.address)[0]
        return value if math.isfinite(value) else None
