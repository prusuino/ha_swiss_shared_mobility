"""The triggers and conditions for the automation editor in real automations:
when they fire or pass, and that sensors of other integrations and of the
other kind (count or distance) in the target are ignored."""
from __future__ import annotations

import importlib
from unittest.mock import patch

import pytest
from homeassistant import const as ha_const
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.swiss_shared_mobility import condition, trigger
from custom_components.swiss_shared_mobility.const import DOMAIN

VERSION = (ha_const.MAJOR_VERSION, ha_const.MINOR_VERSION)

pytestmark = pytest.mark.skipif(VERSION < (2026, 10), reason="triggers and conditions need Home Assistant 2026.10")


@pytest.fixture
def conditions():
    """The conditions are offered from 2026.11 on; the platform API they use
    is in 2026.10 already, so they can be tried there as well."""
    major, minor = max(VERSION, (2026, 11))
    with patch.object(ha_const, "MAJOR_VERSION", major), patch.object(ha_const, "MINOR_VERSION", minor):
        importlib.reload(condition)
    yield
    importlib.reload(condition)


def _sensor(hass: HomeAssistant, key: str, platform: str = DOMAIN) -> str:
    registry = er.async_get(hass)
    device_class = "distance" if key == "nearest" else None
    return registry.async_get_or_create("sensor", platform, f"entry_{key}", suggested_object_id=f"{platform}_{key}",
                                        original_device_class=device_class).entity_id


async def _set(hass: HomeAssistant, entity_id: str, state: str, unit: str | None = None) -> None:
    attributes = {ATTR_UNIT_OF_MEASUREMENT: unit, "device_class": "distance"} if unit else {}
    hass.states.async_set(entity_id, state, attributes)
    await hass.async_block_till_done()


async def _automation(hass: HomeAssistant, **config) -> list:
    calls = async_mock_service(hass, "test", "tell")
    assert await async_setup_component(hass, "automation", {"automation": {
        "alias": "Tell me", "trigger": {"trigger": "event", "event_type": "check_now"}, "action": {"action": "test.tell"}, **config}})
    await hass.async_block_till_done()
    assert hass.states.get("automation.tell_me").state == "on", "the automation was rejected"
    return calls


async def _passes(hass: HomeAssistant, calls: list) -> bool:
    before = len(calls)
    hass.bus.async_fire("check_now")
    await hass.async_block_till_done()
    return len(calls) > before


async def test_vehicle_count_crossed(hass: HomeAssistant, enable_custom_integrations) -> None:
    assert set(await trigger.async_get_triggers(hass)) == {"vehicle_count_crossed_threshold", "nearest_vehicle_crossed_distance"}
    count, nearest, foreign = _sensor(hass, "available"), _sensor(hass, "nearest"), _sensor(hass, "available", "another")
    for entity_id in (count, foreign):
        await _set(hass, entity_id, "0")
    await _set(hass, nearest, "0", "m")
    calls = await _automation(hass, trigger={
        "trigger": f"{DOMAIN}.vehicle_count_crossed_threshold",
        "target": {"entity_id": [count, nearest, foreign, "sensor.not_registered"]},
        "options": {"threshold": {"type": "above", "value": {"number": 1}}}})
    await _set(hass, foreign, "5")
    await _set(hass, nearest, "300", "m")
    assert len(calls) == 0
    await _set(hass, count, "1")
    assert len(calls) == 0
    await _set(hass, count, "2")
    assert len(calls) == 1
    await _set(hass, count, "3")  # above already
    assert len(calls) == 1


async def test_nearest_vehicle_crossed(hass: HomeAssistant, enable_custom_integrations) -> None:
    count, nearest = _sensor(hass, "available"), _sensor(hass, "nearest")
    await _set(hass, count, "500")
    await _set(hass, nearest, "0.9", "km")
    calls = await _automation(hass, trigger={
        "trigger": f"{DOMAIN}.nearest_vehicle_crossed_distance",
        "target": {"entity_id": [count, nearest]},
        "options": {"threshold": {"type": "below", "value": {"number": 200}}}})
    await _set(hass, count, "1")
    await _set(hass, nearest, "0.3", "km")  # 300 m
    assert len(calls) == 0
    await _set(hass, nearest, "0.15", "km")
    assert len(calls) == 1


async def test_vehicles_available(hass: HomeAssistant, enable_custom_integrations, conditions) -> None:
    assert set(await condition.async_get_conditions(hass)) == {"vehicles_available", "nearest_vehicle_within"}
    count, nearest, foreign = _sensor(hass, "available"), _sensor(hass, "nearest"), _sensor(hass, "available", "another")
    await _set(hass, foreign, "9")
    await _set(hass, nearest, "300", "m")
    calls = await _automation(hass, condition={
        "condition": f"{DOMAIN}.vehicles_available", "target": {"entity_id": [count, nearest, foreign, "sensor.not_registered"]},
        "options": {"level": 2}})
    for state, expected in (("1", False), ("2", True), ("unavailable", False), ("n/a", False)):
        await _set(hass, count, state)
        assert await _passes(hass, calls) is expected, state


async def test_nearest_vehicle_within(hass: HomeAssistant, enable_custom_integrations, conditions) -> None:
    count, nearest = _sensor(hass, "available"), _sensor(hass, "nearest")
    await _set(hass, count, "1")
    calls = await _automation(hass, condition={
        "condition": f"{DOMAIN}.nearest_vehicle_within", "target": {"entity_id": [count, nearest]}, "options": {"metres": 300}})
    for state, unit, expected in (("301", "m", False), ("300", "m", True), ("0.2", "km", True), ("2", "km", False), ("unknown", "m", False)):
        await _set(hass, nearest, state, unit)
        assert await _passes(hass, calls) is expected, (state, unit)
