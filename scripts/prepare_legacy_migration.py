#!/usr/bin/env python3
"""Prepare, but do not install, a legacy Home Assistant migration package."""

from __future__ import annotations

import argparse
from pathlib import Path
import re

import yaml


class Secret(str):
    """Keep Home Assistant secret references opaque while rendering YAML."""


class Loader(yaml.SafeLoader):
    pass


class Dumper(yaml.SafeDumper):
    pass


Loader.add_constructor("!secret", lambda loader, node: Secret(loader.construct_scalar(node)))
Dumper.add_representer(Secret, lambda dumper, value: dumper.represent_scalar("!secret", value))

BRIDGE_SELECTED = "camera != '' and is_state('input_boolean.' ~ camera ~ '_bridge_control', 'on')"
LEGACY_SELECTED = "camera != '' and not is_state('input_boolean.' ~ camera ~ '_bridge_control', 'on')"


def prepare(package: dict) -> dict:
    """Transform the known legacy package into exclusive per-camera routing."""
    if not isinstance(package, dict) or not isinstance(package.get("automation"), list):
        raise ValueError("Expected a Home Assistant package with automations")
    automations = {entry.get("id"): entry for entry in package["automation"]}
    ids = ("arlo_frigate_motion_start", "arlo_frigate_motion_timeout", "arlo_frigate_timer_finished", "arlo_frigate_restart_safety")
    if any(name not in automations for name in ids):
        raise ValueError("Legacy automation IDs do not match the supported reference package")
    camera_by_serial = automations[ids[0]]["variables"]["camera_by_serial"]
    if not isinstance(camera_by_serial, dict) or not camera_by_serial:
        raise ValueError("Legacy camera mapping is missing")
    cameras = list(dict.fromkeys(camera_by_serial.values()))
    if len(cameras) != len(camera_by_serial) or any(not isinstance(c, str) or not re.fullmatch(r"[a-z0-9_]+", c) for c in cameras):
        raise ValueError("Legacy camera mapping must be one-to-one and use safe camera IDs")
    helpers = package.setdefault("input_boolean", {})
    for camera in cameras:
        key = f"{camera}_bridge_control"
        if key in helpers:
            raise ValueError(f"Migration helper already exists: {key}")
        helpers[key] = {"name": f"{camera} bridge control"}
    for automation_id, kind in ((ids[0], "motion"), (ids[1], "motion_timeout")):
        automation = automations[automation_id]
        if automation["variables"]["camera_by_serial"] != camera_by_serial:
            raise ValueError("Motion and timeout mappings differ")
        choices = automation["actions"][0]["choose"]
        legacy = choices[0]
        if legacy["conditions"][0].get("value_template") != "{{ camera != '' }}":
            raise ValueError("Unsupported legacy motion condition")
        legacy["conditions"][0]["value_template"] = "{{ " + LEGACY_SELECTED + " }}"
        automation["variables"]["bridge_serial"] = "{% for key, value in camera_by_serial.items() %}{% if value == camera %}{{ key }}{% endif %}{% endfor %}"
        choices.insert(0, {
            "conditions": [{"condition": "template", "value_template": "{{ " + BRIDGE_SELECTED + " }}"}],
            "sequence": [{"event": "arlo_frigate_bridge_migration", "event_data": {"kind": kind, "serial_number": "{{ bridge_serial }}"}}],
        })
    timer_choice = automations[ids[2]]["actions"][0]["choose"][0]
    if timer_choice["conditions"][0].get("value_template") != "{{ camera != '' }}":
        raise ValueError("Unsupported legacy timer condition")
    timer_choice["conditions"][0]["value_template"] = "{{ " + LEGACY_SELECTED + " }}"
    restart = automations[ids[3]]["actions"][1]["repeat"]
    if set(restart["for_each"]) != set(cameras):
        raise ValueError("Legacy restart list differs from camera mapping")
    restart["sequence"].insert(0, {"condition": "template", "value_template": "{{ not is_state('input_boolean.' ~ repeat.item ~ '_bridge_control', 'on') }}"})
    package["automation"].append({
        "id": "arlo_bridge_registration_relay",
        "alias": "Arlo - Relay bridge registration",
        # Match the existing legacy webhook policy: the reference deployment
        # delivers through its external HA URL. The ID remains a HA secret.
        "triggers": [{"trigger": "webhook", "webhook_id": Secret("arlo_status_webhook_id"), "allowed_methods": ["POST"], "local_only": False}],
        "variables": {
            "camera_by_serial": camera_by_serial,
            "payload": "{% set j = trigger.get('json', {}) %}{% set d = trigger.get('data', {}) %}{{ j if j is mapping and j else d }}",
            "serial": "{{ payload.get('serial_number', '') if payload is mapping else '' }}",
            "camera": "{{ camera_by_serial.get(serial, '') }}",
        },
        "conditions": [{"condition": "template", "value_template": "{{ payload is mapping and payload.get('registration') is not none and " + BRIDGE_SELECTED + " }}"}],
        "actions": [{"event": "arlo_frigate_bridge_migration", "event_data": {"kind": "registration", "serial_number": "{{ serial }}"}}],
        "mode": "parallel", "max": 20,
    })
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Output must differ from the source package")
    if args.output.exists():
        parser.error("Output already exists; choose a new path")
    try:
        package = yaml.load(args.source.read_text(encoding="utf-8"), Loader=Loader)
        result = prepare(package)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(yaml.dump(result, Dumper=Dumper, sort_keys=False, allow_unicode=True), encoding="utf-8")
    except (KeyError, IndexError, TypeError, ValueError, yaml.YAMLError, OSError) as exc:
        parser.error(str(exc))
    print("Prepared migration package; no Home Assistant files were changed.")


if __name__ == "__main__":
    main()
