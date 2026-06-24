"""Coordinator for the Yoto integration."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Callable, Dict, List

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from yoto_api import YotoClient, YotoPlayer, Card, Group, Device
from yoto_api.exceptions import AuthenticationError, YotoAPIError, YotoError

from .const import DOMAIN, REST_SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

STATUS_PUSH_INTERVAL = timedelta(seconds=60)


@dataclass
class YotoData:
    """Snapshot of YotoClient state exposed to entities."""

    players: Dict[str, YotoPlayer]
    devices: List[Device]
    library: Dict[str, Card]
    groups: Dict[str, Group]
    mqtt_connected: bool


@dataclass
class YotoRuntimeData:
    """Runtime data attached to a config entry."""

    client: YotoClient
    coordinator: YotoDataUpdateCoordinator


class YotoDataUpdateCoordinator(DataUpdateCoordinator[YotoData]):
    """REST polling and MQTT push coordinator for Yoto."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: YotoClient,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        self.client = client
        self.entry = entry
        self.account_id = entry.unique_id or ""
        self._mqtt_subscribed: set[str] = set()
        self._cancel_status_push: Callable[[], None] | None = None
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=REST_SCAN_INTERVAL),
        )

    def _build_data(self) -> YotoData:
        """Build a fresh YotoData snapshot."""
        return YotoData(
            players=dict(self.client.players),
            devices=[p.device for p in self.client.players.values() if p.device is not None],
            library=dict(self.client.library),
            groups=dict(self.client.groups),
            mqtt_connected=self.client.is_mqtt_connected(),
        )

    async def _async_update_data(self) -> YotoData:
        """Fetch player list and config via REST."""
        try:
            await self.client.update_player_list()
            await self.client.update_all_player_info()
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed from err
        except (YotoAPIError, YotoError) as err:
            raise UpdateFailed(err) from err

        await self._async_handle_token_rotation()
        await self._async_sync_mqtt_subscriptions()

        return self._build_data()

    async def _async_sync_mqtt_subscriptions(self) -> None:
        """Subscribe/unsubscribe MQTT topics as players come and go."""
        if not self.client.is_mqtt_connected():
            return

        current_ids = set(self.client.players)
        # Subscribe new players
        for device_id in current_ids - self._mqtt_subscribed:
            try:
                await self.client.subscribe_player_events(device_id)
                self._mqtt_subscribed.add(device_id)
            except YotoError:
                _LOGGER.debug("Failed to subscribe MQTT events for %s", device_id)
        # Unsubscribe removed players
        for device_id in self._mqtt_subscribed - current_ids:
            try:
                await self.client.unsubscribe_player_events(device_id)
            except YotoError:
                _LOGGER.debug("Failed to unsubscribe MQTT events for %s", device_id)
            self._mqtt_subscribed.discard(device_id)

    async def async_refresh_status(self) -> None:
        """Refresh per-player status via REST on a slower cadence."""
        if not self.client.players:
            return

        results = await asyncio.gather(
            *(
                self.client.update_player_status(device_id)
                for device_id in list(self.client.players)
            ),
            return_exceptions=True,
        )

        for device_id, result in zip(list(self.client.players), results):
            if isinstance(result, AuthenticationError):
                raise ConfigEntryAuthFailed(
                    f"Authentication failed updating status for {device_id}"
                ) from result
            if isinstance(result, (YotoAPIError, YotoError)):
                _LOGGER.debug(
                    "Failed to update player status for %s: %s", device_id, result
                )
            elif isinstance(result, BaseException):
                _LOGGER.exception("Unexpected error updating status for %s", device_id)

        await self._async_handle_token_rotation()
        self.async_set_updated_data(self._build_data())

    async def async_start_mqtt(self) -> None:
        """Connect MQTT and start periodic status pushes."""
        if self.client.is_mqtt_connected():
            return

        device_ids = list(self.client.players)
        try:
            await self.client.connect_events(
                device_ids,
                on_update=self._on_mqtt_update,
            )
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed from err
        except (YotoAPIError, YotoError) as err:
            raise UpdateFailed(err) from err

        self._mqtt_subscribed = set(device_ids)
        await self._async_handle_token_rotation()

        self._cancel_status_push = async_track_time_interval(
            self.hass,
            self._async_push_status,
            STATUS_PUSH_INTERVAL,
        )
        # Immediate push so sensors aren't stale until first interval
        await self._async_push_status()
        self.async_set_updated_data(self._build_data())

    async def async_stop_mqtt(self) -> None:
        """Disconnect MQTT and cancel status push timer."""
        if self._cancel_status_push is not None:
            self._cancel_status_push()
            self._cancel_status_push = None

        await self.client.disconnect_events()
        self._mqtt_subscribed.clear()
        self.async_set_updated_data(self._build_data())

    async def _on_mqtt_update(self, player: YotoPlayer) -> None:
        """Callback fired by YotoClient when an MQTT event/status arrives."""
        self.async_set_updated_data(self._build_data())

    async def _async_push_status(self, _now=None) -> None:
        """Request a status push for every online player over MQTT."""
        if not self.client.is_mqtt_connected():
            return

        for device_id in list(self.client.players):
            player = self.client.players.get(device_id)
            if player is None or player.status is None or not player.status.is_online:
                continue
            try:
                await self.client.request_status_push(device_id)
            except (YotoAPIError, YotoError):
                _LOGGER.debug("Status push failed for %s", device_id)

    async def _async_handle_token_rotation(self) -> None:
        """Persist an updated refresh token back to the config entry."""
        token = self.client.token
        if token is None or not token.refresh_token:
            return

        stored = self.entry.data.get("refresh_token")
        if stored == token.refresh_token:
            return

        new_data = {**self.entry.data, "refresh_token": token.refresh_token}
        self.hass.config_entries.async_update_entry(self.entry, data=new_data)
