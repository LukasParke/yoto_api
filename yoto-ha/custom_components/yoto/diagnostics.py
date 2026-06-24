"""Diagnostics for the Yoto integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN

TO_REDACT = {
    "client_id",
    "refresh_token",
    "access_token",
    "token",
    "mac",
    "ssid",
    "pop_code",
    "activation_pop_code",
    "serial",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    runtime = config_entry.runtime_data
    coordinator = runtime.coordinator

    players = {}
    for player_id, player in coordinator.data.players.items():
        players[player_id] = {
            "online": getattr(
                getattr(player, "status", None), "is_online", None
            ),
            "model": getattr(getattr(player, "device", None), "model", None),
            "firmware": getattr(
                getattr(player, "info", None), "firmware_version", None
            ),
            "battery": getattr(
                getattr(player, "status", None), "battery_percentage", None
            ),
            "active_card": getattr(
                getattr(player, "last_event", None), "card_id", None
            ),
        }

    return async_redact_data(
        {
            "entry_id": config_entry.entry_id,
            "domain": config_entry.domain,
            "title": config_entry.title,
            "mqtt_connected": coordinator.data.mqtt_connected,
            "player_count": len(coordinator.data.players),
            "players": players,
        },
        TO_REDACT,
    )
