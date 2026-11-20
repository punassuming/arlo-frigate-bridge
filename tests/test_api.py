"""Verify camera API responses are interpreted as acknowledgements."""

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

fake_aiohttp = types.ModuleType("aiohttp")
fake_aiohttp.ClientError = type("ClientError", (Exception,), {})
fake_aiohttp.ClientResponseError = type("ClientResponseError", (fake_aiohttp.ClientError,), {})
fake_aiohttp.ClientSession = object
path = Path(__file__).resolve().parents[1] / "custom_components/arlo_cam_api/api.py"
spec = importlib.util.spec_from_file_location("arlo_api_test", path)
module = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"aiohttp": fake_aiohttp}):
    spec.loader.exec_module(module)


class ApiTest(unittest.IsolatedAsyncioTestCase):
    async def test_register_set_requires_boolean_true(self):
        client = module.ArloCamApiClient(None, "http://camera.local")
        client._request = AsyncMock(side_effect=[{"result": True}, {"result": False}, {"result": "false"}, {}])
        self.assertTrue(await client.register_set("camera", {"PIRAction": "Stream"}))
        self.assertFalse(await client.register_set("camera", {}))
        self.assertFalse(await client.register_set("camera", {}))
        self.assertFalse(await client.register_set("camera", {}))

    async def test_arm_does_not_override_light_policy(self):
        client = module.ArloCamApiClient(None, "http://camera.local")
        client.register_set = AsyncMock(return_value=True)
        self.assertTrue(await client.arm("camera", True))
        client.register_set.assert_awaited_once_with("camera", {"PIRTargetState": "Armed", "PIRStartSensitivity": 80})
