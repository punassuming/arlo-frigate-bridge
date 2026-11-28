# Camera capabilities and ownership

| Capability | Owner | Bridge behavior |
| --- | --- | --- |
| Motion events and battery-saving timers | Bridge and Arlo CAM API | Maps known serials to Frigate cameras, sends MQTT commands, and observes confirmed state. |
| Detection, tracked objects, face recognition, recordings, live video | Frigate and its Home Assistant integration | Existing Frigate integration and entities remain in use. |
| Battery, charging, temperature, Wi-Fi and status | Bridge | Reads the Arlo CAM API cache; does not require a live camera poll. |
| Arming, PIR indicator, video quality | Bridge | Sends camera commands; acknowledged values may be shown as assumed, not independently confirmed. |
| Motion spotlight policy | Bridge | Persists desired setting and retries on startup, changes, and registration. A pending problem sensor reports missing acknowledgement. |
| IR night vision, microphone and speaker settings | Bridge | Sends the respective Arlo API setting. Speaker control does not provide two-way talk. |
| Status refresh | Bridge | Offers both a cache refresh and an explicit camera status request. |
| MediaMTX, Arlo API, Frigate configuration | Deployment generator | Renders private deployment files from inventory; it does not deploy them from Home Assistant. |
| Ring camera experiment | Local Scrypted deployment | Preserved separately; not a bridge feature. |

An Arlo API acknowledgement is not a measurement of physical lamp output.
Some camera status fields are missing or cached; an unknown value should not be
interpreted as off. The observed `IRLEDsOn` field behaves like a counter, not
an instantaneous light state. Frigate tracking depends on the Frigate
configuration and remains available only while the corresponding camera is
enabled and sending frames.
