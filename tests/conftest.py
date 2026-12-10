"""Offline RESÜMAT controller and Home Assistant fixtures."""

import asyncio
import struct
from unittest.mock import Mock

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.waterkotte_resuemat import ResuematConfigEntry
from custom_components.waterkotte_resuemat.const import DOMAIN

HOST = "192.0.2.4"
PORT = 4001


def crc(payload: bytes) -> bytes:
    """Compute the checksum using the Java implementation's bit order."""
    register = 0
    for byte in payload:
        for shift in range(7, -1, -1):
            bit = (byte >> shift) & 1
            carry = register >> 15
            register = (register << 1) & 0xFFFF
            if bit != carry:
                register ^= 0x8005
    return register.to_bytes(2, "big")


class Controller:
    """A register image that speaks the legacy byte protocol in memory."""

    def __init__(self) -> None:
        self.data = bytearray(0x0175)
        self.data[:2] = b"\x1f\xbe"
        struct.pack_into("<f", self.data, 0x0008, -3.25)
        struct.pack_into("<f", self.data, 0x013B, 45)
        self.data[0x00CE] = 0x02
        self.data[0x0064:0x006A] = bytes((44, 15, 21, 9, 12, 26))
        self.data[0x0138:0x013B] = bytes((0, 0, 24))
        self.connections: list[tuple[str, int]] = []
        self.writes: list[tuple[int, bytes]] = []
        self.clock_writes: list[bytes] = []
        self.connection_error = False
        self.read_fault: str | None = None
        self.reject_writes = False
        self.clock_readback: bytes | None = None

    async def connect(
        self, host: str, port: int
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        """Bind an asyncio reader to an in-memory RESÜMAT connection."""
        self.connections.append((host, port))
        if self.connection_error:
            raise ConnectionRefusedError
        reader = asyncio.StreamReader()
        writer = Mock(spec=asyncio.StreamWriter)
        writer.write.side_effect = lambda frame: self._reply(reader, frame)
        return reader, writer

    def _reply(self, reader: asyncio.StreamReader, frame: bytes) -> None:
        assert frame[:2] == b"\x10\x02"
        assert frame[-4:-2] == b"\x10\x03"
        encoded = frame[2:-4]
        assert frame[-2:] == crc(encoded)
        payload = encoded.replace(b"\x10\x10", b"\x10")
        assert payload.replace(b"\x10", b"\x10\x10") == encoded
        command, address = struct.unpack_from(">HH", payload)
        if command == 0x0115:
            length = struct.unpack_from(">H", payload, 4)[0]
            assert address == 0 and length in (2, len(self.data))
            response = b"\x00\x17" + self.data[address : address + length]
            fault = self.read_fault
        elif command == 0x0113:
            value = payload[4:]
            assert address not in (0x0064, 0x0067)
            self.writes.append((address, value))
            if not self.reject_writes:
                self.data[address : address + len(value)] = value
            response = b"\x00\x11\x00"
            fault = None
        else:
            assert command == 0x0114 and address == 0 and len(payload) == 10
            value = payload[4:]
            self.clock_writes.append(value)
            if not self.reject_writes:
                self.data[0x0064:0x006A] = self.clock_readback or value
            response = b"\x00\x11\x00"
            fault = None
        if fault == "wrong_command":
            response = b"\x00\x11" + response[2:]
        elif fault == "wrong_length":
            response = response[:-1]
        escaped = response.replace(b"\x10", b"\x10\x10")
        checksum = crc(escaped)
        if fault == "bad_crc":
            checksum = bytes((checksum[0] ^ 1, checksum[1]))
        reply = b"\xff\x10\x02" + escaped + b"\x10\x03" + checksum + b"\xff"
        if fault == "truncated":
            reader.feed_data(reply[:-2])
            reader.feed_eof()
            return
        reader.feed_data(reply[:2])
        asyncio.get_running_loop().call_soon(reader.feed_data, reply[2:])


@pytest.fixture
def controller(monkeypatch: pytest.MonkeyPatch) -> Controller:
    """Replace TCP connections with the deterministic simulator."""
    device = Controller()
    monkeypatch.setattr(asyncio, "open_connection", device.connect)
    return device


@pytest.fixture
async def entry(
    hass: HomeAssistant, controller: Controller, enable_custom_integrations: None
) -> ResuematConfigEntry:
    """Set up all real platforms through the config flow."""
    flow = hass.config_entries.flow
    step = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert step["type"] is FlowResultType.FORM
    result = await flow.async_configure(
        step["flow_id"], {CONF_HOST: HOST, CONF_PORT: PORT}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    configured: ResuematConfigEntry = result["result"]
    await hass.async_block_till_done()
    assert configured.state is ConfigEntryState.LOADED
    assert not controller.writes
    return configured
