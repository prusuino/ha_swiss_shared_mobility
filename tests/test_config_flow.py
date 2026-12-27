"""Config flow tests: area setup with radius and category checks, favorite
station search and pick, duplicate detection, an unreachable service, the
reconfigure flow and the options flow. The sharedmobility.ch client is faked."""
from __future__ import annotations

from dataclasses import replace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.swiss_shared_mobility.api import Offer, SharedMobilityError
from custom_components.swiss_shared_mobility.const import (
    CONF_CATEGORIES,
    CONF_ENTRY_TYPE,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_NAME,
    CONF_PROVIDERS,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_SEARCH,
    CONF_SHOW_ON_MAP,
    CONF_STATION_CATEGORIES,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    CONF_STATION_SPLIT,
    DOMAIN,
    ENTRY_TYPE_AREA,
    ENTRY_TYPE_STATION,
)

FLOW = "custom_components.swiss_shared_mobility.config_flow."
STATION = Offer(id="pb:42", provider_id="publibike", provider_name="PubliBike", pickup_type="station_based", latitude=46.95, longitude=7.44,
                categories=["bike", "e_bike"], count=4, station_name="Bern Bahnhof")
AREA_INPUT = {CONF_NAME: "Zuhause", CONF_LOCATION: {CONF_LATITUDE: 46.95, CONF_LONGITUDE: 7.44, CONF_RADIUS: 500}, CONF_CATEGORIES: ["bike", "e_scooter"], CONF_SCAN_INTERVAL: 2}


@pytest.fixture
def fake_client():
    with patch(FLOW + "SharedMobilityClient") as client:
        client.return_value.async_identify = AsyncMock(return_value=[])
        client.return_value.async_find_stations = AsyncMock(return_value=[STATION])
        yield client.return_value


async def _menu(hass, step):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": step})
    assert result["step_id"] == step
    return result


async def test_area_setup(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    result = await _menu(hass, "area")
    assert result["description_placeholders"] == {"min": "100", "max": "2000"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], AREA_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Zuhause"
    assert result["data"] == {CONF_ENTRY_TYPE: ENTRY_TYPE_AREA, CONF_LATITUDE: 46.95, CONF_LONGITUDE: 7.44, CONF_RADIUS: 500}
    assert result["options"] == {CONF_CATEGORIES: ["bike", "e_scooter"], CONF_SCAN_INTERVAL: 2, CONF_PROVIDERS: [], CONF_SHOW_ON_MAP: False}
    assert result["result"].unique_id == "area_46.9500_7.4400_500"
    fake_client.async_identify.assert_awaited_once()


async def test_area_checks_radius_categories_and_service(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    result = await _menu(hass, "area")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**AREA_INPUT, CONF_LOCATION: {**AREA_INPUT[CONF_LOCATION], CONF_RADIUS: 5000}})
    assert result["errors"] == {"base": "radius_out_of_range"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**AREA_INPUT, CONF_CATEGORIES: []})
    assert result["errors"] == {"base": "no_category"}
    fake_client.async_identify.side_effect = SharedMobilityError("down")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], AREA_INPUT)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_station_search_and_pick(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    result = await _menu(hass, "station")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_SEARCH: " Bern "})
    assert result["step_id"] == "station_pick"
    fake_client.async_find_stations.assert_awaited_once_with("Bern")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_STATION_ID: "pb:42"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Bern Bahnhof (PubliBike)"
    assert result["data"] == {CONF_ENTRY_TYPE: ENTRY_TYPE_STATION, CONF_STATION_ID: "pb:42", CONF_STATION_NAME: "Bern Bahnhof", CONF_LATITUDE: 46.95, CONF_LONGITUDE: 7.44}
    assert result["options"] == {CONF_SCAN_INTERVAL: 2}
    assert result["result"].unique_id == "station_pb:42"


async def test_station_search_without_results(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    fake_client.async_find_stations.return_value = []
    result = await _menu(hass, "station")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_SEARCH: "Atlantis"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "no_results"}


async def test_same_station_twice_is_refused(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id="station_pb:42", title="Bern", data={CONF_ENTRY_TYPE: ENTRY_TYPE_STATION, CONF_STATION_ID: "pb:42"}).add_to_hass(hass)
    result = await _menu(hass, "station")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_SEARCH: "Bern"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_STATION_ID: "pb:42"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reconfigure_area_merges_the_options(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="area_46.9500_7.4400_500", title="Zuhause",
        data={CONF_ENTRY_TYPE: ENTRY_TYPE_AREA, CONF_LATITUDE: 46.95, CONF_LONGITUDE: 7.44, CONF_RADIUS: 500},
        options={CONF_CATEGORIES: ["bike"], CONF_SCAN_INTERVAL: 2, CONF_PROVIDERS: ["publibike"], CONF_SHOW_ON_MAP: True},
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id})
    assert result["step_id"] == "area"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**AREA_INPUT, CONF_NAME: "Büro", CONF_LOCATION: {CONF_LATITUDE: 46.96, CONF_LONGITUDE: 7.45, CONF_RADIUS: 800}, CONF_CATEGORIES: ["car"], CONF_SCAN_INTERVAL: 5})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.unique_id == "area_46.9600_7.4500_800"
    assert entry.title == "Büro"
    assert entry.data[CONF_RADIUS] == 800
    assert entry.options[CONF_CATEGORIES] == ["car"] and entry.options[CONF_SCAN_INTERVAL] == 5
    assert entry.options[CONF_PROVIDERS] == ["publibike"] and entry.options[CONF_SHOW_ON_MAP] is True  # untouched settings stay


def _station_entry(**data) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN, unique_id="station_pb:42", title="Bern Bahnhof (PubliBike)",
        data={CONF_ENTRY_TYPE: ENTRY_TYPE_STATION, CONF_STATION_ID: "pb:42", CONF_STATION_NAME: "Bern Bahnhof", CONF_LATITUDE: 46.95, CONF_LONGITUDE: 7.44, **data},
        options={CONF_SCAN_INTERVAL: 5},
    )


async def _reconfigure_station(hass: HomeAssistant, entry: MockConfigEntry, station_id: str) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id})
    assert result["step_id"] == "station"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_SEARCH: "Bern"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_STATION_ID: station_id})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "reconfigure_successful")


async def test_reconfigure_with_the_same_station_keeps_what_was_learned(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    learned = {CONF_STATION_CATEGORIES: ["bike", "e_bike"], CONF_STATION_SPLIT: True}
    entry = _station_entry(**learned)
    entry.add_to_hass(hass)
    row = er.async_get(hass).async_get_or_create("sensor", DOMAIN, f"{entry.entry_id}_bike_available", config_entry=entry)
    await _reconfigure_station(hass, entry, "pb:42")
    assert {key: entry.data.get(key) for key in learned} == learned
    assert er.async_get(hass).async_get(row.entity_id) is not None
    assert entry.options == {CONF_SCAN_INTERVAL: 5}


async def test_reconfigure_with_another_station_starts_afresh(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    fake_client.async_find_stations.return_value = [STATION, replace(STATION, id="pb:43", station_name="Bern Bollwerk")]
    entry = _station_entry(**{CONF_STATION_CATEGORIES: ["bike", "e_bike"], CONF_STATION_SPLIT: True})
    entry.add_to_hass(hass)
    row = er.async_get(hass).async_get_or_create("sensor", DOMAIN, f"{entry.entry_id}_bike_available", config_entry=entry)
    await _reconfigure_station(hass, entry, "pb:43")
    assert (entry.unique_id, entry.title) == ("station_pb:43", "Bern Bollwerk (PubliBike)")
    assert CONF_STATION_CATEGORIES not in entry.data and CONF_STATION_SPLIT not in entry.data
    assert er.async_get(hass).async_get(row.entity_id) is None
    assert entry.options == {CONF_SCAN_INTERVAL: 5}


async def test_station_search_while_the_service_is_down(hass: HomeAssistant, enable_custom_integrations, fake_client) -> None:
    fake_client.async_find_stations.side_effect = SharedMobilityError("down")
    result = await _menu(hass, "station")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_SEARCH: "Bern"})
    assert (result["step_id"], result["errors"]) == ("station", {"base": "cannot_connect"})
    fake_client.async_find_stations.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_SEARCH: "Bern"})
    assert result["step_id"] == "station_pick"


async def test_area_options(hass: HomeAssistant, enable_custom_integrations) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="area_46.9500_7.4400_500", title="Bern",
        data={CONF_ENTRY_TYPE: ENTRY_TYPE_AREA, CONF_LATITUDE: 46.95, CONF_LONGITUDE: 7.44, CONF_RADIUS: 500},
        options={CONF_CATEGORIES: ["bike"], CONF_SCAN_INTERVAL: 2, CONF_PROVIDERS: ["lime"], CONF_SHOW_ON_MAP: False},
    )
    entry.add_to_hass(hass)
    with patch("custom_components.swiss_shared_mobility.coordinator.SharedMobilityClient") as client:
        client.return_value.async_identify = AsyncMock(return_value=[STATION])
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        result = await hass.config_entries.options.async_init(entry.entry_id)
        # What operates here now, and the selected provider that has nothing available.
        providers = next(v for k, v in result["data_schema"].schema.items() if k == CONF_PROVIDERS)
        assert providers.config["options"] == [{"value": "publibike", "label": "PubliBike"}, {"value": "lime", "label": "lime"}]

        new = {CONF_CATEGORIES: ["e_bike"], CONF_PROVIDERS: ["publibike"], CONF_SCAN_INTERVAL: 4, CONF_SHOW_ON_MAP: True}
        result = await hass.config_entries.options.async_configure(result["flow_id"], {**new, CONF_CATEGORIES: []})
        assert result["errors"] == {"base": "no_category"}
        result = await hass.config_entries.options.async_configure(result["flow_id"], new)
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == new


async def test_area_options_while_the_entry_is_not_loaded(hass: HomeAssistant, enable_custom_integrations) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Bern", options={CONF_CATEGORIES: ["bike"], CONF_PROVIDERS: ["lime"]},
                            data={CONF_ENTRY_TYPE: ENTRY_TYPE_AREA, CONF_LATITUDE: 46.95, CONF_LONGITUDE: 7.44, CONF_RADIUS: 500})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "init")


async def test_station_options_are_the_interval(hass: HomeAssistant, enable_custom_integrations) -> None:
    entry = _station_entry()
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert list(result["data_schema"].schema) == [CONF_SCAN_INTERVAL]
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_SCAN_INTERVAL: 3.0})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_SCAN_INTERVAL: 3} and isinstance(entry.options[CONF_SCAN_INTERVAL], int)
