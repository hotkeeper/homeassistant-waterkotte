"""Verify wire framing and write confirmation without network access."""

import asyncio

import pytest

from custom_components.waterkotte_resuemat.protocol import (
    ProtocolError,
    ResuematClient,
    UnsupportedFirmware,
)
from tests.conftest import HOST, PORT, Controller


async def test_read_and_write_escaped_bytes(controller: Controller) -> None:
    """Read fragmented replies and preserve DLE, ETX and FF payload bytes."""
    payload = b"\x10\x03\xff"
    controller.data[0x0138:0x013B] = payload
    client = ResuematClient(HOST, PORT)
    assert (await client.read_snapshot())[0x0138:0x013B] == payload
    assert controller.writes == []

    snapshot = await client.write_setting(0x0110, payload)
    assert snapshot[0x0110:0x0113] == payload
    assert controller.writes == [(0x0110, payload)]


@pytest.mark.parametrize(
    ("fault", "error"),
    [
        ("bad_crc", ProtocolError),
        ("wrong_command", ProtocolError),
        ("wrong_length", ProtocolError),
        ("truncated", asyncio.IncompleteReadError),
    ],
)
async def test_invalid_response(
    controller: Controller, fault: str, error: type[Exception]
) -> None:
    """Fail for invalid replies instead of reporting current data."""
    controller.read_fault = fault
    with pytest.raises(error):
        await ResuematClient(HOST, PORT).read_snapshot()


async def test_reject_unsupported_firmware_before_write(controller: Controller) -> None:
    """Never write settings if the register map is unknown."""
    controller.data[:2] = b"\x00\x01"
    with pytest.raises(UnsupportedFirmware, match="expected 8126"):
        await ResuematClient(HOST, PORT).write_setting(0x00F3, b"\x01")
    assert not controller.writes


async def test_reject_unconfirmed_write(controller: Controller) -> None:
    """A successful write reply alone does not confirm a changed value."""
    controller.reject_writes = True
    with pytest.raises(ProtocolError, match="did not confirm"):
        await ResuematClient(HOST, PORT).write_setting(0x00F3, b"\x01")
    assert controller.writes == [(0x00F3, b"\x01")]
