# Mapping the working reference deployment

Use the local `arlo-cam-api/` folder only to populate private inventory values;
do not copy its databases, scripts, credentials, or literal webhook IDs.

| Reference file | Private inventory / generated result |
| --- | --- |
| `config.yaml` | `arlo_cam_api` defaults; generated webhook URLs replace literal IDs. |
| `mediamtx.yml` | Camera `address` values; generator applies the working UDP/on-demand/one-reader policy. |
| `frigate/config.yml` | `frigate.mqtt`, `frigate.baseline`, and each camera's detect/motion settings. |
| `docker-compose.yml` | `deployment` image pins and `camera_host` API binding; Frigate remains on its existing host. |
| `arlo_serials.json` | Each camera's private `serial`, `address`, and `id`. |
| `webhooks.yaml` | Not migrated; generated entry-based paths replace it. |
| `camera_off.sh` | Not migrated; Home Assistant restart safety publishes the off commands. |

Start from `inventory.example.yaml`, transfer every global Frigate setting into
`frigate.baseline`, then transfer each Arlo camera's serial, address, detection
dimensions, FPS, and motion mask. Generate a patch, merge it against a private
copy of the existing Frigate config, compare it with the working configuration,
and validate before deployment.

## Staged Home Assistant cutover

For the reference legacy package, prepare an offline candidate with:

```sh
python scripts/prepare_legacy_migration.py --source /private/arlo_frigate.yaml --output /private/arlo_frigate.migration.yaml
```

The script refuses to overwrite the source or an existing output. It adds one
restored Home Assistant helper per camera (`input_boolean.<camera>_bridge_control`),
exclusive motion/timeout branches, legacy timer/restart guards, and a
registration relay. New helpers default off until enabled. Inspect the complete
candidate against the actual package and validate it in Home Assistant before
replacing anything. Set up the bridge mapping for one camera, cancel its legacy
timer, then enable that camera's helper; switch it off for rollback. Do not map
a camera until ready: bridge startup also commands mapped cameras off.
The registration relay retains the reference deployment's externally reachable
webhook behavior because its API currently uses an external Home Assistant URL.
The final bridge webhooks are local-only; first verify that the camera host can
reach an internal Home Assistant URL with working TLS and that Home Assistant
recognizes the request as local. Do not switch URLs until this has been tested.

The API sends a single motion and timeout webhook for every camera. Home
Assistant permits only one owner for a webhook ID, so do not add a second
automation with the same ID. During migration, keep the existing webhook
automations as the sole receivers and replace their action branches with a
mutually exclusive choice: for a migrated camera, fire the trusted Home
Assistant event below; for every other camera, execute the original legacy
MQTT/timer sequence. Use `motion_timeout` for the timeout webhook. The `serial`
must be the mapped serial, including when the old package matched by IP; skip
and alert if it cannot be resolved.

```yaml
event: arlo_frigate_bridge_migration
event_data:
  kind: motion
  serial_number: "{{ serial }}"
```

Add only the migrated camera's serial-to-Frigate mapping in the bridge options.
The bridge ignores events for unmapped cameras. Filter migrated cameras out of
the legacy timer-finished and restart-safety MQTT actions as well, and cancel
their legacy timers before cutover. Keep legacy hardware controls until the
replacement entities and dashboard references have been verified.

The existing status webhook also receives registration payloads. Preserve any
existing status handling and fire the same event with `kind: registration` only
when the payload has `registration` and identifies a migrated camera. This
reapplies that camera's desired spotlight policy after registration. Do not
forward ordinary status payloads as registrations.

Back up the live Home Assistant configuration and API config before editing;
validate the full Home Assistant configuration, load the changed automations,
and verify which controller receives one camera's motion, timeout, restart and
registration events. If a test fails, restore the backup and remove that
camera's bridge mapping. Repeat for each camera. After all cameras are migrated,
render with the real bridge entry ID and switch all four API webhook URLs to
the generated bridge paths; remove the temporary routing and legacy packages
only after all flows pass. Never deploy a `--bootstrap` render to production.
