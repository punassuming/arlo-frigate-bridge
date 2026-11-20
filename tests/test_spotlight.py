"""Exercise desired spotlight policy without a live camera."""

import asyncio
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

path = Path(__file__).resolve().parents[1] / "custom_components/arlo_cam_api/spotlight.py"
spec = importlib.util.spec_from_file_location("spotlight", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Store:
    def __init__(self, value=None):
        self.value = value

    async def async_load(self):
        return self.value

    async def async_save(self, value):
        self.value = dict(value)


class SpotlightTest(unittest.IsolatedAsyncioTestCase):
    async def test_defaults_restore_and_registration_reapply(self):
        store = Store()
        client = type("Client", (), {})()
        client.register_set = AsyncMock(return_value=True)
        manager = module.SpotlightManager(client, store, lambda: None, asyncio.create_task)
        await manager.load({"gate-serial": "arlo_gate", "porch-serial": "arlo_porch"}, {"arlo_gate": False})
        self.assertEqual(store.value, {"gate-serial": False})
        manager.schedule("gate-serial")
        await manager.tasks["gate-serial"]
        client.register_set.assert_awaited_once_with("gate-serial", {"NightModeLightSourceAlert": 0, "PIRAction": "Stream"})
        self.assertFalse(manager.pending["gate-serial"])
        await manager.set_desired("gate-serial", True)
        await manager.tasks["gate-serial"]
        restored = module.SpotlightManager(client, store, lambda: None, asyncio.create_task)
        await restored.load({"gate-serial": "arlo_gate"})
        self.assertTrue(restored.desired["gate-serial"])
        self.assertNotIn("porch-serial", restored.desired)

    async def test_failure_is_pending_and_retries_are_bounded(self):
        client = type("Client", (), {})()
        client.register_set = AsyncMock(side_effect=[False, OSError("offline"), False])
        manager = module.SpotlightManager(client, Store(), lambda: None, asyncio.create_task)
        await manager.load({"gate": "arlo_gate"}, {"arlo_gate": False})
        with patch.object(module.asyncio, "sleep", new=AsyncMock()):
            manager.schedule("gate")
            await manager.tasks["gate"]
        self.assertEqual(client.register_set.await_count, 3)
        self.assertTrue(manager.pending["gate"])

    async def test_unknown_registration_does_not_send(self):
        client = type("Client", (), {})()
        client.register_set = AsyncMock()
        manager = module.SpotlightManager(client, Store(), lambda: None, asyncio.create_task)
        await manager.load({})
        manager.schedule("unknown")
        self.assertFalse(manager.tasks)
        client.register_set.assert_not_awaited()

    async def test_night_vision_is_independent_and_restored(self):
        store = Store()
        client = type("Client", (), {})()
        client.register_set = AsyncMock(return_value=True)
        manager = module.SpotlightManager(client, store, lambda: None, asyncio.create_task, policy="night_vision")
        await manager.load({"gate": "arlo_gate"})
        self.assertEqual(manager.desired, {})
        await manager.set_desired("gate", False)
        await manager.tasks["gate"]
        client.register_set.assert_awaited_once_with("gate", {"NightVisionMode": False})
        restored = module.SpotlightManager(client, store, lambda: None, asyncio.create_task, policy="night_vision")
        await restored.load({"gate": "arlo_gate"})
        self.assertFalse(restored.desired["gate"])
