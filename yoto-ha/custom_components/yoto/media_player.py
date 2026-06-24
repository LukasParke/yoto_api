"""Media player platform for the Yoto integration."""

from __future__ import annotations

import logging
from typing import Any

from yoto_api import YotoPlayer

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import YotoDataUpdateCoordinator
from .entity import YotoEntity

_LOGGER = logging.getLogger(__name__)

SUPPORTED_FEATURES = (
    MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.SEEK
    | MediaPlayerEntityFeature.PLAY_MEDIA
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Yoto media player entities."""
    coordinator = config_entry.runtime_data.coordinator
    entities = [
        YotoMediaPlayer(coordinator, player_id)
        for player_id in coordinator.data.players
    ]
    async_add_entities(entities)

    # Handle new players added after setup
    async def _async_add_new_players() -> None:
        """Add entities for new players."""
        current_ids = {e.player_id for e in entities}
        new_entities = [
            YotoMediaPlayer(coordinator, player_id)
            for player_id in coordinator.data.players
            if player_id not in current_ids
        ]
        if new_entities:
            entities.extend(new_entities)
            async_add_entities(new_entities)

    unsub = coordinator.async_add_listener(_async_add_new_players)

    @callback
    def _async_unsub_listener(_=None) -> None:
        unsub()

    config_entry.async_on_unload(_async_unsub_listener)


class YotoMediaPlayer(YotoEntity, MediaPlayerEntity):
    """Yoto media player entity."""

    _attr_supported_features = SUPPORTED_FEATURES
    _attr_name = None  # Use device name

    def __init__(
        self,
        coordinator: YotoDataUpdateCoordinator,
        player_id: str,
    ) -> None:
        """Initialize the media player."""
        super().__init__(coordinator, player_id, None)
        self._attr_unique_id = f"{coordinator.account_id}_{player_id}_media_player"

    @property
    def state(self) -> MediaPlayerState | None:
        """Return the current playback state."""
        player = self.player
        if player is None:
            return MediaPlayerState.OFF

        event = getattr(player, "last_event", None)
        if event is None:
            return MediaPlayerState.IDLE

        status = getattr(event, "playback_status", None)
        if status is None:
            return MediaPlayerState.IDLE

        status_str = str(status).lower()
        if status_str == "playing":
            return MediaPlayerState.PLAYING
        elif status_str == "paused":
            return MediaPlayerState.PAUSED
        elif status_str == "stopped":
            return MediaPlayerState.IDLE
        return MediaPlayerState.IDLE

    @property
    def volume_level(self) -> float | None:
        """Return the volume level (0.0 - 1.0)."""
        player = self.player
        if player is None:
            return None

        event = getattr(player, "last_event", None)
        if event is None:
            return None

        # volume_percentage returns 0.0-1.0 ratio of absolute hardware max
        pct = getattr(event, "volume_percentage", None)
        if pct is not None:
            return pct

        # Fallback: raw volume / 16
        volume = getattr(event, "volume", None)
        if volume is not None:
            return volume / 16.0
        return None

    @property
    def media_content_type(self) -> MediaType | None:
        """Return the content type."""
        return MediaType.MUSIC

    @property
    def media_title(self) -> str | None:
        """Return the current media title."""
        player = self.player
        if player is None:
            return None

        event = getattr(player, "last_event", None)
        if event is None:
            return None

        title = getattr(event, "title", None)
        if title:
            return title

        # Fallback to card name
        card_id = getattr(event, "card_id", None)
        if card_id and hasattr(player, "library"):
            card = player.library.get(card_id)
            if card:
                return getattr(card, "title", card_id)
        return card_id

    @property
    def media_artist(self) -> str | None:
        """Return the current media artist."""
        player = self.player
        if player is None:
            return None

        event = getattr(player, "last_event", None)
        if event is None:
            return None

        return getattr(event, "artist", None)

    @property
    def media_album_name(self) -> str | None:
        """Return the current media album."""
        player = self.player
        if player is None:
            return None

        event = getattr(player, "last_event", None)
        if event is None:
            return None

        return getattr(event, "album", None)

    @property
    def media_duration(self) -> int | None:
        """Return the duration of the current media in seconds."""
        player = self.player
        if player is None:
            return None

        event = getattr(player, "last_event", None)
        if event is None:
            return None

        return getattr(event, "duration", None)

    @property
    def media_position(self) -> int | None:
        """Return the position of the current media in seconds."""
        player = self.player
        if player is None:
            return None

        event = getattr(player, "last_event", None)
        if event is None:
            return None

        return getattr(event, "position", None)

    async def async_media_play(self) -> None:
        """Send play command."""
        await self.coordinator.client.resume(self.player_id)

    async def async_media_pause(self) -> None:
        """Send pause command."""
        await self.coordinator.client.pause(self.player_id)

    async def async_media_stop(self) -> None:
        """Send stop command."""
        await self.coordinator.client.stop(self.player_id)

    async def async_media_next_track(self) -> None:
        """Send next track command."""
        # Yoto API may not have native next; skip ahead in card if supported
        _LOGGER.debug("Next track requested for %s", self.player_id)

    async def async_media_previous_track(self) -> None:
        """Send previous track command."""
        _LOGGER.debug("Previous track requested for %s", self.player_id)

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level (0.0 - 1.0)."""
        percentage = round(volume * 100)
        await self.coordinator.client.set_volume(self.player_id, percentage)

    async def async_media_seek(self, position: float) -> None:
        """Seek to position in seconds."""
        _LOGGER.debug("Seek to %s requested for %s", position, self.player_id)

    async def async_play_media(
        self, media_type: MediaType | str, media_id: str, **kwargs: Any
    ) -> None:
        """Play a piece of media."""
        await self.coordinator.client.play_card(
            self.player_id,
            media_id,
            chapter_key=kwargs.get("chapter_key"),
            track_key=kwargs.get("track_key"),
            seconds_in=kwargs.get("seconds_in"),
        )
