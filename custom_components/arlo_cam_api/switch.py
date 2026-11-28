"""Switch controls for Arlo cameras and Frigate activation."""

from __future__ import annotations

from typing import Awaitable, Callable

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ArloRuntime
from .entity import ArloEntity

CommandFn = Callable[[bool], Awaitable[bool]]
StateFn = Callable[[dict], bool | None]


def _optional_bool(status: dict, key: str) -> bool | None:
    value = status.get(key)
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.lower() in ("true", "false", "on", "off", "1", "0"):
        return value.lower() in ("true", "on", "1")
    return None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    runtime: ArloRuntime = hass.data[DOMAIN][entry.entry_id]
    entities: list[SwitchEntity] = []

    for serial in (runtime.coordinator.data or {}):
        entities.extend(
            [
                ArloCommandSwitch(
                    runtime,
                    serial,
                    "motion_armed",
                    "Motion armed",
                    lambda enabled, serial=serial: runtime.client.arm(serial, enabled),
                    lambda status: str(status["PIRTargetState"]).lower() == "armed" if "PIRTargetState" in status else None,
                    "mdi:motion-sensor",
                ),
                ArloCommandSwitch(
                    runtime,
                    serial,
                    "pir_led",
                    "PIR indicator LED",
                    lambda enabled, serial=serial: runtime.client.set_pir_led(serial, enabled),
                    lambda status: _optional_bool(status, "PIREnableLED"),
                    "mdi:led-on",
                ),
                ArloCommandSwitch(
                    runtime,
                    serial,
                    "microphone",
                    "Microphone",
                    lambda enabled, serial=serial: runtime.client.set_microphone(serial, enabled),
                    lambda status: _optional_bool(status, "AudioMicEnable"),
                    "mdi:microphone",
                ),
                ArloCommandSwitch(
                    runtime,
                    serial,
                    "speaker",
                    "Speaker enabled",
                    lambda enabled, serial=serial: runtime.client.set_speaker(serial, enabled),
                    lambda status: _optional_bool(status, "AudioSpkrEnable"),
                    "mdi:speaker",
                ),
                MotionSpotlightSwitch(runtime, serial),
                NightVisionSwitch(runtime, serial),
                FrigateSwitch(runtime, serial),
            ]
        )

    async_add_entities(entities)


class ArloCommandSwitch(ArloEntity, SwitchEntity):
    """Camera setting showing an acknowledged command or cached status."""

    def __init__(
        self,
        runtime: ArloRuntime,
        serial: str,
        key: str,
        name: str,
        command: CommandFn,
        state: StateFn,
        icon: str,
    ) -> None:
        super().__init__(runtime, serial)
        self._attr_unique_id = f"{serial}_{key}"
        self._attr_name = name
        self._attr_icon = icon
        self._command = command
        self._state = state
        self._optimistic: bool | None = None

    @property
    def is_on(self) -> bool | None:
        return self._optimistic if self._optimistic is not None else self._state(self.status)

    @property
    def assumed_state(self) -> bool:
        return self._optimistic is not None

    async def async_turn_on(self, **kwargs) -> None:
        if not await self._command(True):
            raise HomeAssistantError("Camera did not acknowledge the command")
        self._optimistic = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        if not await self._command(False):
            raise HomeAssistantError("Camera did not acknowledge the command")
        self._optimistic = False
        self.async_write_ha_state()


class MotionSpotlightSwitch(ArloEntity, SwitchEntity):
    """Desired motion policy; acknowledgement is reported separately."""

    _attr_name = "Motion spotlight"
    _attr_icon = "mdi:spotlight-beam"

    def __init__(self, runtime: ArloRuntime, serial: str) -> None:
        super().__init__(runtime, serial)
        self._attr_unique_id = f"{serial}_motion_spotlight"

    @property
    def is_on(self) -> bool | None:
        return self.runtime.spotlight.desired.get(self.serial)

    async def async_turn_on(self, **kwargs) -> None:
        await self.runtime.spotlight.set_desired(self.serial, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        await self.runtime.spotlight.set_desired(self.serial, False)
        self.async_write_ha_state()


class NightVisionSwitch(ArloEntity, SwitchEntity):
    """Persist a separately selected night-vision policy."""

    _attr_name = "Infrared night vision"
    _attr_icon = "mdi:weather-night"

    def __init__(self, runtime: ArloRuntime, serial: str) -> None:
        super().__init__(runtime, serial)
        self._attr_unique_id = f"{serial}_night_vision"

    @property
    def is_on(self) -> bool | None:
        desired = self.runtime.night_vision.desired.get(self.serial)
        return desired if desired is not None else _optional_bool(self.status, "NightVisionMode")

    @property
    def extra_state_attributes(self) -> dict:
        return {"policy_pending": self.runtime.night_vision.pending.get(self.serial)}

    async def async_turn_on(self, **kwargs) -> None:
        await self.runtime.night_vision.set_desired(self.serial, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        await self.runtime.night_vision.set_desired(self.serial, False)
        self.async_write_ha_state()


class FrigateSwitch(ArloEntity, SwitchEntity):
    """Control the matching Frigate camera through MQTT."""

    _attr_name = "Frigate camera enabled"
    _attr_icon = "mdi:cctv"

    def __init__(self, runtime: ArloRuntime, serial: str) -> None:
        super().__init__(runtime, serial)
        self._attr_unique_id = f"{serial}_frigate_enabled"

    @property
    def is_on(self) -> bool | None:
        return self.runtime.frigate_active.get(self.serial)

    async def async_turn_on(self, **kwargs) -> None:
        await self.runtime.set_frigate(self.serial, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        await self.runtime.set_frigate(self.serial, False)
        self.async_write_ha_state()
