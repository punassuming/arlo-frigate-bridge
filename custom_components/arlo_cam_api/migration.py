"""Route explicitly migrated cameras from a trusted Home Assistant event."""

MIGRATION_EVENT = "arlo_frigate_bridge_migration"


async def handle_migration_event(runtime, data):
    """Accept only known events for cameras currently owned by this bridge."""
    if not isinstance(data, dict):
        return False
    serial = data.get("serial_number")
    kind = data.get("kind")
    if not isinstance(serial, str) or serial not in runtime.configured_serials:
        return False
    if kind == "motion":
        await runtime.motion_started(serial)
    elif kind == "motion_timeout":
        await runtime.motion_stopped(serial)
    elif kind == "registration":
        runtime.spotlight.schedule(serial)
        runtime.night_vision.schedule(serial)
        await runtime.coordinator.async_request_refresh()
    else:
        return False
    return True
