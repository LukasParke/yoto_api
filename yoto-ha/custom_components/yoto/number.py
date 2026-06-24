"""Number platform for the Yoto integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.components.number import NumberEntity, NumberEntityDescription
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import YotoDataUpdateCoordinator
from .entity import YotoEntity

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class YotoNumberEntityDescription(NumberEntityDescription):
    """Describes Yoto number entity."""

    config_key: str
    value_fn: callable


NUMBERS: tuple[YotoNumberEntityDescription, ...] = (
    YotoNumberEntityDescription(
        key="day_max_volume_limit",
        translation_key="day_max_volume_limit",
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=0,
        native_max_value=100,
        config_key="day_max_volume_limit",
        value_fn=lambda p: getattr(
            getattr(getattr(p, "info", None), "config", None),
            "day_max_volume_limit",
            None,
        ),
    ),
    YotoNumberEntityDescription(
        key="night_max_volume_limit",
        translation_key="night_max_volume_limit",
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=0,
        native_max_value=100,
        config_key="night_max_volume_limit",
        value_fn=lambda p: getattr(
            getattr(getattr(p, "info", None), "config", None),
            "night_max_volume_limit",
            None,
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Yoto number entities."""
    coordinator = config_entry.runtime_data.coordinator
    entities = [
        YotoNumber(coordinator, player_id, description)
        for player_id in coordinator.data.players
        for description in NUMBERS
    ]
    async_add_entities(entities)


class YotoNumber(YotoEntity, NumberEntity):
    """Yoto number entity."""

    entity_description: YotoNumberEntityDescription

    def __init__(
        self,
        coordinator: YotoDataUpdateCoordinator,
        player_id: str,
        description: YotoNumberEntityDescription,
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator, player_id, description)
        self._attr_unique_id = (
            f"{coordinator.account_id}_{player_id}_{description.key}"
        )

    @property
    def native_value(self) -> float | None:
        """Return the current value."""
        player = self.player
        if player is None:
            return None
        return self.entity_description.value_fn(player)

    async def async_set_native_value(self, value: float) -> None:
        """Update the value."""
        await self.coordinator.client.set_player_config(
            self.player_id,
            **{self.entity_description.config_key: int(value)},
        )
        await self.coordinator.async_request_refresh()
