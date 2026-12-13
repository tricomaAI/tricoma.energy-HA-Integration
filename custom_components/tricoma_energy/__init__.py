"""tricoma.energy. Keep the outbound gateway independent from portal availability."""
import asyncio

from homeassistant.const import Platform
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .bridge import run
from .energy import EnergyCoordinator

DOMAIN = "tricoma_energy"
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SELECT)


async def async_setup_entry(hass, entry):
    # Preserve the pairing, entity registry and user-defined names during updates.
    old_prefix = "tricoma Energy · "
    if entry.title.startswith(old_prefix):
        host = entry.title.removeprefix(old_prefix)
        settings = dict(entry.data)
        if host == "portal.tricoma.energy" and not settings.get("target"):
            settings["target"] = "https://portal.tricoma.energy"
        hass.config_entries.async_update_entry(entry, data=settings, title="tricoma.energy · " + host)
    session = async_get_clientsession(hass)
    coordinator = EnergyCoordinator(hass, entry, session)
    entry.runtime_data = coordinator
    coordinator.relay = entry.async_create_background_task(
        hass, run(session, entry.data), "tricoma.energy gateway"
    )
    # A new device can be linked before the operator switches the site to HACS.
    # Start forwarding immediately and let the next update discover the chargers.
    try:
        if coordinator.target:
            await coordinator.async_refresh()
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        coordinator.relay.cancel()
        await asyncio.gather(coordinator.relay, return_exceptions=True)
        raise
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    task = entry.runtime_data.relay
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    return True
