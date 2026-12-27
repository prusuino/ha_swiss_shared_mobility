"""Triggers for Swiss Shared Mobility.

"Vehicle count crossed a threshold" and "Nearest vehicle crossed a
distance" for the automation editor's trigger list. The count trigger
watches the available-vehicle sensors of an area or a station (all
vehicles or one category), the distance trigger the nearest-vehicle sensor
of an area. A target that expands to other entities (a device, an area) is
narrowed to the ones this integration created.

The triggers are offered from Home Assistant 2026.10 on. The trigger
platform API itself exists since 2026.4, but the behaviour option the
triggers use ("each") came later, and 2026.10 is the first version they
were tested on. On an older version the module still imports, but offers
no triggers.
"""
from __future__ import annotations

from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN, SensorDeviceClass
from homeassistant.const import MAJOR_VERSION, MINOR_VERSION
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .units import state_in_metres

try:
    if (MAJOR_VERSION, MINOR_VERSION) < (2026, 10):
        raise ImportError("triggers need Home Assistant 2026.10")
    from homeassistant.helpers.automation import DomainSpec
    from homeassistant.helpers.trigger import (
        Trigger,
        make_entity_numerical_state_crossed_threshold_trigger,
    )
except ImportError:  # Home Assistant before 2026.10: no triggers
    TRIGGERS: dict[str, type[Trigger]] = {}
else:
    COUNT_SPECS = {SENSOR_DOMAIN: DomainSpec()}
    DISTANCE_SPECS = {SENSOR_DOMAIN: DomainSpec(device_class=SensorDeviceClass.DISTANCE)}

    def _own_entities(hass: HomeAssistant, entities: set[str], distance: bool) -> set[str]:
        """Keep only entities created by this integration: the nearest-vehicle
        sensor (distance=True) or the vehicle-count sensors (distance=False)."""
        registry = er.async_get(hass)
        kept: set[str] = set()
        for entity_id in entities:
            entry = registry.async_get(entity_id)
            if entry is None or entry.platform != DOMAIN:
                continue
            if (entry.unique_id or "").endswith("_nearest") == distance:
                kept.add(entity_id)
        return kept

    class _VehicleCountCrossed(make_entity_numerical_state_crossed_threshold_trigger(COUNT_SPECS, None)):  # type: ignore[misc]
        """The number of available vehicles crosses the configured threshold."""

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), distance=False)

    class _NearestVehicleCrossed(make_entity_numerical_state_crossed_threshold_trigger(DISTANCE_SPECS)):  # type: ignore[misc]
        """The distance to the nearest vehicle crosses the configured threshold
        (metres). The sensor's state is converted to metres first, so a
        display unit changed to km or ft still compares correctly."""

        def _get_tracked_value(self, state: State) -> float | None:
            return state_in_metres(state)

        def entity_filter(self, entities: set[str]) -> set[str]:
            return _own_entities(self._hass, super().entity_filter(entities), distance=True)

    TRIGGERS = {
        "vehicle_count_crossed_threshold": _VehicleCountCrossed,
        "nearest_vehicle_crossed_distance": _NearestVehicleCrossed,
    }


async def async_get_triggers(hass: HomeAssistant) -> dict[str, type[Trigger]]:
    """Return the triggers of this integration."""
    return TRIGGERS
