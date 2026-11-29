"""Zone controller: ties the Remeha eTwist to tado radiator valves."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ADOPT,
    CONF_BOOST,
    CONF_DELAY_OFF,
    CONF_DELAY_ON,
    CONF_ETWIST,
    CONF_HYSTERESIS,
    CONF_MAX_SETPOINT,
    CONF_MIN_WRITE_INTERVAL,
    CONF_ROOMS,
    DEFAULT_ADOPT,
    DEFAULT_BOOST,
    DEFAULT_DELAY_OFF,
    DEFAULT_DELAY_ON,
    DEFAULT_HYSTERESIS,
    DEFAULT_MAX_SETPOINT,
    DEFAULT_MIN_WRITE_INTERVAL,
    DEFAULT_ROOM_TARGET,
    DOMAIN,
    ETWIST_TOLERANCE,
    MAX_TARGET,
    MIN_TARGET,
    PERIODIC_ETWIST_MINUTES,
    PERIODIC_ROOMS_MINUTES,
    ROOM_TOLERANCE,
    STORAGE_VERSION,
    WRITE_GRACE_SECONDS,
)

_LOGGER = logging.getLogger(__name__)
_BAD_STATES = (STATE_UNAVAILABLE, STATE_UNKNOWN)


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass
class Room:
    """One zone: a tado radiator valve climate entity."""

    entity_id: str
    name: str
    enabled: bool = True
    target: float = DEFAULT_ROOM_TARGET
    write_until: datetime | None = None  # grace window after our own write

    @property
    def slug(self) -> str:
        return self.entity_id.split(".", 1)[1]


class ZoneController:
    """Holds the zone state and drives the tado valves and the eTwist."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        opts = {**entry.data, **entry.options}

        self.etwist: str = opts[CONF_ETWIST]
        self.rooms: dict[str, Room] = {
            eid: Room(eid, self._room_name(eid)) for eid in opts[CONF_ROOMS]
        }
        self.hysteresis = float(opts.get(CONF_HYSTERESIS, DEFAULT_HYSTERESIS))
        self.boost = float(opts.get(CONF_BOOST, DEFAULT_BOOST))
        self.max_setpoint = float(opts.get(CONF_MAX_SETPOINT, DEFAULT_MAX_SETPOINT))
        self.delay_on = float(opts.get(CONF_DELAY_ON, DEFAULT_DELAY_ON))
        self.delay_off = float(opts.get(CONF_DELAY_OFF, DEFAULT_DELAY_OFF))
        self.min_write_interval = float(
            opts.get(CONF_MIN_WRITE_INTERVAL, DEFAULT_MIN_WRITE_INTERVAL)
        )
        self.adopt = bool(opts.get(CONF_ADOPT, DEFAULT_ADOPT))

        # Runtime state (switches/numbers restore their own values).
        self.active = False  # master switch: nothing is written while False
        self.bridge = False  # heat-demand bridge to the eTwist
        self.demand = False  # committed (delayed) demand
        self.cold_rooms: list[str] = []

        self._raw_demand = False
        self._saved_setpoint: float | None = None
        self._last_etwist_write: datetime | None = None
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._listeners: list[CALLBACK_TYPE] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._timer: CALLBACK_TYPE | None = None
        self._started = False
        self._room_lock = asyncio.Lock()
        self._etwist_lock = asyncio.Lock()

    # ------------------------------------------------------------------ setup
    def _room_name(self, entity_id: str) -> str:
        reg = er.async_get(self.hass).async_get(entity_id)
        if reg and (reg.name or reg.original_name):
            return reg.name or reg.original_name  # type: ignore[return-value]
        state = self.hass.states.get(entity_id)
        if state and state.attributes.get("friendly_name"):
            return state.attributes["friendly_name"]
        return entity_id.split(".", 1)[1].replace("_", " ").title()

    async def async_start(self) -> None:
        data = await self._store.async_load() or {}
        self._saved_setpoint = _float(data.get("saved_setpoint"))

        watch = [self.etwist, *self.rooms]
        self._unsubs.append(
            async_track_state_change_event(self.hass, watch, self._handle_state)
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._tick_etwist, timedelta(minutes=PERIODIC_ETWIST_MINUTES)
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._tick_rooms, timedelta(minutes=PERIODIC_ROOMS_MINUTES)
            )
        )
        self._started = True
        await self.async_evaluate()
        await self.async_sync_rooms()
        await self.async_sync_etwist(force=True)

    @callback
    def async_stop(self) -> None:
        self._started = False
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._cancel_timer()

    # -------------------------------------------------------------- listeners
    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> CALLBACK_TYPE:
        self._listeners.append(update)

        @callback
        def remove() -> None:
            if update in self._listeners:
                self._listeners.remove(update)

        return remove

    @callback
    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    # ---------------------------------------------------------------- setters
    def set_active(self, value: bool, *, restore: bool = False) -> None:
        self.active = value
        self._notify()
        if self._started and not restore:
            self.hass.async_create_task(self._apply_all())

    def set_bridge(self, value: bool, *, restore: bool = False) -> None:
        self.bridge = value
        self._notify()
        if self._started and not restore:
            self.hass.async_create_task(self.async_sync_etwist(force=True))

    def set_room_enabled(
        self, entity_id: str, value: bool, *, restore: bool = False
    ) -> None:
        self.rooms[entity_id].enabled = value
        self._notify()
        if self._started and not restore:
            self.hass.async_create_task(self.async_evaluate())
            self.hass.async_create_task(self.async_sync_rooms())

    def set_room_target(
        self, entity_id: str, value: float, *, restore: bool = False
    ) -> None:
        self.rooms[entity_id].target = value
        self._notify()
        if self._started and not restore:
            self.hass.async_create_task(self.async_evaluate())
            self.hass.async_create_task(self.async_sync_rooms())

    async def _apply_all(self) -> None:
        await self.async_sync_rooms()
        await self.async_sync_etwist(force=True)

    # ------------------------------------------------------------ state events
    @callback
    def _handle_state(self, event: Event) -> None:
        entity_id = event.data["entity_id"]
        old = event.data.get("old_state")
        if entity_id == self.etwist:
            self.hass.async_create_task(self.async_sync_etwist())
            return
        if old is None or old.state in _BAD_STATES:
            self.hass.async_create_task(self.async_sync_rooms())
        elif self.adopt:
            self._maybe_adopt(entity_id, old, event.data.get("new_state"))
        self.hass.async_create_task(self.async_evaluate())

    @callback
    def _maybe_adopt(self, entity_id: str, old: Any, new: Any) -> None:
        """Take over a change made outside ETZone (tado app, climate card)."""
        room = self.rooms.get(entity_id)
        if room is None or new is None or new.state in _BAD_STATES:
            return
        if room.write_until is not None and dt_util.utcnow() < room.write_until:
            return  # this is (probably) the echo of our own write

        changed = False
        new_t = _float(new.attributes.get("temperature"))
        old_t = _float(old.attributes.get("temperature"))
        if (
            new.state == "heat"
            and new_t is not None
            and new_t != old_t
            and MIN_TARGET <= new_t <= MAX_TARGET
            and abs(new_t - room.target) > ROOM_TOLERANCE
        ):
            room.target = new_t
            changed = True
        if new.state != old.state:
            if new.state == "off" and room.enabled:
                room.enabled = False
                changed = True
            elif new.state == "heat" and old.state == "off" and not room.enabled:
                room.enabled = True
                changed = True
        if changed:
            _LOGGER.debug("Adopted external change on %s", entity_id)
            self._notify()

    async def _tick_etwist(self, _now: datetime) -> None:
        await self.async_sync_etwist(force=True)

    async def _tick_rooms(self, _now: datetime) -> None:
        await self.async_sync_rooms()

    # ----------------------------------------------------------------- demand
    def _compute_raw_demand(self) -> bool:
        cold: list[str] = []
        for room in self.rooms.values():
            if not room.enabled:
                continue
            state = self.hass.states.get(room.entity_id)
            if state is None or state.state in _BAD_STATES:
                continue
            temp = _float(state.attributes.get("current_temperature"))
            if temp is None:
                continue
            # Turn on when below target - hysteresis; stay on until target is reached.
            if temp < room.target - self.hysteresis or (
                self.demand and temp < room.target
            ):
                cold.append(room.name)
        self.cold_rooms = cold
        return bool(cold)

    async def async_evaluate(self) -> None:
        self._raw_demand = self._compute_raw_demand()
        if self._raw_demand == self.demand:
            self._cancel_timer()
            self._notify()
            return
        if self._timer is not None:
            return  # already waiting for this transition
        delay = self.delay_on if self._raw_demand else self.delay_off
        if delay <= 0:
            self._commit_demand()
            return
        self._timer = async_call_later(self.hass, delay * 60, self._timer_fired)

    @callback
    def _timer_fired(self, _now: datetime) -> None:
        self._timer = None
        if self._raw_demand != self.demand:
            self._commit_demand()

    @callback
    def _commit_demand(self) -> None:
        self._cancel_timer()
        self.demand = self._raw_demand
        _LOGGER.debug("Zone demand is now %s (rooms: %s)", self.demand, self.cold_rooms)
        self._notify()
        if self.active and self.bridge:
            self.hass.async_create_task(self.async_sync_etwist(force=True))

    @callback
    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer()
            self._timer = None

    # ----------------------------------------------------------- tado valves
    async def async_sync_rooms(self) -> None:
        if not self.active:
            return
        async with self._room_lock:
            for room in self.rooms.values():
                state = self.hass.states.get(room.entity_id)
                if state is None or state.state in _BAD_STATES:
                    continue
                if room.enabled:
                    current = _float(state.attributes.get("temperature"))
                    if (
                        state.state != "heat"
                        or current is None
                        or abs(current - room.target) > ROOM_TOLERANCE
                    ):
                        self._mark_write(room)
                        await self._call(
                            "set_temperature",
                            {
                                "entity_id": room.entity_id,
                                "temperature": room.target,
                                "hvac_mode": "heat",
                            },
                        )
                elif state.state != "off":
                    self._mark_write(room)
                    await self._call(
                        "set_hvac_mode",
                        {"entity_id": room.entity_id, "hvac_mode": "off"},
                    )

    def _mark_write(self, room: Room) -> None:
        room.write_until = dt_util.utcnow() + timedelta(seconds=WRITE_GRACE_SECONDS)

    # ----------------------------------------------------------------- eTwist
    async def async_sync_etwist(self, force: bool = False) -> None:
        """Boost the eTwist setpoint while zones need heat; restore afterwards."""
        async with self._etwist_lock:
            state = self.hass.states.get(self.etwist)
            if state is None or state.state in _BAD_STATES:
                return
            current_set = _float(state.attributes.get("temperature"))
            room_temp = _float(state.attributes.get("current_temperature"))
            boosting = self.active and self.bridge and self.demand

            if boosting:
                if room_temp is None:
                    return
                if self._saved_setpoint is None:
                    if current_set is None:
                        return
                    self._saved_setpoint = current_set
                    await self._async_save()
                desired = round(
                    max(
                        self._saved_setpoint,
                        min(room_temp + self.boost, self.max_setpoint),
                    ),
                    1,
                )
            else:
                if self._saved_setpoint is None:
                    return  # we never changed anything, leave the eTwist alone
                desired = self._saved_setpoint

            if current_set is not None and abs(current_set - desired) < ETWIST_TOLERANCE:
                if not boosting:
                    self._saved_setpoint = None
                    await self._async_save()
                return

            if not force and self._last_etwist_write is not None:
                age = dt_util.utcnow() - self._last_etwist_write
                if age < timedelta(minutes=self.min_write_interval):
                    return

            await self._call(
                "set_temperature", {"entity_id": self.etwist, "temperature": desired}
            )
            self._last_etwist_write = dt_util.utcnow()
            if not boosting:
                self._saved_setpoint = None
                await self._async_save()
            self._notify()

    # ---------------------------------------------------------------- helpers
    async def _async_save(self) -> None:
        await self._store.async_save({"saved_setpoint": self._saved_setpoint})

    async def _call(self, service: str, data: dict[str, Any]) -> None:
        try:
            await self.hass.services.async_call(
                "climate", service, data, blocking=True
            )
        except HomeAssistantError as err:
            _LOGGER.warning(
                "climate.%s failed for %s: %s", service, data.get("entity_id"), err
            )

    @property
    def saved_setpoint(self) -> float | None:
        return self._saved_setpoint

    def room_list(self) -> list[Room]:
        return list(self.rooms.values())
