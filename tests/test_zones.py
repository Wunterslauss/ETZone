import pytest
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.etwist_tado_zones.const import DOMAIN

ET = "climate.etwist"
SL = "climate.slaap"


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations):
    yield


async def test_config_flow(hass):
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert r["type"] == FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"etwist_entity": ET, "rooms": [ET]}
    )
    assert r["errors"] == {"rooms": "etwist_in_rooms"}
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"etwist_entity": ET, "rooms": [SL]}
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY


async def test_options_flow(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"etwist_entity": ET, "rooms": [SL]})
    entry.add_to_hass(hass)
    hass.states.async_set(ET, "heat", {"temperature": 20, "current_temperature": 20.5})
    hass.states.async_set(SL, "heat", {"temperature": 17, "current_temperature": 16.0})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] == FlowResultType.FORM
    r = await hass.config_entries.options.async_configure(
        r["flow_id"],
        {"rooms": [SL], "hysteresis": 0.5, "boost": 1.5, "max_setpoint": 23,
         "delay_on": 0, "delay_off": 0, "min_write_interval": 1},
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY


async def test_demand_boost_restore(hass):
    set_temp = async_mock_service(hass, "climate", "set_temperature")
    set_mode = async_mock_service(hass, "climate", "set_hvac_mode")
    hass.states.async_set(ET, "heat", {"temperature": 20, "current_temperature": 20.5})
    hass.states.async_set(SL, "heat", {"temperature": 17, "current_temperature": 16.0})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"etwist_entity": ET, "rooms": [SL]},
        options={"etwist_entity": ET, "rooms": [SL], "delay_on": 0, "delay_off": 0,
                 "min_write_interval": 1},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    c = entry.runtime_data

    # entities exist
    ids = {s.entity_id for s in hass.states.async_all() if s.entity_id.split(".")[0] in ("switch", "number", "binary_sensor")}
    print("ENTITIES", sorted(ids))
    assert len(ids) == 5  # active, bridge, zone, target, demand

    # inactive: nothing written
    assert not set_temp and not set_mode
    assert c.demand is True  # 16.0 < 19 - 0.4

    c.set_active(True)
    await hass.async_block_till_done()
    # slaap synced to target 19 in heat mode
    assert any(call.data["entity_id"] == SL and call.data["temperature"] == 19.0 for call in set_temp)
    n = len(set_temp)

    c.set_bridge(True)
    await hass.async_block_till_done()
    boost = [x for x in set_temp[n:] if x.data["entity_id"] == ET]
    assert boost and boost[-1].data["temperature"] == 21.5
    assert c.saved_setpoint == 20.0

    # eTwist applies it; room warms up -> demand ends -> restore 20
    hass.states.async_set(ET, "heat", {"temperature": 21.5, "current_temperature": 20.5})
    hass.states.async_set(SL, "heat", {"temperature": 19, "current_temperature": 19.5})
    await hass.async_block_till_done()
    assert c.demand is False
    restore = [x for x in set_temp if x.data["entity_id"] == ET]
    assert restore[-1].data["temperature"] == 20.0
    hass.states.async_set(ET, "heat", {"temperature": 20, "current_temperature": 20.5})
    await c.async_sync_etwist(force=True)
    assert c.saved_setpoint is None

    # zone off -> hvac off
    c.set_room_enabled(SL, False)
    await hass.async_block_till_done()
    assert any(call.data["entity_id"] == SL and call.data["hvac_mode"] == "off" for call in set_mode)

    assert await hass.config_entries.async_unload(entry.entry_id)
