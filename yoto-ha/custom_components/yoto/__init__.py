"""The Yoto integration."""

from __future__ import annotations

from dataclasses import dataclass

from yoto_api import YotoClient

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, PLATFORMS, CONF_ENABLE_MQTT, DEFAULT_ENABLE_MQTT
from .coordinator import YotoDataUpdateCoordinator
from .services import async_setup_services, async_unload_services


@dataclass
class YotoRuntimeData:
    """Runtime data for Yoto config entry."""

    client: YotoClient
    coordinator: YotoDataUpdateCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Yoto from a config entry."""
    client = YotoClient(
        client_id=entry.data["client_id"],
        session=async_get_clientsession(hass),
    )
    client.set_refresh_token(entry.data["refresh_token"])

    coordinator = YotoDataUpdateCoordinator(hass, client, entry)
    await coordinator.async_config_entry_first_refresh()

    if entry.options.get(CONF_ENABLE_MQTT, DEFAULT_ENABLE_MQTT):
        await coordinator.async_start_mqtt()

    entry.runtime_data = YotoRuntimeData(client=client, coordinator=coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register services only on first loaded entry
    if not hass.data.get(DOMAIN):
        hass.data[DOMAIN] = {"entries": set()}
        await async_setup_services(hass)
    hass.data[DOMAIN]["entries"].add(entry.entry_id)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if DOMAIN in hass.data and entry.entry_id in hass.data[DOMAIN]["entries"]:
        hass.data[DOMAIN]["entries"].discard(entry.entry_id)
        if not hass.data[DOMAIN]["entries"]:
            await async_unload_services(hass)
            hass.data.pop(DOMAIN, None)

    await entry.runtime_data.coordinator.async_stop_mqtt()
    await entry.runtime_data.client.close()
    return unload_ok
