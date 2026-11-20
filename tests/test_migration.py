"""Check that migration routing cannot target unmapped cameras."""

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

path = Path(__file__).resolve().parents[1] / "custom_components/arlo_cam_api/migration.py"
spec = importlib.util.spec_from_file_location("migration", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class MigrationTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.runtime = Mock()
        self.runtime.configured_serials = {"migrated"}
        self.runtime.motion_started = AsyncMock()
        self.runtime.motion_stopped = AsyncMock()
        self.runtime.coordinator.async_request_refresh = AsyncMock()

    async def test_only_mapped_camera_events_are_routed(self):
        self.assertFalse(await module.handle_migration_event(self.runtime, {"serial_number": "legacy", "kind": "motion"}))
        self.assertTrue(await module.handle_migration_event(self.runtime, {"serial_number": "migrated", "kind": "motion"}))
        self.runtime.motion_started.assert_awaited_once_with("migrated")
        self.assertTrue(await module.handle_migration_event(self.runtime, {"serial_number": "migrated", "kind": "motion_timeout"}))
        self.runtime.motion_stopped.assert_awaited_once_with("migrated")

    async def test_registration_reapplies_and_invalid_events_are_ignored(self):
        self.assertTrue(await module.handle_migration_event(self.runtime, {"serial_number": "migrated", "kind": "registration"}))
        self.runtime.spotlight.schedule.assert_called_once_with("migrated")
        self.assertFalse(await module.handle_migration_event(self.runtime, {"serial_number": "migrated", "kind": "bad"}))
        self.assertFalse(await module.handle_migration_event(self.runtime, None))
