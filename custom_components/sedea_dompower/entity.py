"""Common identity for every entity on a power strip."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODEL
from .coordinator import DompowerCoordinator


class DompowerEntity(CoordinatorEntity[DompowerCoordinator]):
    """Keep the same unique IDs if the strip's address changes."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DompowerCoordinator,
        platform: str,
        key: str,
        port: int | None = None,
    ) -> None:
        super().__init__(coordinator)
        entry = coordinator.entry
        suffix = key if port is None else f"{key}_{port}"
        self._attr_unique_id = f"{entry.entry_id}_{suffix}"
        self._attr_translation_key = key
        if port is not None:
            self._attr_translation_placeholders = {"port": str(port)}
        # Give the first strip predictable dashboard IDs in every language.
        # HA's entity registry retains user overrides and resolves collisions.
        self.entity_id = f"{platform}.{DOMAIN}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="SEDEA",
            model=f"DOMPOWER {MODEL}",
        )
