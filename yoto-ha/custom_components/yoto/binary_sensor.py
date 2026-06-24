"""Binary sensor platform for the Yoto integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import YotoDataUpdateCoordinator
from .entity import YotoEntity

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class YotoBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describes Yoto binary sensor entity."""

    value_fn: callable


BINARY_SENSORS: tuple[YotoBinarySensorEntityDescription, ...] = (
    YotoBinarySensorEntityDescription(
        key="online",
        translation_key="online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "is_online", None
        ),
    ),
    YotoBinarySensorEntityDescription(
        key="charging",
        translation_key="charging",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "is_charging", None
        ),
    ),
    YotoBinarySensorEntityDescription(
        key="headphones",
        translation_key="headphones",
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "headphones_connected", None
        ),
    ),
    YotoBinarySensorEntityDescription(
        key="bluetooth",
        translation_key="bluetooth",
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "bluetooth_connected", None
        ),
    ),
    YotoBinarySensorEntityDescription(
        key="sleep_timer",
        translation_key="sleep_timer",
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "sleep_timer_active", None
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Yoto binary sensor entities."""
    coordinator = config_entry.runtime_data.coordinator
    entities: list[BinarySensorEntity] = []
    for player_id in coordinator.data.players:
        for description in BINARY_SENSORS:
            entities.append(YotoBinarySensor(coordinator, player_id, description))
    async_add_entities(entities)


class YotoBinarySensor(YotoEntity, BinarySensorEntity):
    """Yoto binary sensor entity."""

    entity_description: YotoBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: YotoDataUpdateCoordinator,
        player_id: str,
        description: YotoBinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, player_id, description)
        self._attr_unique_id = (
            f"{coordinator.account_id}_{player_id}_{description.key}"
        )

    @property
    def is_on(self) -> bool | None:
        """Return the binary sensor state."""
        player = self.player
        if player is None:
            return None
        return self.entity_description.value_fn(player)
