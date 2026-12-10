"""Test the public Home Assistant states and actions for RESÜMAT entities."""

import struct
from datetime import date, time

import pytest
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.waterkotte_resuemat import ResuematConfigEntry
from custom_components.waterkotte_resuemat.const import DOMAIN
from tests.conftest import Controller


def entity_id(
    hass: HomeAssistant, entry: ResuematConfigEntry, platform: str, key: str
) -> str:
    """Look up the generated entity independently of its display name."""
    registry = er.async_get(hass)
    result = registry.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")
    assert result is not None
    return result


def state(hass: HomeAssistant, target: str) -> str:
    """Read an entity's current Home Assistant state."""
    current = hass.states.get(target)
    assert current is not None
    return current.state


async def test_polling_and_availability(
    hass: HomeAssistant, controller: Controller, entry: ResuematConfigEntry
) -> None:
    """Decode temperature and status, then mark data unavailable and recover."""
    outdoor = entity_id(hass, entry, "sensor", "outdoor_temperature")
    heating = entity_id(hass, entry, "binary_sensor", "heating_running")
    cooling = entity_id(hass, entry, "binary_sensor", "cooling_running")
    assert float(state(hass, outdoor)) == -3.25
    assert state(hass, heating) == "on"
    assert state(hass, cooling) == "off"

    controller.read_fault = "bad_crc"
    await entry.runtime_data.async_refresh()
    assert state(hass, outdoor) == STATE_UNAVAILABLE
    assert state(hass, heating) == STATE_UNAVAILABLE

    controller.read_fault = None
    struct.pack_into("<f", controller.data, 0x0008, 5.5)
    await entry.runtime_data.async_refresh()
    assert float(state(hass, outdoor)) == 5.5
    assert state(hass, heating) == "on"


async def test_setting_actions(
    hass: HomeAssistant, controller: Controller, entry: ResuematConfigEntry
) -> None:
    """Exercise a bounded float, a one-byte integer, and an inverted switch."""
    target = entity_id(hass, entry, "number", "hot_water_target")
    influence = entity_id(hass, entry, "number", "room_influence")
    heating = entity_id(hass, entry, "switch", "heating_enabled")

    async def set_number(entity: str, value: float) -> None:
        await hass.services.async_call(
            "number",
            "set_value",
            {ATTR_ENTITY_ID: entity, "value": value},
            blocking=True,
        )

    with pytest.raises(ServiceValidationError):
        await set_number(target, 61)
    with pytest.raises(ServiceValidationError):
        await set_number(influence, 1.5)
    assert not controller.writes

    await set_number(target, 48.5)
    assert controller.writes[-1] == (0x013B, b"\x00\x00\x42\x42")
    assert float(state(hass, target)) == 48.5
    await set_number(influence, 16)
    assert controller.writes[-1] == (0x0109, b"\x10")
    assert state(hass, heating) == "on"

    await hass.services.async_call(
        "switch", "turn_off", {ATTR_ENTITY_ID: heating}, blocking=True
    )
    assert controller.writes[-1] == (0x00F3, b"\x01")
    assert state(hass, heating) == "off"


async def test_schedule_accepts_24h_as_end_only(
    hass: HomeAssistant, controller: Controller, entry: ResuematConfigEntry
) -> None:
    """Keep end-of-day schedule values distinct from the controller clock."""
    start = entity_id(hass, entry, "text", "hot_water_start")
    end = entity_id(hass, entry, "text", "hot_water_end")
    assert state(hass, end) == "24:00"

    async def set_text(entity: str, value: str) -> None:
        await hass.services.async_call(
            "text", "set_value", {ATTR_ENTITY_ID: entity, "value": value}, blocking=True
        )

    with pytest.raises(ServiceValidationError):
        await set_text(start, "24:00")
    assert not controller.writes
    await set_text(end, "23:16")
    await set_text(end, "24:00")
    assert controller.writes == [
        (0x0138, b"\x00\x10\x17"),
        (0x0138, b"\x00\x00\x18"),
    ]
    assert state(hass, end) == "24:00"


async def test_clock_actions(
    hass: HomeAssistant, controller: Controller, entry: ResuematConfigEntry
) -> None:
    """Read and write the date and time, tolerating a tick across midnight."""
    calendar = entity_id(hass, entry, "date", "controller_date")
    clock = entity_id(hass, entry, "time", "controller_time")
    assert state(hass, calendar) == "2026-12-09"
    assert state(hass, clock) == "21:15:44"
    invalid = {ATTR_ENTITY_ID: calendar, "date": date(2128, 1, 1)}
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("date", "set_value", invalid, blocking=True)
    assert not controller.clock_writes

    await hass.services.async_call(
        "date",
        "set_value",
        {ATTR_ENTITY_ID: calendar, "date": date(2028, 2, 29)},
        blocking=True,
    )
    assert state(hass, calendar) == "2028-02-29"
    assert controller.clock_writes[-1] == bytes((44, 15, 21, 29, 2, 28))
    await entry.runtime_data.async_refresh()
    assert state(hass, calendar) == "2028-02-29"
    controller.clock_readback = bytes((0, 0, 0, 1, 3, 28))
    await hass.services.async_call(
        "time",
        "set_value",
        {ATTR_ENTITY_ID: clock, "time": time(23, 59, 59)},
        blocking=True,
    )
    assert controller.clock_writes[-1] == bytes((59, 59, 23, 29, 2, 28))
    assert state(hass, clock) == "00:00:00"
    assert state(hass, calendar) == "2028-03-01"

    controller.reject_writes = True
    with pytest.raises(HomeAssistantError, match="did not confirm"):
        await hass.services.async_call(
            "time",
            "set_value",
            {ATTR_ENTITY_ID: clock, "time": time(12, 0)},
            blocking=True,
        )
    assert state(hass, clock) == "00:00:00"


async def test_invalid_clock_registers_are_unknown(
    hass: HomeAssistant, controller: Controller, entry: ResuematConfigEntry
) -> None:
    """Handle invalid calendar and clock data without disabling other readings."""
    calendar = entity_id(hass, entry, "date", "controller_date")
    clock = entity_id(hass, entry, "time", "controller_time")
    outdoor = entity_id(hass, entry, "sensor", "outdoor_temperature")
    controller.data[0x0064:0x006A] = bytes((0, 0, 24, 30, 2, 26))
    await entry.runtime_data.async_refresh()
    assert state(hass, calendar) == STATE_UNKNOWN
    assert state(hass, clock) == STATE_UNKNOWN
    assert float(state(hass, outdoor)) == -3.25
    assert await hass.config_entries.async_unload(entry.entry_id)
