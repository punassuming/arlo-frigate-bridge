# Home Assistant companions

The bridge, Frigate integration, and Advanced Camera Card are separate Home
Assistant components. This guide uses HACS and the Home Assistant UI; it does
not modify Home Assistant's internal storage.

1. Install HACS using its current official instructions and confirm the MQTT
   integration is connected to the broker used by Frigate.
2. In HACS, add `https://github.com/punassuming/arlo-frigate-bridge` as a
   custom **Integration** repository. Install a published revision containing
   the required bridge features, restart Home Assistant, then add the bridge in
   Settings > Devices & services. Follow [installation](INSTALLATION.md) to
   configure its serial-to-camera map, MQTT prefix, and webhook entry ID.
3. In HACS, install the **Frigate** integration, restart Home Assistant, and add
   it under Settings > Devices & services with the reachable Frigate URL. Verify
   its MQTT entities and media access.
4. In HACS, install **Advanced Camera Card**, follow its resource setup if
   needed, and add a card for the Frigate camera entities to a dashboard.
   Verify live view and recordings using the installed card's documentation.
5. Move one camera at a time from the legacy package to the bridge as described
   in [installation](INSTALLATION.md). Verify motion, video, recording, and
   shutdown before proceeding. Do not run both controllers for one camera.

The repository branch under development may be newer than the default GitHub
branch. A HACS install of the default branch does not install local uncommitted
changes. Confirm the selected published revision before generating production
webhooks or disabling existing automations.

References: [HACS](https://hacs.xyz/), [Frigate integration](https://github.com/blakeblackshear/frigate-hass-integration),
[Advanced Camera Card](https://github.com/dermotduffy/advanced-camera-card).
