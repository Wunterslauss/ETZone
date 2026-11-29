"""Switches: master, heat-demand bridge, and one per zone."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ZonesConfigEntry
from .controller import Room, ZoneController
from .entity import ZoneEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZonesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    controller = entry.runtime_data
    entities: list[SwitchEntity] = [
        ActiveSwitch(controller),
        BridgeSwitch(controller),
    ]
    entities += [RoomSwitch(controller, room) for room in controller.room_list()]
    async_add_entities(entities)


class ActiveSwitch(ZoneEntity, SwitchEntity):
    """Master switch. While off, nothing is written to tado or the eTwist."""

    _attr_translation_key = "active"
    _attr_icon = "mdi:power"

    def __init__(self, controller: ZoneController) -> None:
        super().__init__(controller, "active")

    @property
    def is_on(self) -> bool:
        return self.controller.active

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.controller.set_active(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.controller.set_active(False)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self.controller.set_active(last.state == STATE_ON, restore=True)


class BridgeSwitch(ZoneEntity, SwitchEntity):
    """Raise the eTwist setpoint while any zone needs heat."""

    _attr_translation_key = "bridge"
    _attr_icon = "mdi:transit-connection-variant"

    def __init__(self, controller: ZoneController) -> None:
        super().__init__(controller, "bridge")

    @property
    def is_on(self) -> bool:
        return self.controller.bridge

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.controller.set_bridge(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.controller.set_bridge(False)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self.controller.set_bridge(last.state == STATE_ON, restore=True)


class RoomSwitch(ZoneEntity, SwitchEntity):
    """Zone on/off for one room."""

    _attr_translation_key = "zone"
    _attr_icon = "mdi:radiator"

    def __init__(self, controller: ZoneController, room: Room) -> None:
        super().__init__(controller, f"zone_{room.slug}")
        self._room = room
        self._attr_translation_placeholders = {"room": room.name}

    @property
    def is_on(self) -> bool:
        return self._room.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.controller.set_room_enabled(self._room.entity_id, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.controller.set_room_enabled(self._room.entity_id, False)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self.controller.set_room_enabled(
                self._room.entity_id, last.state == STATE_ON, restore=True
            )
