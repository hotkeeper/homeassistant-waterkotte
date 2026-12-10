"""TCP transport for the RESÜMAT serial protocol."""

import asyncio
import math
import struct
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, datetime, time
from time import monotonic

DLE = b"\x10"
START = DLE + b"\x02"
END = DLE + b"\x03"
RESPONSE_MARKER = b"\xff"
READ = b"\x01\x15"
READ_REPLY = b"\x00\x17"
WRITE = b"\x01\x13"
WRITE_CLOCK = b"\x01\x14\x00\x00"
WRITE_REPLY = b"\x00\x11"
READ_FIRMWARE = READ + struct.pack(">HH", 0, 2)

FIRMWARE = 8126
CLOCK_TIME_ADDRESS = 0x0064
CLOCK_DATE_ADDRESS = 0x0067
CLOCK_DATE_FORMAT = struct.Struct("BBb")
BASE_YEAR = 2000
CLOCK_END = CLOCK_DATE_ADDRESS + CLOCK_DATE_FORMAT.size
# The Java maintenance application polls 0x0000 through 0x0174 in one read.
SNAPSHOT_LENGTH = 0x0175


class ProtocolError(Exception):
    """The controller returned an invalid or unexpected response."""


class UnsupportedFirmware(ProtocolError):
    """The register layout for this firmware is unknown."""


def decode_clock_time(value: bytes) -> time:
    """Decode the controller's seconds, minutes, and hours."""
    second, minute, hour = value
    return time(hour, minute, second)


def decode_clock_date(value: bytes) -> date:
    """Decode the date with the signed year offset used by the legacy codec."""
    day, month, year = CLOCK_DATE_FORMAT.unpack(value)
    return date(BASE_YEAR + year, month, day)


def _crc(payload: bytes | bytearray) -> bytes:
    """Calculate the non-reflected CRC-16 with polynomial 0x8005 and seed zero."""
    crc = 0
    for byte in payload:
        crc ^= byte << 8
        for _ in range(8):
            high_bit = crc & 0x8000
            crc = (crc << 1) & 0xFFFF
            if high_bit:
                crc ^= 0x8005
    return crc.to_bytes(2, "big")


def _frame(payload: bytes) -> bytes:
    escaped = payload.replace(DLE, DLE * 2)
    return START + escaped + END + _crc(escaped)


async def _read_response(
    reader: asyncio.StreamReader, command: bytes, length: int
) -> bytes:
    if await reader.readexactly(3) != RESPONSE_MARKER + START:
        raise ProtocolError("Invalid response header")

    escaped = bytearray()
    payload = bytearray()
    expected_length = len(command) + length
    while True:
        byte = await reader.readexactly(1)
        if byte == DLE:
            pair = byte + await reader.readexactly(1)
            if pair == END:
                break
            if pair != DLE * 2:
                raise ProtocolError("Invalid response escape")
            escaped.extend(DLE)
        escaped.extend(byte)
        payload.extend(byte)
        if len(payload) > expected_length:
            raise ProtocolError("Response exceeds requested length")

    if await reader.readexactly(3) != _crc(escaped) + RESPONSE_MARKER:
        raise ProtocolError("Invalid response checksum or trailer")
    if len(payload) != expected_length or not payload.startswith(command):
        raise ProtocolError("Unexpected response command or length")
    return bytes(payload[len(command) :])


class ResuematClient:
    """Read and update a RESÜMAT controller through its TCP endpoint."""

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self._lock = asyncio.Lock()

    @asynccontextmanager
    async def _connection(
        self,
    ) -> AsyncIterator[tuple[asyncio.StreamReader, asyncio.StreamWriter]]:
        async with self._lock:
            async with asyncio.timeout(5):
                reader, writer = await asyncio.open_connection(self.host, self.port)
            try:
                yield reader, writer
            finally:
                writer.close()
                try:
                    async with asyncio.timeout(1):
                        await writer.wait_closed()
                except OSError, TimeoutError:
                    pass

    async def _exchange(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        request: bytes,
        reply: bytes,
        length: int,
    ) -> bytes:
        async with asyncio.timeout(2):
            writer.write(_frame(request))
            await writer.drain()
            return await _read_response(reader, reply, length)

    async def _snapshot(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> bytes:
        request = READ + struct.pack(">HH", 0, SNAPSHOT_LENGTH)
        snapshot = await self._exchange(
            reader, writer, request, READ_REPLY, SNAPSHOT_LENGTH
        )
        self._check_firmware(snapshot[:2])
        return snapshot

    async def _validate_firmware(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        firmware = await self._exchange(reader, writer, READ_FIRMWARE, READ_REPLY, 2)
        self._check_firmware(firmware)

    @staticmethod
    def _check_firmware(version: bytes) -> None:
        firmware = int.from_bytes(version, "big")
        if firmware != FIRMWARE:
            raise UnsupportedFirmware(
                f"Unsupported firmware {firmware}; expected {FIRMWARE}"
            )

    async def read_snapshot(self) -> bytes:
        """Return a validated snapshot of the mapped register range."""
        async with self._connection() as (reader, writer):
            # The Java application uses this short read when selecting a map.
            await self._validate_firmware(reader, writer)
            return await self._snapshot(reader, writer)

    async def write_setting(self, address: int, value: bytes) -> bytes:
        """Write once, then verify the new value in a fresh snapshot."""
        async with self._connection() as (reader, writer):
            await self._validate_firmware(reader, writer)
            request = WRITE + address.to_bytes(2, "big") + value
            await self._exchange(reader, writer, request, WRITE_REPLY, 1)
            snapshot = await self._snapshot(reader, writer)
            if snapshot[address : address + len(value)] != value:
                raise ProtocolError("Controller did not confirm the requested value")
            return snapshot

    async def write_clock(self, value: date | time) -> bytes:
        """Set the clock with its dedicated command, preserving the other field."""
        async with self._connection() as (reader, writer):
            snapshot = await self._snapshot(reader, writer)
            try:
                if isinstance(value, time):
                    day = decode_clock_date(snapshot[CLOCK_DATE_ADDRESS:CLOCK_END])
                    clock = value
                else:
                    day = value
                    clock = decode_clock_time(
                        snapshot[CLOCK_TIME_ADDRESS:CLOCK_DATE_ADDRESS]
                    )
            except ValueError as err:
                raise ProtocolError("Invalid companion clock field") from err

            requested = datetime.combine(day, clock).replace(tzinfo=None, microsecond=0)
            payload = bytes((clock.second, clock.minute, clock.hour))
            payload += CLOCK_DATE_FORMAT.pack(day.day, day.month, day.year - BASE_YEAR)
            started = monotonic()
            await self._exchange(reader, writer, WRITE_CLOCK + payload, WRITE_REPLY, 1)
            snapshot = await self._snapshot(reader, writer)
            try:
                actual = datetime.combine(
                    decode_clock_date(snapshot[CLOCK_DATE_ADDRESS:CLOCK_END]),
                    decode_clock_time(snapshot[CLOCK_TIME_ADDRESS:CLOCK_DATE_ADDRESS]),
                )
            except ValueError as err:
                raise ProtocolError(
                    "Controller did not confirm the requested clock"
                ) from err
            # Include a tick at either end of the exchange, including midnight.
            elapsed = math.ceil(monotonic() - started)
            if not 0 <= (actual - requested).total_seconds() <= elapsed:
                raise ProtocolError("Controller did not confirm the requested clock")
            return snapshot
