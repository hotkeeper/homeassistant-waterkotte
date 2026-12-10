"""Refresh a shared controller snapshot and apply confirmed changes."""

import asyncio
import logging
from collections.abc import Awaitable
from datetime import date, time, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN
from .protocol import ProtocolError, ResuematClient

LOGGER = logging.getLogger(__name__)


class ResuematCoordinator(DataUpdateCoordinator[bytes]):
    """Share one snapshot across all entities."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: ResuematClient
    ) -> None:
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
            always_update=False,
        )
        self.client = client

    async def _async_update_data(self) -> bytes:
        try:
            return await self.client.read_snapshot()
        except (OSError, asyncio.IncompleteReadError, ProtocolError) as err:
            raise UpdateFailed(f"Unable to read the RESÜMAT controller: {err}") from err

    async def async_write_setting(self, address: int, value: bytes) -> None:
        """Update the entities only after the controller confirms a write."""
        await self._async_apply_write(self.client.write_setting(address, value))

    async def async_write_clock(self, value: date | time) -> None:
        """Apply a confirmed update to the controller clock."""
        await self._async_apply_write(self.client.write_clock(value))

    async def _async_apply_write(self, write: Awaitable[bytes]) -> None:
        try:
            snapshot = await write
        except (OSError, asyncio.IncompleteReadError, ProtocolError) as err:
            await self.async_request_refresh()
            raise HomeAssistantError(
                f"Unable to confirm the RESÜMAT setting: {err}"
            ) from err
        self.async_set_updated_data(snapshot)
