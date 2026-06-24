"""Base entity for the Yoto integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YotoDataUpdateCoordinator


class YotoEntity(CoordinatorEntity[YotoDataUpdateCoordinator]):
    """Base entity for Yoto players."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: YotoDataUpdateCoordinator,
        player_id: str,
        entity_description: EntityDescription,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.player_id = player_id
        self.entity_description = entity_description
        self._attr_unique_id = (
            f"{coordinator.account_id}_{player_id}_{entity_description.key}"
        )

    @property
    def player(self):
        """Return the player associated with this entity."""
        return self.coordinator.data.players.get(self.player_id)

    @property
    def available(self) -> bool:
        """Return True if the player exists."""
        return self.player is not None

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return device info for the player."""
        player = self.player
        if player is None:
            return None

        model = None
        info = getattr(player, "info", None)
        if info is not None:
            model = getattr(info, "model", None)

        device = getattr(player, "device", None)
        if model is None and device is not None:
            model = getattr(device, "model", None)

        name = None
        if device is not None:
            name = getattr(device, "name", None)

        return DeviceInfo(
            identifiers={(DOMAIN, self.player_id)},
            manufacturer="Yoto",
            model=model or "Yoto Player",
            name=name,
        )
