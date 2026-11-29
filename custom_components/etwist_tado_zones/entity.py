"""Shared base entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .controller import ZoneController


class ZoneEntity(RestoreEntity):
    """Base class: one device, push updates from the controller."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, controller: ZoneController, key: str) -> None:
        self.controller = controller
        self._attr_unique_id = f"{controller.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, controller.entry.entry_id)},
            name="eTwist Tado Zones",
            manufacturer="Community",
            model="Zone controller",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            self.controller.async_add_listener(self.async_write_ha_state)
        )
