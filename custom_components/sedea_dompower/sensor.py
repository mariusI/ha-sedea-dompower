"""Instantaneous measurements and cumulative energy for each outlet."""

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    Platform,
    UnitOfElectricCurrent,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import PORTS
from .coordinator import DompowerCoordinator, DompowerEntry
from .entity import DompowerEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: DompowerEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Use a single sample for every reading on the strip."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            Power(coordinator),
            *(Power(coordinator, port) for port in PORTS),
            *(Current(coordinator, port) for port in PORTS),
            *(Energy(coordinator, port) for port in PORTS),
        ]
    )


class Power(DompowerEntity, SensorEntity):
    """Return one outlet's power or the sum of all six outlets."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_suggested_display_precision = 2

    def __init__(
        self, coordinator: DompowerCoordinator, port: int | None = None
    ) -> None:
        key = "total_power" if port is None else "power"
        super().__init__(coordinator, Platform.SENSOR, key, port)
        self._port = port

    @property
    def native_value(self) -> float:
        watts = self.coordinator.data.watts
        if self._port is None:
            return round(sum(watts), 6)
        return watts[self._port - 1]


class Current(DompowerEntity, SensorEntity):
    """Return the measured current in amperes."""

    _attr_device_class = SensorDeviceClass.CURRENT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE

    def __init__(self, coordinator: DompowerCoordinator, port: int) -> None:
        super().__init__(coordinator, Platform.SENSOR, "current", port)
        self._index = port - 1

    @property
    def native_value(self) -> float:
        return self.coordinator.data.amps[self._index]


class Energy(DompowerEntity, RestoreSensor):
    """Restore the native kWh value without integrating across restarts."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 4

    def __init__(self, coordinator: DompowerCoordinator, port: int) -> None:
        super().__init__(coordinator, Platform.SENSOR, "energy", port)
        self._index = port - 1

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_sensor_data()
        if last and last.native_unit_of_measurement == UnitOfEnergy.KILO_WATT_HOUR:
            self.coordinator.energy.restore(self._index, last.native_value)

    @property
    def native_value(self) -> float:
        return round(self.coordinator.energy.totals[self._index], 9)
