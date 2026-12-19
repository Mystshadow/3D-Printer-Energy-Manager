"""Register only this integration's Lovelace resource, in UI storage mode."""
import asyncio
import logging
from urllib.parse import urlsplit
from .const import DOMAIN, VERSION

_LOGGER = logging.getLogger(__name__)
CARD_PATH = f"/{DOMAIN}/card.js"
CARD_URL = f"{CARD_PATH}?v={VERSION}"


def own_resource(item):
    try:
        url = urlsplit(item.get("url", ""))
        return not url.scheme and not url.netloc and url.path == CARD_PATH
    except (ValueError, TypeError):
        return False


async def sync_collection(collection):
    """Load lazily, then update in place. Never mutate unrelated resources."""
    if not getattr(collection, "loaded", False):
        await collection.async_load()
        # Older HA versions expose a separate lazy-load flag.
        if hasattr(collection, "loaded"):
            collection.loaded = True
    matches = [item for item in collection.async_items() if own_resource(item)]
    if not matches:
        await collection.async_create_item({"url": CARD_URL, "res_type": "module"})
        return "registered"
    selected = next((item for item in matches
                     if item["url"] == CARD_URL and item.get("type", item.get("res_type")) == "module"), matches[0])
    if selected["url"] != CARD_URL or selected.get("type", selected.get("res_type")) != "module":
        await collection.async_update_item(selected["id"], {"url": CARD_URL, "res_type": "module"})
        result = "updated"
    else:
        result = "current"
    for item in matches:
        if item["id"] != selected["id"]:
            await collection.async_delete_item(item["id"])
    return result


async def ensure_resource(hass):
    """HA's collection is internal API; fail safely if it changes."""
    lock = hass.data.setdefault(f"{DOMAIN}_resource_lock", asyncio.Lock())
    async with lock:
        try:
            from homeassistant.components.lovelace import LOVELACE_DATA
            data = hass.data.get(LOVELACE_DATA)
            if data is None:
                _LOGGER.warning("Dashboard unavailable; manually add %s as a JavaScript module if needed.", CARD_URL)
                return "manual_required"
            if getattr(data, "resource_mode", None) != "storage":
                _LOGGER.info("Dashboard resources are not UI-managed; use %s in the resource configuration.", CARD_URL)
                return "yaml_manual"
            return await sync_collection(data.resources)
        except Exception:
            _LOGGER.warning("Dashboard resource could not be registered automatically. "
                            "Add or update %s as a JavaScript module manually.", CARD_URL, exc_info=True)
            return "manual_required"
