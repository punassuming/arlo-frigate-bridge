"""Persist and reapply desired motion spotlight settings."""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

_LOGGER = logging.getLogger(__name__)


class SpotlightManager:
    """Manage desired policy separately from camera-reported state."""

    def __init__(self, client, store, notify: Callable[[], None], create_task: Callable[[Awaitable], asyncio.Task], *, policy: str = "spotlight", locks: dict | None = None):
        self.client = client
        self.store = store
        self.notify = notify
        self.create_task = create_task
        self.policy = policy
        self.locks = locks if locks is not None else {}
        self.desired: dict[str, bool] = {}
        self.pending: dict[str, bool] = {}
        self.tasks: dict[str, asyncio.Task] = {}

    async def load(self, camera_map: dict[str, str], defaults: dict[str, bool] | None = None) -> None:
        saved = await self.store.async_load() or {}
        self.desired = {str(k): v for k, v in saved.items() if isinstance(v, bool)}
        changed = False
        defaults = defaults or {}
        for serial, name in camera_map.items():
            if self.policy == "spotlight" and isinstance(defaults.get(name), bool) and serial not in self.desired:
                self.desired[serial] = defaults[name]
                changed = True
        if changed:
            await self.store.async_save(self.desired)

    async def set_desired(self, serial: str, enabled: bool) -> None:
        self.desired[serial] = enabled
        await self.store.async_save(self.desired)
        self.schedule(serial)

    def schedule(self, serial: str) -> None:
        if serial not in self.desired:
            return
        old = self.tasks.pop(serial, None)
        if old:
            old.cancel()
        self.pending[serial] = True
        self.notify()
        self.tasks[serial] = self.create_task(self._apply(serial))

    async def _apply(self, serial: str) -> None:
        try:
            for delay in (0, 5, 15):
                if delay:
                    await asyncio.sleep(delay)
                enabled = self.desired.get(serial)
                if enabled is None:
                    return
                try:
                    payload = {
                        "NightModeLightSourceAlert": int(enabled),
                        "PIRAction": "Stream+Spotlight" if enabled else "Stream",
                    } if self.policy == "spotlight" else {"NightVisionMode": enabled}
                    async with self.locks.setdefault(serial, asyncio.Lock()):
                        accepted = await self.client.register_set(serial, payload)
                except Exception as err:
                    _LOGGER.warning("%s policy request failed: %s", self.policy, type(err).__name__)
                    accepted = False
                if accepted:
                    self.pending[serial] = False
                    self.notify()
                    return
            _LOGGER.warning("Camera did not acknowledge %s policy; retry on next registration or switch change", self.policy)
        finally:
            if self.tasks.get(serial) is asyncio.current_task():
                self.tasks.pop(serial, None)

    def close(self) -> None:
        for task in self.tasks.values():
            task.cancel()
        self.tasks.clear()
