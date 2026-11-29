"""eTwist Tado Zones: zone control for a Remeha eTwist plus tado radiator valves."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import PLATFORMS
from .controller import ZoneController

type ZonesConfigEntry = ConfigEntry[ZoneController]


async def async_setup_entry(hass: HomeAssistant, entry: ZonesConfigEntry) -> bool:
    """Set up from a config entry."""
    controller = ZoneController(hass, entry)
    entry.runtime_data = controller

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    # Entities have restored their values by now; start acting.
    await controller.async_start()
    entry.async_on_unload(controller.async_stop)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZonesConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: ZonesConfigEntry) -> None:
    """Reload when the options change."""
    await hass.config_entries.async_reload(entry.entry_id)
