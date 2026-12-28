"""Control only explicitly selected outlets with verified readback."""

from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import PORTS
from .coordinator import DompowerCoordinator, DompowerEntry
from .entity import DompowerEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DompowerEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Register stable switch IDs regardless of the initial permissions."""
    async_add_entities(Outlet(entry.runtime_data, port) for port in PORTS)


class Outlet(DompowerEntity, SwitchEntity):
    """Surface a switch only when authorized and connected."""

    _attr_device_class = SwitchDeviceClass.OUTLET

    def __init__(self, coordinator: DompowerCoordinator, port: int) -> None:
        super().__init__(coordinator, Platform.SWITCH, "outlet", port)
        self._port = port

    @property
    def available(self) -> bool:
        return super().available and self._port in self.coordinator.writable

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.relays[self._port - 1]

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_outlet(self._port, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_outlet(self._port, False)
