"""Home Assistant integration for WATERKOTTE RESÜMAT controllers."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant

from .coordinator import ResuematCoordinator
from .protocol import ResuematClient

PLATFORMS = (
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.DATE,
    Platform.NUMBER,
    Platform.SWITCH,
    Platform.TEXT,
    Platform.TIME,
)
ResuematConfigEntry = ConfigEntry[ResuematCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: ResuematConfigEntry) -> bool:
    """Start polling before creating entities."""
    client = ResuematClient(entry.data[CONF_HOST], entry.data[CONF_PORT])
    coordinator = ResuematCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ResuematConfigEntry) -> bool:
    """Unload the entities and stop polling."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
