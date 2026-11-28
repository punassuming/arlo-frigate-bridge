"""Check the staged migration retains exclusive legacy ownership."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("prepare_legacy_migration", ROOT / "scripts/prepare_legacy_migration.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LegacyMigrationTest(unittest.TestCase):
    def test_reference_package_routes_only_selected_camera(self):
        path = ROOT / "examples/legacy-packages/arlo_frigate.yaml.example"
        source = module.yaml.load(path.read_text(encoding="utf-8"), Loader=module.Loader)
        result = module.prepare(source)
        automations = {a["id"]: a for a in result["automation"]}
        for key, kind in (("arlo_frigate_motion_start", "motion"), ("arlo_frigate_motion_timeout", "motion_timeout")):
            choices = automations[key]["actions"][0]["choose"]
            self.assertIn("is_state", choices[0]["conditions"][0]["value_template"])
            self.assertEqual(choices[0]["sequence"][0]["event_data"]["kind"], kind)
            self.assertIn("not is_state", choices[1]["conditions"][0]["value_template"])
        timer = automations["arlo_frigate_timer_finished"]["actions"][0]["choose"][0]
        self.assertIn("not is_state", timer["conditions"][0]["value_template"])
        restart = automations["arlo_frigate_restart_safety"]["actions"][1]["repeat"]["sequence"]
        self.assertIn("not is_state", restart[0]["value_template"])
        self.assertEqual(len(result["input_boolean"]), 3)
        registration = automations["arlo_bridge_registration_relay"]
        self.assertIn("payload.get('registration') is not none", registration["conditions"][0]["value_template"])
        for key in ("arlo_frigate_motion_start", "arlo_frigate_motion_timeout"):
            self.assertNotIn("dict2items", automations[key]["variables"]["bridge_serial"])
        self.assertIn("trigger.get('data', {})", registration["variables"]["payload"])
        self.assertFalse(registration["triggers"][0]["local_only"])
        dumped = module.yaml.dump(result, Dumper=module.Dumper, sort_keys=False)
        self.assertIn("!secret 'arlo_status_webhook_id'", dumped)

    def test_rejects_unknown_layout(self):
        with self.assertRaises(ValueError):
            module.prepare({"automation": []})
