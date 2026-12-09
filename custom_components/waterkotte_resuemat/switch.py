"""Enable heating, cooling, and hot water, and control the heating boost."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ResuematConfigEntry
from .entity import ResuematEntity

SWITCHES = (
    ("heating_enabled", "Heating enabled", 0x00F3, 0),
    ("heating_boost", "24-hour heating boost", 0x0104, 1),
    ("cooling_enabled", "Cooling enabled", 0x0123, 0),
    ("hot_water_enabled", "Hot water enabled", 0x0134, 0),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ResuematConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the operating switches."""
    async_add_entities(ResuematSwitch(entry, *setting) for setting in SWITCHES)


class ResuematSwitch(ResuematEntity, SwitchEntity):
    """A controller flag whose active value is defined by the register."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        entry: ResuematConfigEntry,
        key: str,
        name: str,
        address: int,
        on_value: int,
    ) -> None:
        super().__init__(entry, key, name, address)
        self._on_value = on_value

    @property
    def is_on(self) -> bool | None:
        """Return the switch state from the latest snapshot."""
        value = self.coordinator.data[self.address]
        return value == self._on_value if value in (0, 1) else None

    async def async_turn_on(self, **kwargs: object) -> None:
        """Turn the switch on."""
        await self.coordinator.async_write_setting(
            self.address, bytes([self._on_value])
        )

    async def async_turn_off(self, **kwargs: object) -> None:
        """Turn the switch off."""
        await self.coordinator.async_write_setting(
            self.address, bytes([1 - self._on_value])
        )
