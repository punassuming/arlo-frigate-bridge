"""Binary sensors for Arlo Cam API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ArloRuntime
from .entity import ArloEntity


@dataclass(frozen=True, kw_only=True)
class ArloBinaryDescription(BinarySensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], bool | None]


BINARY_SENSORS = (
    ArloBinaryDescription(key="charging", name="Charging", device_class=BinarySensorDeviceClass.BATTERY_CHARGING, value_fn=lambda s: str(s["ChargingState"]).lower() == "on" if "ChargingState" in s else None),
    ArloBinaryDescription(key="critical_battery", name="Critical battery", device_class=BinarySensorDeviceClass.PROBLEM, value_fn=lambda s: bool(int(s["CriticalBatStatus"] or 0)) if "CriticalBatStatus" in s else None),
    ArloBinaryDescription(key="spotlight", name="Spotlight reported enabled", icon="mdi:spotlight-beam", value_fn=lambda s: s.get("SpotlightEnabled") if isinstance(s.get("SpotlightEnabled"), bool) else None),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    runtime: ArloRuntime = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        ArloBinarySensor(runtime, serial, description)
        for serial in (runtime.coordinator.data or {})
        for description in BINARY_SENSORS
    ] + [SpotlightPendingSensor(runtime, serial) for serial in (runtime.coordinator.data or {})])


class ArloBinarySensor(ArloEntity, BinarySensorEntity):
    entity_description: ArloBinaryDescription

    def __init__(self, runtime: ArloRuntime, serial: str, description: ArloBinaryDescription) -> None:
        super().__init__(runtime, serial)
        self.entity_description = description
        self._attr_unique_id = f"{serial}_{description.key}"

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value_fn(self.status)


class SpotlightPendingSensor(ArloEntity, BinarySensorEntity):
    """Show whether the desired motion policy lacks an acknowledgement."""

    _attr_name = "Motion spotlight policy pending"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, runtime: ArloRuntime, serial: str) -> None:
        super().__init__(runtime, serial)
        self._attr_unique_id = f"{serial}_motion_spotlight_pending"

    @property
    def is_on(self) -> bool | None:
        return self.runtime.spotlight.pending.get(self.serial)
