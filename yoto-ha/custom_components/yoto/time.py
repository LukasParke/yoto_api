"""Time platform for the Yoto integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.components.time import TimeEntity, TimeEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import YotoDataUpdateCoordinator
from .entity import YotoEntity

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class YotoTimeEntityDescription(TimeEntityDescription):
    """Describes Yoto time entity."""

    config_key: str
    value_fn: callable


TIMES: tuple[YotoTimeEntityDescription, ...] = (
    YotoTimeEntityDescription(
        key="day_time",
        translation_key="day_time",
        config_key="day_time",
        value_fn=lambda p: getattr(
            getattr(getattr(p, "info", None), "config", None),
            "day_time",
            None,
        ),
    ),
    YotoTimeEntityDescription(
        key="night_time",
        translation_key="night_time",
        config_key="night_time",
        value_fn=lambda p: getattr(
            getattr(getattr(p, "info", None), "config", None),
            "night_time",
            None,
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Yoto time entities."""
    coordinator = config_entry.runtime_data.coordinator
    entities = [
        YotoTime(coordinator, player_id, description)
        for player_id in coordinator.data.players
        for description in TIMES
    ]
    async_add_entities(entities)


class YotoTime(YotoEntity, TimeEntity):
    """Yoto time entity."""

    entity_description: YotoTimeEntityDescription

    def __init__(
        self,
        coordinator: YotoDataUpdateCoordinator,
        player_id: str,
        description: YotoTimeEntityDescription,
    ) -> None:
        """Initialize the time entity."""
        super().__init__(coordinator, player_id, description)
        self._attr_unique_id = (
            f"{coordinator.account_id}_{player_id}_{description.key}"
        )

    @property
    def native_value(self):
        """Return the current time value."""
        player = self.player
        if player is None:
            return None
        return self.entity_description.value_fn(player)

    async def async_set_value(self, value) -> None:
        """Update the time value."""
        await self.coordinator.client.set_player_config(
            self.player_id,
            **{self.entity_description.config_key: value},
        )
        await self.coordinator.async_request_refresh()
