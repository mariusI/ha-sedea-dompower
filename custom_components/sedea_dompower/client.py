"""Local HTTP client for the six-outlet SEDEA DOMPOWER 531006."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
import json
from math import isfinite
from urllib.parse import quote

import aiohttp
from yarl import URL

_PRIVATE_NETWORKS = (
    IPv4Network("10.0.0.0/8"),
    IPv4Network("172.16.0.0/12"),
    IPv4Network("192.168.0.0/16"),
)
_OUTLETS = 6
_TIMEOUT = 5
_SETTLE = 1
_MAX_BYTES = 8192


class DompowerError(Exception):
    """Base error for a device request."""


class DompowerConnectionError(DompowerError):
    """The device was unreachable or the request timed out."""


class DompowerProtocolError(DompowerError):
    """An unexpected response or unconfirmed relay state."""


@dataclass(frozen=True, slots=True)
class Snapshot:
    """One validated status reply. Outlet 1 occupies index 0."""

    relays: tuple[bool, ...]
    watts: tuple[float, ...]
    amps: tuple[float, ...]


def validate_host(value: str) -> str:
    """Accept an RFC 1918 IPv4 literal with last octet 1 through 254."""
    if not isinstance(value, str):
        raise ValueError("Expected an IPv4 address")
    try:
        address = IPv4Address(value)
    except ValueError:
        raise ValueError("Expected an IPv4 address") from None
    if address.packed[-1] in (0, 255) or not any(
        address in network for network in _PRIVATE_NETWORKS
    ):
        raise ValueError("Expected a private IPv4 address with last octet 1–254")
    return str(address)


def _measurements(values: list) -> tuple[float, ...]:
    """Parse numeric strings or JSON numbers without inventing zero readings."""
    if any(type(value) not in (str, int, float) for value in values):
        raise DompowerProtocolError("Invalid measurement type")
    try:
        numbers = tuple(float(value) for value in values)
    except (ValueError, OverflowError):
        raise DompowerProtocolError("Invalid measurement") from None
    if any(n < 0 for n in numbers) or not isfinite(sum(numbers)):
        raise DompowerProtocolError("Invalid measurement range")
    return numbers


def _snapshot(data: object) -> Snapshot:
    if not isinstance(data, dict):
        raise DompowerProtocolError("Missing status data")
    for field in ("switch", "watt", "amp"):
        if not isinstance(data.get(field), list) or len(data[field]) != _OUTLETS:
            raise DompowerProtocolError(f"Expected six {field} readings")
    if any(str(value) not in ("0", "1") for value in data["switch"]):
        raise DompowerProtocolError("Invalid relay state")
    return Snapshot(
        relays=tuple(str(value) == "1" for value in data["switch"]),
        watts=_measurements(data["watt"]),
        amps=_measurements(data["amp"]),
    )


class DompowerClient:
    """Serialize polling and write/readback on a caller-owned HTTP session."""

    def __init__(self, session: aiohttp.ClientSession, host: str) -> None:
        self._session = session
        self._host = validate_host(host)
        self._lock = asyncio.Lock()

    @property
    def host(self) -> str:
        """Address validated when the client was created."""
        return self._host

    async def _request(self, command: int, payload: str = "") -> object:
        # Preserve the percent-encoded JSON used by the strip's HTTP firmware.
        query = f"cmd={command}"
        if payload:
            query += "&json=" + quote(payload, safe="")
        url = URL(f"http://{self._host}/?{query}", encoded=True)
        body = bytearray()
        try:
            async with asyncio.timeout(_TIMEOUT):
                async with self._session.get(
                    url,
                    allow_redirects=False,
                    auto_decompress=False,
                    headers={"Accept-Encoding": "identity", "Connection": "close"},
                ) as response:
                    if response.status != 200:
                        raise DompowerProtocolError(f"HTTP status {response.status}")
                    async for chunk in response.content.iter_chunked(1024):
                        if len(body) + len(chunk) > _MAX_BYTES:
                            raise DompowerProtocolError("Response too large")
                        body.extend(chunk)
        except (aiohttp.ClientError, OSError, TimeoutError):
            raise DompowerConnectionError("Device request failed") from None

        # A bodyless write still requires a successful independent status read.
        if command == 200 and not body.strip():
            return None
        try:
            reply = json.loads(body)
        except (ValueError, RecursionError):
            raise DompowerProtocolError("Invalid JSON response") from None
        if (
            not isinstance(reply, dict)
            or str(reply.get("response")) != str(command)
            or str(reply.get("code")) != "200"
        ):
            raise DompowerProtocolError("Unexpected response or device error")
        return reply.get("data")

    async def async_read(self) -> Snapshot:
        """Read all six channels with one request."""
        async with self._lock:
            return _snapshot(await self._request(511))

    async def async_set(self, port: int, enabled: bool) -> Snapshot:
        """Set a single 1-based outlet and return its verified readback."""
        if type(port) is not int or not 1 <= port <= _OUTLETS:
            raise ValueError("Outlet must be an integer from 1 to 6")
        if type(enabled) is not bool:
            raise ValueError("Relay command must be a boolean")
        payload = json.dumps(
            {"port": port, "state": int(enabled)}, separators=(",", ":")
        )
        async with self._lock:
            await self._request(200, payload)
            await asyncio.sleep(_SETTLE)
            snapshot = _snapshot(await self._request(511))
            if snapshot.relays[port - 1] != enabled:
                raise DompowerProtocolError("Relay readback does not match request")
            return snapshot
