"""3D Printer Energy Manager."""
from pathlib import Path
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.helpers import config_validation as cv
from .const import DOMAIN

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

async def async_setup(hass, config):
    await hass.http.async_register_static_paths([
        StaticPathConfig("/printer_energy_manager/card.js",
                         str(Path(__file__).parent / "www" / "card.js"), False)
    ])
    return True

async def async_setup_entry(hass, entry):
    from .coordinator import Tracker
    tracker = Tracker(hass, entry)
    await tracker.start()
    entry.runtime_data = tracker
    from .dashboard_resources import ensure_resource
    tracker.resource_status = await ensure_resource(hass)
    try:
        await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR, Platform.BUTTON])
    except Exception:
        await tracker.stop()
        raise
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True

async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR, Platform.BUTTON]):
        return False
    await entry.runtime_data.stop()
    return True

async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
