"""Services for the Yoto integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.device_registry import DeviceRegistry, async_get

from .const import (
    DOMAIN,
    SERVICE_PLAY_CARD,
    SERVICE_PLAY_PRESET,
    SERVICE_SET_VOLUME_LIMITS,
    SERVICE_SET_SLEEP_TIMER,
    SERVICE_REQUEST_STATUS,
)
from .coordinator import YotoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PLAY_CARD_SCHEMA = vol.Schema({
    vol.Required("card_id"): cv.string,
    vol.Optional("chapter_key"): cv.string,
    vol.Optional("track_key"): cv.string,
    vol.Optional("seconds_in"): cv.positive_int,
    vol.Optional("cutoff"): cv.positive_int,
    vol.Optional("volume"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
})

PLAY_PRESET_SCHEMA = vol.Schema({
    vol.Required("media_type"): vol.In(["card", "yoto_daily", "yoto_radio"]),
    vol.Optional("media_id"): cv.string,
    vol.Optional("volume"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
    vol.Optional("chapter_key"): cv.string,
    vol.Optional("track_key"): cv.string,
    vol.Optional("sleep_timer"): cv.positive_int,
})

SET_VOLUME_LIMITS_SCHEMA = vol.Schema({
    vol.Optional("day_max_volume_limit"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
    vol.Optional("night_max_volume_limit"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
})

SET_SLEEP_TIMER_SCHEMA = vol.Schema({
    vol.Required("seconds"): cv.positive_int,
})

REQUEST_STATUS_SCHEMA = vol.Schema({})


async def async_setup_services(hass: HomeAssistant) -> None:
    """Set up Yoto services."""

    async def _get_coordinator_for_player(
        device_id: str,
    ) -> tuple[YotoDataUpdateCoordinator, str] | None:
        """Find coordinator and player_id for a device."""
        dev_reg = async_get(hass)
        device = dev_reg.async_get(device_id)
        if device is None:
            return None

        for identifier in device.identifiers:
            if identifier[0] == DOMAIN:
                player_id = identifier[1]
                for entry in hass.config_entries.async_entries(DOMAIN):
                    if entry.state.value != "loaded":
                        continue
                    runtime = entry.runtime_data
                    if player_id in runtime.coordinator.data.players:
                        return runtime.coordinator, player_id
        return None

    async def async_play_card(call: ServiceCall) -> None:
        """Handle play card service."""
        device_id = call.target.get("device_id", [None])[0] if call.target else None
        if device_id is None:
            _LOGGER.error("play_card requires a device target")
            return

        result = await _get_coordinator_for_player(device_id)
        if result is None:
            _LOGGER.error("Could not find Yoto player for device %s", device_id)
            return

        coordinator, player_id = result
        volume = call.data.get("volume")
        if volume is not None:
            await coordinator.client.set_volume(player_id, volume)

        await coordinator.client.play_card(
            player_id,
            call.data["card_id"],
            chapter_key=call.data.get("chapter_key"),
            track_key=call.data.get("track_key"),
            seconds_in=call.data.get("seconds_in"),
            cutoff=call.data.get("cutoff"),
        )

    async def async_play_preset(call: ServiceCall) -> None:
        """Handle play preset service."""
        device_id = call.target.get("device_id", [None])[0] if call.target else None
        if device_id is None:
            _LOGGER.error("play_preset requires a device target")
            return

        result = await _get_coordinator_for_player(device_id)
        if result is None:
            _LOGGER.error("Could not find Yoto player for device %s", device_id)
            return

        coordinator, player_id = result
        media_type = call.data["media_type"]
        media_id = call.data.get("media_id")
        volume = call.data.get("volume")

        # Resolve yoto_daily / yoto_radio aliases
        if media_type in ("yoto_daily", "yoto_radio") and not media_id:
            player = coordinator.data.players.get(player_id)
            if player is not None:
                config = getattr(player, "info", None)
                if config is not None:
                    cfg = getattr(config, "config", None)
                    if cfg is not None:
                        if media_type == "yoto_daily":
                            media_id = getattr(cfg, "day_yoto_daily", None) or getattr(
                                cfg, "night_yoto_daily", None
                            )
                        elif media_type == "yoto_radio":
                            media_id = getattr(cfg, "day_yoto_radio", None) or getattr(
                                cfg, "night_yoto_radio", None
                            )

        if not media_id:
            _LOGGER.error("Could not resolve media_id for preset %s", media_type)
            return

        if volume is not None:
            await coordinator.client.set_volume(player_id, volume)

        await coordinator.client.play_card(
            player_id,
            media_id,
            chapter_key=call.data.get("chapter_key"),
            track_key=call.data.get("track_key"),
        )

        sleep_timer = call.data.get("sleep_timer")
        if sleep_timer is not None:
            await coordinator.client.set_sleep_timer(player_id, sleep_timer)

    async def async_set_volume_limits(call: ServiceCall) -> None:
        """Handle set volume limits service."""
        device_id = call.target.get("device_id", [None])[0] if call.target else None
        if device_id is None:
            _LOGGER.error("set_volume_limits requires a device target")
            return

        result = await _get_coordinator_for_player(device_id)
        if result is None:
            _LOGGER.error("Could not find Yoto player for device %s", device_id)
            return

        coordinator, player_id = result
        kwargs = {}
        for key in ("day_max_volume_limit", "night_max_volume_limit"):
            if key in call.data:
                kwargs[key] = call.data[key]

        if kwargs:
            await coordinator.client.set_player_config(player_id, **kwargs)

    async def async_set_sleep_timer(call: ServiceCall) -> None:
        """Handle set sleep timer service."""
        device_id = call.target.get("device_id", [None])[0] if call.target else None
        if device_id is None:
            _LOGGER.error("set_sleep_timer requires a device target")
            return

        result = await _get_coordinator_for_player(device_id)
        if result is None:
            _LOGGER.error("Could not find Yoto player for device %s", device_id)
            return

        coordinator, player_id = result
        await coordinator.client.set_sleep_timer(
            player_id, call.data["seconds"]
        )

    async def async_request_status(call: ServiceCall) -> None:
        """Handle request status service."""
        device_id = call.target.get("device_id", [None])[0] if call.target else None
        if device_id is None:
            _LOGGER.error("request_status requires a device target")
            return

        result = await _get_coordinator_for_player(device_id)
        if result is None:
            _LOGGER.error("Could not find Yoto player for device %s", device_id)
            return

        coordinator, player_id = result
        await coordinator.client.request_status_push(player_id)

    hass.services.async_register(
        DOMAIN, SERVICE_PLAY_CARD, async_play_card, schema=PLAY_CARD_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_PLAY_PRESET, async_play_preset, schema=PLAY_PRESET_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_VOLUME_LIMITS,
        async_set_volume_limits,
        schema=SET_VOLUME_LIMITS_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SLEEP_TIMER,
        async_set_sleep_timer,
        schema=SET_SLEEP_TIMER_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REQUEST_STATUS,
        async_request_status,
        schema=REQUEST_STATUS_SCHEMA,
    )


async def async_unload_services(hass: HomeAssistant) -> None:
    """Unload Yoto services."""
    hass.services.async_remove(DOMAIN, SERVICE_PLAY_CARD)
    hass.services.async_remove(DOMAIN, SERVICE_PLAY_PRESET)
    hass.services.async_remove(DOMAIN, SERVICE_SET_VOLUME_LIMITS)
    hass.services.async_remove(DOMAIN, SERVICE_SET_SLEEP_TIMER)
    hass.services.async_remove(DOMAIN, SERVICE_REQUEST_STATUS)
