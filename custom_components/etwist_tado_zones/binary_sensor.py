"""Heat-demand sensor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ZonesConfigEntry
from .controller import ZoneController
from .entity import ZoneEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZonesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([ZonesDemand(entry.runtime_data)])


class ZonesDemand(ZoneEntity, BinarySensorEntity):
    """On while an enabled zone is too cold (with hysteresis and delays)."""

    _attr_name = "Warmtevraag zones"
    _attr_icon = "mdi:fire-circle"

    def __init__(self, controller: ZoneController) -> None:
        super().__init__(controller, "demand")

    @property
    def is_on(self) -> bool:
        return self.controller.demand

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "cold_rooms": self.controller.cold_rooms,
            "etwist_boost_active": self.controller.saved_setpoint is not None,
            "saved_etwist_setpoint": self.controller.saved_setpoint,
        }
