"""Sensor platform for the Yoto integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import YotoDataUpdateCoordinator
from .entity import YotoEntity

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class YotoSensorEntityDescription(SensorEntityDescription):
    """Describes Yoto sensor entity."""

    value_fn: callable


SENSORS: tuple[YotoSensorEntityDescription, ...] = (
    YotoSensorEntityDescription(
        key="battery",
        translation_key="battery",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "battery_percentage", None
        ),
    ),
    YotoSensorEntityDescription(
        key="wifi_signal",
        translation_key="wifi_signal",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement="dBm",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "wifi_strength", None
        ),
    ),
    YotoSensorEntityDescription(
        key="temperature",
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "temperature", None
        ),
    ),
    YotoSensorEntityDescription(
        key="active_card",
        translation_key="active_card",
        value_fn=lambda p: getattr(
            getattr(p, "last_event", None), "card_id", None
        ),
    ),
    YotoSensorEntityDescription(
        key="volume",
        translation_key="volume",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "user_volume_percentage", None
        ),
    ),
    YotoSensorEntityDescription(
        key="system_volume",
        translation_key="system_volume",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "system_volume_percentage", None
        ),
    ),
    YotoSensorEntityDescription(
        key="firmware",
        translation_key="firmware",
        value_fn=lambda p: getattr(
            getattr(p, "info", None), "firmware_version", None
        ),
    ),
    YotoSensorEntityDescription(
        key="power_source",
        translation_key="power_source",
        value_fn=lambda p: getattr(
            getattr(p, "status", None), "power_source", None
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Yoto sensor entities."""
    coordinator = config_entry.runtime_data.coordinator
    entities: list[SensorEntity] = []
    for player_id in coordinator.data.players:
        for description in SENSORS:
            entities.append(YotoSensor(coordinator, player_id, description))
    async_add_entities(entities)


class YotoSensor(YotoEntity, SensorEntity):
    """Yoto sensor entity."""

    entity_description: YotoSensorEntityDescription

    def __init__(
        self,
        coordinator: YotoDataUpdateCoordinator,
        player_id: str,
        description: YotoSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, player_id, description)
        self._attr_unique_id = (
            f"{coordinator.account_id}_{player_id}_{description.key}"
        )

    @property
    def native_value(self):
        """Return the sensor value."""
        player = self.player
        if player is None:
            return None
        return self.entity_description.value_fn(player)
