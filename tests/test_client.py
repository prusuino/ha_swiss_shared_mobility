"""The sharedmobility.ch client against real answers (fixtures/ holds
unmodified features of the identify and the find endpoint, read on
2026-12-27), and what it makes of a service that fails."""
from __future__ import annotations

import json
from pathlib import Path

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.swiss_shared_mobility.api import SharedMobilityClient, SharedMobilityError, parse_feature
from custom_components.swiss_shared_mobility.const import API_BASE

FIXTURES = Path(__file__).parent / "fixtures"
LAT, LON = 47.3779, 8.5402


def _fixture(name: str) -> list:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


async def test_area_search(hass: HomeAssistant, aioclient_mock) -> None:
    features = _fixture("identify_zurich_hb.json")
    aioclient_mock.get(f"{API_BASE}/identify", json=features + features[:1])
    client = SharedMobilityClient(async_get_clientsession(hass))
    offers = await client.async_identify(LAT, LON, 1000, max_pages=1)

    assert [o.id for o in offers] == [o.id for o in sorted(offers, key=lambda o: o.distance_m)]
    assert len(offers) == len(features)  # the repeated one counts once
    assert client.truncated is False
    car_station = next(o for o in offers if o.provider_id == "mobility")
    assert (car_station.count, car_station.by_category, car_station.pickup_type) == (2, {"car": 2}, "station_based")
    # The bike that is disabled is known, but not available.
    assert sorted(o.count for o in offers if o.provider_id == "velospot") == [0, 1]
    query = aioclient_mock.mock_calls[0][1].query
    assert (query["Geometry"], query["Tolerance"], query["offset"]) == (f"{LON},{LAT}", "1000", "0")


async def test_only_the_circle_counts(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{API_BASE}/identify", json=_fixture("identify_zurich_hb.json"))
    client = SharedMobilityClient(async_get_clientsession(hass))
    everything = await client.async_identify(LAT, LON, 1000, max_pages=1)
    radius = int(everything[2].distance_m) + 1
    near = await client.async_identify(LAT, LON, radius, max_pages=1)
    assert 3 <= len(near) < len(everything)
    assert all(o.distance_m <= radius for o in near)


async def test_station_search(hass: HomeAssistant, aioclient_mock) -> None:
    free_floating = [f for f in _fixture("identify_zurich_hb.json") if f["attributes"]["pickup_type"] == "free_floating"]
    aioclient_mock.get(f"{API_BASE}/find", json=_fixture("find_bern_bahnhof.json") + free_floating)
    stations = await SharedMobilityClient(async_get_clientsession(hass)).async_find_stations("Bern Bahnhof")
    assert len(stations) == 3
    assert {s.provider_id for s in stations} == {"mobility", "velospot"}
    big = next(s for s in stations if s.id == "mobility:70025")
    assert (big.station_name, big.count, big.by_category) == ("Bern Bahnhof", 12, {"car": 12})
    assert aioclient_mock.mock_calls[0][1].query["searchText"] == "Bern Bahnhof"


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        ({"status": 503}, "503"),
        ({"exc": aiohttp.ClientError("no route")}, "no route"),
        ({"exc": TimeoutError()}, "timeout"),
        ({"exc": aiohttp.ConnectionTimeoutError(f"Connection timeout to host {API_BASE}/identify?Geometry={LON},{LAT}")}, "timeout"),
        ({"text": "<html>maintenance</html>"}, "invalid JSON"),
        ({"json": {"error": "x"}}, "unexpected payload"),
    ],
)
async def test_failures_say_what_happened(hass: HomeAssistant, aioclient_mock, answer: dict, message: str) -> None:
    aioclient_mock.get(f"{API_BASE}/identify", **answer)
    with pytest.raises(SharedMobilityError, match=message) as failed:
        await SharedMobilityClient(async_get_clientsession(hass)).async_identify(LAT, LON, 500)
    assert str(LAT) not in str(failed.value)  # the place stays out of the log


async def test_an_unusable_feature_does_not_fail_the_refresh(hass: HomeAssistant, aioclient_mock) -> None:
    features = _fixture("identify_zurich_hb.json")
    aioclient_mock.get(f"{API_BASE}/identify", json=[{"id": "x", "attributes": {}, "geometry": None}, *features])
    offers = await SharedMobilityClient(async_get_clientsession(hass)).async_identify(LAT, LON, 1000, max_pages=1)
    assert len(offers) == len(features)


def test_a_vehicle_type_as_plain_text_or_missing() -> None:
    feature = _fixture("identify_zurich_hb.json")[0]
    plain = {**feature, "attributes": {**feature["attributes"], "vehicle_type": "E-Bike"}}
    assert parse_feature(plain).categories == ["e_bike"]
    missing = {**feature, "attributes": {**feature["attributes"], "vehicle_type": None}}
    assert parse_feature(missing).categories == ["other"]


ODD_FEATURES = [
    None,
    "a string where a feature belongs",
    42,
    ["a", "list"],
    {"id": "x", "attributes": "text", "geometry": {"x": LON, "y": LAT}},
    {"id": "x", "attributes": ["a", "list"], "geometry": {"x": LON, "y": LAT}},
    {"id": "x", "attributes": {"id": "odd", "vehicle_type": 7}, "geometry": {"x": LON, "y": LAT}},
    {"id": "x", "attributes": {"id": "odd", "vehicle_type": [{"type": "Car"}]}, "geometry": {"x": LON, "y": LAT}},
    {"id": "x", "attributes": {"id": "odd"}, "geometry": "8.54,47.37"},
    {"id": "x", "attributes": {"id": "odd"}, "geometry": [LON, LAT]},
]


@pytest.mark.parametrize("odd", ODD_FEATURES, ids=[f"odd{index}" for index in range(len(ODD_FEATURES))])
def test_an_odd_feature_is_not_an_offer(odd) -> None:
    assert parse_feature(odd) is None
    assert parse_feature(odd, LAT, LON) is None


async def test_odd_features_do_not_fail_the_area_search(hass: HomeAssistant, aioclient_mock) -> None:
    features = _fixture("identify_zurich_hb.json")
    aioclient_mock.get(f"{API_BASE}/identify", json=[*ODD_FEATURES, *features])
    offers = await SharedMobilityClient(async_get_clientsession(hass)).async_identify(LAT, LON, 1000, max_pages=1)
    assert len(offers) == len(features)


async def test_odd_features_do_not_fail_the_station_search(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{API_BASE}/find", json=[*ODD_FEATURES, *_fixture("find_bern_bahnhof.json")])
    stations = await SharedMobilityClient(async_get_clientsession(hass)).async_find_stations("Bern Bahnhof")
    assert len(stations) == 3
