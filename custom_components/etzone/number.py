"""Target temperature per zone."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberMode,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ZonesConfigEntry
from .const import MAX_TARGET, MIN_TARGET
from .controller import Room, ZoneController
from .entity import ZoneEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZonesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    controller = entry.runtime_data
    async_add_entities(
        RoomTarget(controller, room) for room in controller.room_list()
    )


class RoomTarget(ZoneEntity, NumberEntity):
    """Target temperature for one zone."""

    _attr_translation_key = "target"
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = MIN_TARGET
    _attr_native_max_value = MAX_TARGET
    _attr_native_step = 0.5
    _attr_mode = NumberMode.BOX

    def __init__(self, controller: ZoneController, room: Room) -> None:
        super().__init__(controller, f"target_{room.slug}")
        self._room = room
        self._attr_translation_placeholders = {"room": room.name}

    @property
    def native_value(self) -> float:
        return self._room.target

    async def async_set_native_value(self, value: float) -> None:
        self.controller.set_room_target(self._room.entity_id, value)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None:
            try:
                value = float(last.state)
            except ValueError:
                return
            self.controller.set_room_target(self._room.entity_id, value, restore=True)
