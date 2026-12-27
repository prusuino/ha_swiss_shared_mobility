"""Diagnostics carry no distances and no addresses: a handful of distances
to public points, or the names of the stations around a place, is enough to
work out that place."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant, State
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.swiss_shared_mobility.api import Offer, SharedMobilityError
from custom_components.swiss_shared_mobility.const import (
    CONF_CATEGORIES,
    CONF_ENTRY_TYPE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIUS,
    DOMAIN,
    ENTRY_TYPE_AREA,
)
from custom_components.swiss_shared_mobility.diagnostics import (
    REDACTED,
    _compact,
    _entity_state,
    async_get_config_entry_diagnostics,
)


def test_distances_are_redacted_in_data_and_attributes() -> None:
    data = {"name": "A", "distance_km": 1.2, "nearest_distance_m": 80, "items": [{"distance": 5, "free": 3}], "latitude": 47.0}
    assert _compact(data) == {
        "name": "A",
        "distance_km": REDACTED,
        "nearest_distance_m": REDACTED,
        "items": [{"distance": REDACTED, "free": 3}],
        "latitude": REDACTED,
    }
    assert _compact({"distance_km": None}) == {"distance_km": None}


def test_addresses_and_names_of_stations_are_redacted() -> None:
    offer = {"station_name": "Bern Bahnhof", "extra": {"station_address": "Bahnhofplatz 1"}, "station": "Bern Bahnhof", "stations": 4}
    assert _compact(offer) == {"station_name": REDACTED, "extra": {"station_address": REDACTED}, "station": REDACTED, "stations": 4}


def test_distance_states_are_redacted() -> None:
    assert _entity_state("geo_location.marker", State("geo_location.marker", "2.4")) == REDACTED
    assert _entity_state("sensor.nearest", State("sensor.nearest", "120", {"device_class": "distance"})) == REDACTED
    assert _entity_state("sensor.nearest", State("sensor.nearest", "unavailable", {"device_class": "distance"})) == "unavailable"
    assert _entity_state("sensor.free", State("sensor.free", "12")) == "12"
    assert _entity_state("sensor.gone", None) is None


def test_long_values_are_cut_and_everything_is_json() -> None:
    many = _compact({"list": list(range(30)), "map": {i: i for i in range(30)}, "text": "x" * 400})
    assert len(many["list"]) == 26 and many["list"][-1] == "… 5 more (30 total)"
    assert many["map"]["…"] == "5 more keys (30 total)"
    assert len(many["text"]) == 301
    assert _compact([datetime(2026, 12, 27, 9, 0), timedelta(minutes=2), None]) == ["2026-12-27T09:00:00", 120.0, None]
    assert _compact(ValueError("odd")) == "odd"
    nested: dict = {}
    for _ in range(12):
        nested = {"a": nested}
    assert "…" in json.dumps(_compact(nested), ensure_ascii=False)


async def test_download_leaves_out_the_place(hass: HomeAssistant, enable_custom_integrations) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="area_47.3779_8.5402_500", title="My flat",
        data={CONF_ENTRY_TYPE: ENTRY_TYPE_AREA, CONF_LATITUDE: 47.3779, CONF_LONGITUDE: 8.5402, CONF_RADIUS: 500},
        options={CONF_CATEGORIES: ["bike"]},
    )
    entry.add_to_hass(hass)
    offer = Offer(id="v:1", provider_id="velospot", provider_name="Velospot", pickup_type="station_based", latitude=47.3791, longitude=8.5422,
                  categories=["bike"], count=2, by_category={"bike": 2}, station_name="Bahnhofquai", distance_m=777.4)
    with patch("custom_components.swiss_shared_mobility.coordinator.SharedMobilityClient") as client:
        client.return_value.async_identify = AsyncMock(return_value=[offer])
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        loaded = await async_get_config_entry_diagnostics(hass, entry)
        client.return_value.async_identify = AsyncMock(side_effect=SharedMobilityError("url with 47.3779"))
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    failed = await async_get_config_entry_diagnostics(hass, entry)
    for text in (json.dumps(loaded, ensure_ascii=False), json.dumps(failed, ensure_ascii=False)):
        for private in ("47.37", "8.54", "Bahnhofquai", '"777"', "777.4"):
            assert private not in text, private
    # Entity ids and names stay readable, as the README says.
    assert (loaded["entry"]["title"], loaded["entry"]["unique_id"]) == (REDACTED, REDACTED)
    assert loaded["entry"]["options"] == {"categories": ["bike"]}
    assert loaded["coordinators"]["coordinator"]["last_exception"] is None
    coordinator = failed["coordinators"]["coordinator"]
    assert (coordinator["last_update_success"], coordinator["last_exception"]) == (False, "UpdateFailed")
    assert (coordinator["update_interval_seconds"], coordinator["data"]["total"]) == (120.0, 2)
    assert {e["entity_id"] for e in loaded["entities"]} == {f"sensor.shared_mobility_my_flat_{key}" for key in ("available", "nearest", "bike_available")}
