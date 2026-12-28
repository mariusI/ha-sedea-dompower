"""Local support for the SEDEA DOMPOWER 531006 power strip."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import DompowerCoordinator, DompowerEntry

PLATFORMS = (Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SENSOR, Platform.SWITCH)


async def async_setup_entry(hass: HomeAssistant, entry: DompowerEntry) -> bool:
    """Set up a device, asking HA to retry if the first poll fails."""
    coordinator = DompowerCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DompowerEntry) -> bool:
    """Unload all listeners. The HTTP session belongs to Home Assistant."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
