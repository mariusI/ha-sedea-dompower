"""Report relay state independently of the permission to switch it."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import PORTS
from .coordinator import DompowerCoordinator, DompowerEntry
from .entity import DompowerEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: DompowerEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Expose the connection and all six relay positions."""
    coordinator = entry.runtime_data
    async_add_entities(
        [Connection(coordinator), *(Relay(coordinator, port) for port in PORTS)]
    )


class Connection(DompowerEntity, BinarySensorEntity):
    """Report a failed poll as disconnected instead of unavailable."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: DompowerCoordinator) -> None:
        super().__init__(coordinator, Platform.BINARY_SENSOR, "connected")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def extra_state_attributes(self) -> dict[str, list[int]]:
        return {"writable": sorted(self.coordinator.writable)}


class Relay(DompowerEntity, BinarySensorEntity):
    """Read the actual relay position, even on a protected outlet."""

    def __init__(self, coordinator: DompowerCoordinator, port: int) -> None:
        super().__init__(coordinator, Platform.BINARY_SENSOR, "relay", port)
        self._index = port - 1

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.relays[self._index]
