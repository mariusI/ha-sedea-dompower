"""Allow a manual retry, including when a strip is offline."""

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import DompowerEntry
from .entity import DompowerEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DompowerEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add one refresh button per device."""
    async_add_entities([Refresh(entry.runtime_data, Platform.BUTTON, "refresh")])


class Refresh(DompowerEntity, ButtonEntity):
    """Request a coordinated status read."""

    _attr_device_class = ButtonDeviceClass.UPDATE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        return True

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()
