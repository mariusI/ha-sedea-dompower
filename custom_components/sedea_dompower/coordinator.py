"""Coordinate all measurements and writes through a single device connection."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from time import monotonic

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import DompowerClient, DompowerError, Snapshot
from .const import CONF_WRITABLE, NAME, allowed_ports
from .energy import EnergyAccumulator, MAX_GAP_SECONDS

_LOGGER = logging.getLogger(__name__)
_NORMAL = timedelta(seconds=20)
_BACKOFF = timedelta(minutes=5)


class DompowerCoordinator(DataUpdateCoordinator[Snapshot]):
    """Share a validated six-channel snapshot. Never infer a relay state."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=NAME, update_interval=_NORMAL
        )
        self.entry = entry
        self.client = DompowerClient(async_get_clientsession(hass), entry.data[CONF_HOST])
        self.energy = EnergyAccumulator()
        self.writable = allowed_ports(entry.options.get(CONF_WRITABLE, []))
        self._failed_since: float | None = None
        self._last_sample: float | None = None
        # The client serializes HTTP. This lock also protects the eligibility
        # check so a queued command cannot use stale state after a failed write.
        self._operation = asyncio.Lock()

    def _accept(self, data: Snapshot) -> Snapshot:
        self._last_sample = monotonic()
        self._failed_since = None
        self.update_interval = _NORMAL
        self.energy.update(data.watts, self._last_sample)
        return data

    def _disconnect(self) -> None:
        self.energy.disconnect()
        self._last_sample = None
        now = monotonic()
        if self._failed_since is None:
            self._failed_since = now
        elif now - self._failed_since >= 180:
            self.update_interval = _BACKOFF

    async def _async_update_data(self) -> Snapshot:
        async with self._operation:
            try:
                return self._accept(await self.client.async_read())
            except DompowerError as err:
                self._disconnect()
                raise UpdateFailed(str(err)) from err

    async def async_set_outlet(self, port: int, enabled: bool) -> None:
        """Reject unauthorized or stale commands even when called from a service."""
        async with self._operation:
            if (
                type(port) is not int
                or type(enabled) is not bool
                or port not in self.writable
                or port not in allowed_ports(self.entry.options.get(CONF_WRITABLE, []))
                or self.entry.data[CONF_HOST] != self.client.host
            ):
                raise HomeAssistantError("Outlet control is disabled for this port")
            if (
                not self.last_update_success
                or self._last_sample is None
                or monotonic() - self._last_sample >= MAX_GAP_SECONDS
            ):
                raise HomeAssistantError("Refresh the strip before switching an outlet")
            try:
                data = await self.client.async_set(port, enabled)
            except DompowerError as err:
                self._disconnect()
                self.async_set_update_error(UpdateFailed(str(err)))
                raise HomeAssistantError("Could not verify the relay state") from err
            self.async_set_updated_data(self._accept(data))


type DompowerEntry = ConfigEntry[DompowerCoordinator]
