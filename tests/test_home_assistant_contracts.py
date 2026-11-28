"""Regression checks for Home Assistant callback and entity contracts."""

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "custom_components/arlo_cam_api"


class HomeAssistantContractTest(unittest.TestCase):
    def test_mqtt_and_start_callbacks_run_on_event_loop(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text(encoding="utf-8"))
        runtime = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "ArloRuntime")
        methods = {node.name: node for node in runtime.body if isinstance(node, ast.FunctionDef)}
        for name in ("_handle_frigate_state", "_handle_frigate_availability", "_handle_home_assistant_started"):
            self.assertTrue(any(isinstance(dec, ast.Name) and dec.id == "callback" for dec in methods[name].decorator_list), name)

    def test_webhook_sensor_uses_entity_category_enum(self):
        tree = ast.parse((ROOT / "sensor.py").read_text(encoding="utf-8"))
        sensor = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "ArloWebhookSensor")
        category = next(node.value for node in sensor.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "_attr_entity_category" for target in node.targets))
        self.assertIsInstance(category, ast.Attribute)
        self.assertEqual(ast.unparse(category), "EntityCategory.DIAGNOSTIC")

    def test_one_shot_start_listener_is_cleared_when_fired(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text(encoding="utf-8"))
        runtime = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "ArloRuntime")
        method = next(node for node in runtime.body if isinstance(node, ast.FunctionDef) and node.name == "_handle_home_assistant_started")
        self.assertTrue(any(isinstance(node, ast.Assign) and ast.unparse(node) == "self._unsubscribe_home_assistant_started = None" for node in method.body))
