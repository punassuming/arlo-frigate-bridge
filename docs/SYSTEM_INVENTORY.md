# Arlo, Frigate, and Home Assistant system inventory

This repository is the intended home for the integration and its deployment
materials. The files here are not automatically deployed: the observed running
system on 2026-11-14 still uses the legacy Home Assistant packages and camera
host configuration described below. Package files were present and matched the
previous local copies; whether Home Assistant loaded them and whether a full
motion-to-recording cycle succeeds were not tested.

## Sources consolidated here

| Source | Contents and provenance |
| --- | --- |
| [Arlo Frigate Bridge](https://github.com/punassuming/arlo-frigate-bridge) | HACS integration, generator, and docs at the repository root. The imported local checkout was branch `agent/rename-arlo-frigate-bridge`, commit `8e069141c77b75e3f0a712665871b739a3eb7cb6`; GitHub `main` was `80cddac949dd0efc43bf7266c7036ac06e227ba6` when checked. The rename branch is not proof that `main` includes these changes. |
| Home Assistant `arlo-cam-api/configs` | [Sanitized legacy package examples](../examples/legacy-packages/). Camera serials and addresses are placeholders; webhook IDs remain Home Assistant `!secret` references. They are reference files, not ready-to-deploy configuration. |
| Home Assistant `arlo-cam-api/Frigate_HASS_setup.md` | Historical copy of upstream Frigate integration documentation; consult the [Frigate integration project](https://github.com/blakeblackshear/frigate-hass-integration) for current behavior. |
| Home Assistant `arlo-cam-api/vendor` | Reference checkouts of [Advanced Camera Card](https://github.com/dermotduffy/advanced-camera-card) at `d2ce00c4` and [Frigate Home Assistant integration](https://github.com/blakeblackshear/frigate-hass-integration) at `5469382`. They remain independent third-party repositories and are not copied here. |
| [brianschrameck/arlo-cam-api](https://github.com/brianschrameck/arlo-cam-api) | Upstream server used by the deployed `bschrameck/arlo-cam-api` image. Source checked at `01489ea9b14bcc44bf115c271a3ff5c92f866849`; no license file was found in that checkout, so its source is not copied here. The running `latest` image was not tied to that commit. |
| [orrpan/arlo-cam-api-hass](https://github.com/orrpan/arlo-cam-api-hass) | A different fork of the API with Home Assistant add-on packaging; it is not the same project as this bridge and was not observed as the running server. |

The two vendor checkouts remain separate Git repositories at their original
locations. Do not mix generated private inventories,
camera databases, webhooks, credentials, or recordings into version control.

## Observed system

On 2026-11-14, Home Assistant's config entries included MQTT, HACS, and the
Frigate integration; no Arlo Frigate Bridge entry was found. Its configuration
includes the `packages` directory. The entity registry contains the legacy
Arlo timers, automation and hardware entities, plus Frigate camera, motion,
person occupancy, person count, and recognized-face entities for the three
cameras. Registry entries do not by themselves prove the entities are currently
available or that an automation has fired.

The existing dashboard references `custom:advanced-camera-card`, Frigate camera
entities, and legacy MQTT Arlo hardware entities. The bridge uses different
entity unique IDs from those legacy MQTT entities. A cutover must inventory and
migrate dashboard and automation references, or deliberately retain compatible
entity IDs; verify the resulting entities and views rather than assuming they
remain unchanged. Preserve the existing Frigate integration and its entities.

The `frigate` SSH host is a Proxmox LXC. Its Docker Compose project is
`/opt/arlo-cam-api` (`/home/ra/arlo` is a symlink). Arlo CAM API, MediaMTX,
Frigate, and Scrypted were running; Frigate reported healthy. Scrypted uses host
networking. The owner identifies it as an unfinished attempt to bring Ring
cameras into Frigate; the Ring plugin is present, but the device configuration
and dependencies have not been verified. Preserve its service and data. Frigate media is
mounted from `/mnt/frigate-media`. `/dev/dri` and `/dev/accel/accel0` are
present; the reviewed Frigate config selects Intel QSV and an OpenVINO NPU.

The three configured cameras are `arlo_gate`, `arlo_garage`, and `arlo_porch`.
Frigate's effective configuration reported `person` as the tracked object class,
with face recognition and semantic search enabled. Frigate performs these
functions; the bridge handles Arlo controls and camera enable/disable.
Arlo CAM API receives camera events and sends motion and timeout webhooks to
Home Assistant. The legacy package maps serial or IP to a camera and publishes
Frigate enable/disable commands via MQTT. Motion starts a three-minute safety
timer; timeout replaces it with a 30-second tail; expiry and restart protection
turn cameras off. Frigate consumes on-demand MediaMTX RTSP paths and stores
recordings. Camera defaults in the reviewed Frigate YAML are enabled, so runtime
state must be checked independently. The bridge is a proposed replacement for
the legacy packages, not confirmed installed.

MediaMTX uses UDP camera sources, on-demand connections, and a single reader per
path. The observed Frigate config uses 1920 × 1072 detection at 5 fps; live
retention is one day continuous, two days motion, 30 days each for alerts and
detections, and one day for snapshots. A separate local Frigate checkout had a
14-day detection setting and lacked the Scrypted Compose service. Review the
live stack and storage before changing either configuration.

## Operational details and limitations

- Upstream describes base-station emulation: cameras use the base-station Wi-Fi
  pairing path, not their native direct Wi-Fi join. Camera traffic normally
  targets port 4000 on its DHCP gateway and may require network redirection.
  The actual access-point and NAT rules in this household remain unverified.
- Upstream warns camera settings can revert on re-registration. Verify any
  desired reapplication policy and battery effects before automating it.
- The bridge creates separate Arlo hardware entities and Frigate video devices,
  follows confirmed Frigate MQTT state, and uses local webhooks. Its generator
  produces a camera-host stack and a merged Frigate config from a private
  inventory; generated output is not evidence of deployment.
- The legacy package's motion-spotlight REST command contains an API host
  placeholder, and its arm request includes `PIRAction: Stream`; verify behavior
  before relying on it to preserve spotlight settings. The bridge instead uses
  a minimal arm register set. Do not run both motion controllers for the same
  camera during migration.
- The checked upstream tested-device list does not include Pro 4; observed
  VMC4041 hostnames and local configuration support the user's identification,
  but model behavior and every control require device-level verification.
- The legacy package webhooks are configured with `local_only: false`; the
  bridge describes local-only webhook handling. Check actual network exposure
  and webhook routes rather than assuming either is deployed or protected.

## Camera light command

`scripts/arlo-light.py` sends register-set requests through the existing API.
Supply paths to the private camera serial export and MediaMTX config; they are
not included in this repository. Use `--dry-run` first.

```sh
python scripts/arlo-light.py gate ir on --serials /private/arlo_serials.json --mediamtx /private/mediamtx.yml --dry-run
python scripts/arlo-light.py gate ir on --serials /private/arlo_serials.json --mediamtx /private/mediamtx.yml --api http://FRIGATE_HOST:5000
python scripts/arlo-light.py garage motion-spotlight off --serials /private/arlo_serials.json --mediamtx /private/mediamtx.yml --api http://FRIGATE_HOST:5000
```

Use `gate`, `garage`, or `porch`, and `on` or `off`. IR sets night-vision mode;
motion spotlight controls future PIR behavior and also enables night vision.
Neither is a verified immediate lamp command. An API acknowledgement is not
proof of the resulting physical light state. This command has not been deployed
to the host or tested against a camera.

## Next steps

Reconcile the running Compose and Frigate config with private inventory, account
for Scrypted, move secrets out of tracked files, restrict API access, and pin
images. Validate generation, backups, restore, and rollback. Migrate one camera
at a time following [installation and migration](INSTALLATION.md), disable its
legacy automations, and verify motion, video, recording, and timer shutdown
before migrating the others. Preserve the vendor projects' independent update
and license boundaries.
