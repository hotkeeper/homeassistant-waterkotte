"""Temperature, pressure, and runtime measurements from the 8126 map."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfPressure, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ResuematConfigEntry
from .entity import ResuematEntity

TEMPERATURES = (
    ("outdoor_temperature", "Outdoor temperature", 0x0008),
    ("outdoor_temperature_24h", "Outdoor temperature 24-hour average", 0x000C),
    ("outdoor_temperature_1h", "Outdoor temperature 1-hour average", 0x0010),
    ("return_target", "Current return temperature target", 0x0014),
    ("return_temperature", "Return temperature", 0x0018),
    ("flow_temperature", "Flow temperature", 0x001C),
    ("hot_water_active_target", "Current hot water temperature target", 0x0020),
    ("hot_water_temperature", "Hot water temperature", 0x0024),
    ("room_temperature", "Reference room temperature", 0x0028),
    ("room_temperature_1h", "Reference room temperature 1-hour average", 0x002C),
    ("source_inlet_temperature", "Heat source inlet temperature", 0x0030),
    ("source_outlet_temperature", "Heat source outlet temperature", 0x0034),
    ("evaporator_temperature", "Evaporator temperature", 0x0038),
    ("condenser_temperature", "Condenser temperature", 0x003C),
    ("suction_temperature", "Suction line temperature", 0x0040),
    ("auxiliary_temperature", "Auxiliary temperature", 0x0044),
    ("heating_active_target", "Current heating return target", 0x0050),
    ("heating_return", "Heating return temperature", 0x0054),
    ("cooling_active_target", "Current cooling return target", 0x0058),
    ("cooling_return", "Cooling return temperature", 0x005C),
)
PRESSURES = (
    ("evaporator_pressure", "Evaporator pressure", 0x0048),
    ("condenser_pressure", "Condenser pressure", 0x004C),
)
RUNTIMES = (
    ("compressor_hours", "Compressor runtime", 0x006A),
    ("heating_hours", "Heating runtime", 0x006E),
    ("hot_water_hours", "Hot water runtime", 0x0072),
    ("stage_two_hours", "Stage 2 runtime", 0x0076),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ResuematConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the mapped measurements."""
    entities = [
        ResuematSensor(entry, *sensor, device_class, unit, state_class)
        for sensors, device_class, unit, state_class in (
            (
                TEMPERATURES,
                SensorDeviceClass.TEMPERATURE,
                UnitOfTemperature.CELSIUS,
                SensorStateClass.MEASUREMENT,
            ),
            (
                PRESSURES,
                SensorDeviceClass.PRESSURE,
                UnitOfPressure.BAR,
                SensorStateClass.MEASUREMENT,
            ),
            (
                RUNTIMES,
                SensorDeviceClass.DURATION,
                UnitOfTime.HOURS,
                SensorStateClass.TOTAL_INCREASING,
            ),
        )
        for sensor in sensors
    ]
    async_add_entities(entities)


class ResuematSensor(ResuematEntity, SensorEntity):
    """A floating-point measurement."""

    _attr_suggested_display_precision = 1

    def __init__(
        self,
        entry: ResuematConfigEntry,
        key: str,
        name: str,
        address: int,
        device_class: SensorDeviceClass,
        unit: str,
        state_class: SensorStateClass,
    ) -> None:
        super().__init__(entry, key, name, address)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class

    @property
    def native_value(self) -> float | None:
        """Return the latest controller measurement."""
        return self._read_float()
