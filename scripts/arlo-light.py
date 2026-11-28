#!/usr/bin/env python3
"""Set Arlo night-vision or motion-spotlight policy through Arlo CAM API."""

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def camera_serial(camera, mapping_file, mediamtx_file):
    """Match a MediaMTX path's camera IP to the private serial inventory."""
    path_name = camera if camera.startswith("arlo_") else "arlo_" + camera
    lines = mediamtx_file.read_text(encoding="utf-8").splitlines()
    in_path = False
    address = None
    for line in lines:
        if re.match(r"^  [\w-]+:\s*(?:#.*)?$", line):
            in_path = line.strip().split(":", 1)[0] == path_name
        elif in_path:
            match = re.match(r"^\s+source:\s*rtsp://([^/:\s]+)", line)
            if match:
                address = match.group(1)
                break
    if not address:
        raise ValueError(f"No RTSP source found for {path_name} in {mediamtx_file}")
    entries = json.loads(mapping_file.read_text(encoding="utf-8"))
    matches = [entry["serial_number"] for entry in entries if entry.get("ip") == address]
    if len(matches) != 1:
        raise ValueError(f"Expected one serial mapping for {path_name}; found {len(matches)}")
    return matches[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("camera", choices=["gate", "garage", "porch", "arlo_gate", "arlo_garage", "arlo_porch"])
    parser.add_argument("control", choices=["ir", "motion-spotlight"])
    parser.add_argument("state", choices=["on", "off"])
    parser.add_argument("--api", default="http://127.0.0.1:5000", help="Arlo CAM API base URL (default: local host port 5000)")
    parser.add_argument("--serials", type=Path, default=ROOT / "arlo_serials.json")
    parser.add_argument("--mediamtx", type=Path, default=ROOT / "mediamtx.yml")
    parser.add_argument("--dry-run", action="store_true", help="Show the request without sending it")
    args = parser.parse_args()
    enabled = args.state == "on"
    values = {"NightVisionMode": enabled} if args.control == "ir" else {
        "NightModeLightSourceAlert": int(enabled),
        "NightVisionMode": True,
        "PIRAction": "Stream+Spotlight" if enabled else "Stream",
    }
    try:
        serial = camera_serial(args.camera, args.serials, args.mediamtx)
        url = args.api.rstrip("/") + "/device/" + urllib.parse.quote(serial, safe="") + "/registerset"
        if args.dry_run:
            print(f"{args.camera}: {args.control} {args.state}; payload {json.dumps(values)} (not sent)")
            return 0
        request = urllib.request.Request(url, json.dumps(values).encode(), {"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=15) as response:
            result = json.load(response)
        if result.get("result") is not True:
            raise ValueError(f"API did not report success: {result!r}")
        print(f"{args.camera}: {args.control} {args.state} request accepted; verify camera behavior separately.")
        return 0
    except (OSError, ValueError, KeyError, TypeError, urllib.error.URLError) as exc:
        print(f"Command failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
