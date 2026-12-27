"""An entry from setup to unload: names, attributes and registry rows of its
sensors, a service that does not answer (with a translated reason), a station
that learns its vehicle types or drops out of the feed, changed options."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.swiss_shared_mobility import frontend, geo_location, sensor
from custom_components.swiss_shared_mobility.api import Offer, SharedMobilityError
from custom_components.swiss_shared_mobility.const import (
    ATTRIBUTION,
    CONF_CATEGORIES,
    CONF_ENTRY_TYPE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_SHOW_ON_MAP,
    CONF_STATION_CATEGORIES,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    CONF_STATION_SPLIT,
    DOMAIN,
    ENTRY_TYPE_AREA,
    ENTRY_TYPE_STATION,
)

CLIENT = "custom_components.swiss_shared_mobility.coordinator.SharedMobilityClient"
PREFIX = "sensor.shared_mobility_zurich_hb"
SCOOTER = Offer(id="s1", provider_id="bolt", provider_name="Bolt", pickup_type="free_floating", latitude=47.378, longitude=8.541,
                categories=["e_scooter"], count=1, by_category={"e_scooter": 1}, distance_m=60.4)


def _station(count: int = 3, by_category: dict[str, int] | None = None, **extra) -> Offer:
    return Offer(id="v:1", provider_id="velospot", provider_name="Velospot", pickup_type="station_based", latitude=47.379, longitude=8.542,
                 categories=["bike", "e_bike"], count=count, by_category={"bike": 1, "e_bike": 2} if by_category is None else by_category,
                 station_name="Zurich HB", distance_m=120, extra=extra)


@pytest.fixture
def identify():
    with patch(CLIENT) as client:
        client.return_value.truncated = False
        client.return_value.async_identify = AsyncMock(return_value=[SCOOTER, _station()])
        yield client.return_value


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _refresh(hass: HomeAssistant, entry: MockConfigEntry, client, offers: list[Offer]) -> None:
    client.async_identify.return_value = offers
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def _area(**options) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN, unique_id="area_x", title="Zurich HB",
        data={CONF_ENTRY_TYPE: ENTRY_TYPE_AREA, CONF_LATITUDE: 47.3779, CONF_LONGITUDE: 8.5402, CONF_RADIUS: 500},
        options={CONF_CATEGORIES: ["bike", "e_scooter", "car"], **options},
    )


def _favorite(**data) -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, unique_id="station_v:1", title="Zurich HB", data={
        CONF_ENTRY_TYPE: ENTRY_TYPE_STATION, CONF_STATION_ID: "v:1", CONF_STATION_NAME: "Zurich HB",
        CONF_LATITUDE: 47.379, CONF_LONGITUDE: 8.542, **data})


async def test_area_sensors_and_markers(hass: HomeAssistant, enable_custom_integrations, identify) -> None:
    entry = await _setup(hass, _area(**{CONF_SHOW_ON_MAP: True}))
    total = hass.states.get(f"{PREFIX}_available")
    # One scooter and the bike of the station; its e-bikes are not selected.
    assert (total.state, total.name, total.attributes["attribution"]) == ("2", "Zurich HB Available", ATTRIBUTION)
    assert total.attributes["radius_m"] == 500 and total.attributes["stations"] == 1
    assert total.attributes["by_provider"] == {"Bolt": 1, "Velospot": 1}

    scooters = hass.states.get(f"{PREFIX}_e_scooter_available")
    assert (scooters.state, scooters.name) == ("1", "Zurich HB E-scooter available")
    assert (scooters.attributes["nearest_distance_m"], scooters.attributes["nearest_provider"]) == (60, "Bolt")
    cars = hass.states.get(f"{PREFIX}_car_available")
    assert cars.state == "0" and "nearest_provider" not in cars.attributes

    nearest = hass.states.get(f"{PREFIX}_nearest")
    assert (nearest.state, nearest.name, nearest.attributes["category"]) == ("60", "Zurich HB Nearest vehicle", "e_scooter")
    assert "station" not in nearest.attributes

    markers = {s.name: s for s in hass.states.async_all("geo_location")}
    assert set(markers) == {"Bolt e-scooter", "Velospot Zurich HB"}
    assert markers["Bolt e-scooter"].attributes["icon"] == "mdi:scooter-electric"
    assert markers["Velospot Zurich HB"].attributes["available"] == 3

    await _refresh(hass, entry, identify, [_station()])
    nearest = hass.states.get(f"{PREFIX}_nearest")
    assert (nearest.state, nearest.attributes["station"], nearest.attributes["category"]) == ("120", "Zurich HB", ["bike", "e_bike"])
    assert [s.name for s in hass.states.async_all("geo_location")] == ["Velospot Zurich HB"]

    await _refresh(hass, entry, identify, [])
    nearest = hass.states.get(f"{PREFIX}_nearest")
    assert nearest.state == "unknown" and "provider" not in nearest.attributes


async def test_nothing_starts_disabled_and_the_users_choices_stay(hass: HomeAssistant, enable_custom_integrations, identify) -> None:
    entry = _area()
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    row = registry.async_get_or_create("sensor", DOMAIN, f"{entry.entry_id}_car_available", config_entry=entry,
                                       suggested_object_id="shared_mobility_zurich_hb_car_available", disabled_by=er.RegistryEntryDisabler.USER)
    registry.async_update_entity(row.entity_id, name="Cars nearby")
    await _setup(hass, entry)
    rows = {r.unique_id.removeprefix(f"{entry.entry_id}_"): r for r in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert set(rows) == {"available", "nearest", "bike_available", "e_scooter_available", "car_available"}
    assert {key for key, r in rows.items() if r.disabled_by} == {"car_available"}
    assert rows["car_available"].name == "Cars nearby" and rows["car_available"].entity_id == row.entity_id


async def test_unreachable_at_setup_gives_a_translated_reason(hass: HomeAssistant, enable_custom_integrations, identify) -> None:
    identify.async_identify.side_effect = SharedMobilityError("down")
    entry = await _setup(hass, _area())
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "refresh_failed"
    assert entry.error_reason_translation_placeholders == {"error": "down"}


def test_the_reason_exists_in_every_language() -> None:
    folder = Path(sensor.__file__).parent
    files = [folder / "strings.json", *(folder / "translations").glob("*.json")]
    assert len(files) == 5
    for file in files:
        assert "{error}" in json.loads(file.read_text(encoding="utf-8"))["exceptions"]["refresh_failed"]["message"]


@pytest.mark.parametrize("kind", [_area, _favorite])
async def test_an_outage_is_logged_once(hass: HomeAssistant, enable_custom_integrations, identify, caplog, kind) -> None:
    entry = await _setup(hass, kind())
    identify.async_identify.side_effect = SharedMobilityError("down")
    for _ in range(3):
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(f"{PREFIX}_available").state == "unavailable"
    assert caplog.text.count(f"Error fetching {DOMAIN}_{entry.entry_id} data: down") == 1
    issue_id = f"unreachable_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None

    # Unloading takes the notice along.
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_changed_options_reload_the_entry(hass: HomeAssistant, enable_custom_integrations, identify) -> None:
    entry = await _setup(hass, _area())
    hass.config_entries.async_update_entry(entry, options={CONF_CATEGORIES: ["bike"], CONF_SCAN_INTERVAL: 7})
    await hass.async_block_till_done()
    assert hass.states.get(f"{PREFIX}_car_available") is None
    assert entry.runtime_data.update_interval.total_seconds() == 420


async def test_a_station_learns_its_vehicle_types(hass: HomeAssistant, enable_custom_integrations, identify) -> None:
    identify.async_identify.return_value = [_station(count=0, by_category={})]
    entry = await _setup(hass, _favorite())
    state = hass.states.get(f"{PREFIX}_available")
    assert (state.state, state.name, state.attributes["by_category"]) == ("0", "Zurich HB Vehicles", {})

    await _refresh(hass, entry, identify, [_station(count=1, by_category={"bike": 1})])
    assert hass.states.get(f"{PREFIX}_available").name == "Zurich HB Bikes"
    assert hass.states.get(f"{PREFIX}_bike_available") is None  # one type: the count says it all

    await _refresh(hass, entry, identify, [_station(station_address="Bahnhofplatz", station_status_returning=False)])
    assert (entry.data[CONF_STATION_CATEGORIES], entry.data[CONF_STATION_SPLIT]) == (["bike", "e_bike"], True)
    state = hass.states.get(f"{PREFIX}_available")
    assert (state.state, state.name) == ("3", "Zurich HB Vehicles")
    assert state.attributes["address"] == "Bahnhofplatz"
    assert (state.attributes["renting"], state.attributes["returning"]) == (True, False)
    assert hass.states.get(f"{PREFIX}_e_bike_available").state == "2"

    # Not in the feed: unavailable, not 0.
    await _refresh(hass, entry, identify, [])
    assert {hass.states.get(f"{PREFIX}_{key}available").state for key in ("", "bike_", "e_bike_")} == {"unavailable"}
    assert entry.runtime_data.last_update_success is True


def test_parallel_updates_are_declared() -> None:
    assert sensor.PARALLEL_UPDATES == geo_location.PARALLEL_UPDATES == 0


async def test_a_failed_registration_of_the_files_is_tried_again(hass: HomeAssistant) -> None:
    with patch.object(frontend, "async_serve_files", AsyncMock(side_effect=[OSError("disk"), None])) as serve:
        with pytest.raises(OSError):
            await frontend.async_serve_frontend(hass)
        await frontend.async_serve_frontend(hass)
        await frontend.async_serve_frontend(hass)
    assert serve.await_count == 2
