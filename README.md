# Swiss Shared Mobility (sharedmobility.ch)

![Swiss Shared Mobility](docs/readme_header.png)

[![marketplace_badge](https://img.shields.io/badge/Marketplace-Default-41BDF5.svg)](https://hacs.xyz/docs/marketplace/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/prusuino/ha_swiss_shared_mobility/blob/main/LICENSE)
[![Release](https://img.shields.io/github/v/release/prusuino/ha_swiss_shared_mobility)](https://github.com/prusuino/ha_swiss_shared_mobility/releases)
[![Validate](https://github.com/prusuino/ha_swiss_shared_mobility/actions/workflows/validate.yml/badge.svg)](https://github.com/prusuino/ha_swiss_shared_mobility/actions/workflows/validate.yml)
[![Tests](https://github.com/prusuino/ha_swiss_shared_mobility/actions/workflows/tests.yml/badge.svg)](https://github.com/prusuino/ha_swiss_shared_mobility/actions/workflows/tests.yml)
[![Home Assistant](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fprusuino%2Fha_swiss_shared_mobility%2Fmain%2Fhacs.json&query=%24.homeassistant&label=Home%20Assistant&suffix=%2B&color=41BDF5)](https://www.home-assistant.io/)
[![Quality scale](https://img.shields.io/badge/Quality%20Scale-Platinum-e5e4e2.svg)](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
[![Downloads](https://img.shields.io/github/downloads/prusuino/ha_swiss_shared_mobility/total?label=Downloads&color=brightgreen)](https://github.com/prusuino/ha_swiss_shared_mobility/releases)
<a href="https://www.buymeacoffee.com/prusuino"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="20"></a>

A Home Assistant custom integration that shows shared bikes, e-bikes, e-scooters, mopeds and cars available near you in Switzerland, sourced from the official **sharedmobility.ch** platform of the Swiss Federal Office of Energy (SFOE).

## Highlights

- **Around 45 sharing systems in one place**: bikes, e-bikes, cargo bikes, e-scooters, mopeds and cars from sharedmobility.ch
- **Area**: the available vehicles per type within a radius, and the distance to the nearest one
- **Station**: a favorite station of a station-based system with its vehicle count
- **Map markers**: optionally the 50 nearest vehicles on any Map card
- **Triggers and conditions**: vehicle count crossed a threshold, nearest vehicle within a distance
- **Dashboard strategy**: Map, Areas and Stations views without building a card
- **Light on the public API**: polled every 2 minutes by default, adjustable from 1 to 10 minutes

![Example dashboard for an area around Zurich main station with the vehicle counts per type, a station, the vehicles per provider and the map markers](docs/dashboard.png)

[![Open in Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=prusuino&repository=ha_swiss_shared_mobility&category=integration)

No account or key is needed. Setup is a circle on the map and a tick per vehicle type; names are in German, English, French and Italian, with entity ids that are English in every language.

## Background

sharedmobility.ch combines the live data of the Swiss shared-mobility providers (around 45 systems, e.g. PubliBike, Velospot, Donkey Republic, nextbike, Bolt, Dott, Lime, Voi, Bird, Mobility car sharing) in one open API — no account or key required. The integration offers two independent ways to use it, chosen when you add the integration:

- **Area** — everything available within a radius around a location, counted per vehicle type, plus the distance to the nearest vehicle. Repeatable — add the integration again for another place (home, office, station).
- **Station** — one favorite station of a station-based system, e.g. your regular Mobility car-sharing location or bike-sharing dock. Repeatable as well.

## Use cases

- **Before you leave**: see at a glance whether an e-scooter or a bike stands nearby, and how far away it is.
- **The last mile**: an area around the station you arrive at, with only the providers you have an account with.
- **Your car-sharing location**: a station entry shows how many cars are there, and an automation tells you when one is back.
- **A wall tablet**: the vehicles around your place on a map, next to the public-transport departures.

## What it provides

### Area

| Entity | Description |
|---|---|
| `sensor.shared_mobility_<name>_available` | Number of available vehicles of the selected types within the radius. Attributes: `by_category`, `by_provider`, `radius_m`, `stations`, `truncated` (true when the radius holds more than the 1500 offers one refresh reads: the counts are then too low, choose a smaller radius). |
| `sensor.shared_mobility_<name>_<type>_available` | One per selected vehicle type (`bike`, `e_bike`, `cargo_bike`, `e_scooter`, `moped`, `car`, `other`). Attributes: distance and provider of the nearest one. |
| `sensor.shared_mobility_<name>_nearest` | Distance (m) to the nearest available vehicle of the selected types. Attributes: provider, type, pickup type, coordinates, station name for station-based systems. |
| `geo_location.*` | Optional (see options): the 50 nearest available vehicles as markers on any Map card (`geo_location_sources: swiss_shared_mobility`). Attributes: `provider`, `categories`, `available` (vehicles at that point). Withdrawn while sharedmobility.ch does not answer. |

`<name>` is the name you give the area, e.g. `sensor.shared_mobility_home_available`. Entity IDs are English whatever language Home Assistant uses.

A station-based offer (e.g. a car-sharing location with three cars) counts with all of its available vehicles, split by vehicle type. Vehicles a provider reports as disabled or reserved are not counted.

### Station

| Entity | Description |
|---|---|
| `sensor.shared_mobility_<station>_available` | Number of vehicles available at the station, named after the vehicle type (e.g. "Bern Bahnhof (Mobility) Cars"; "Vehicles" if the station holds several types). Attributes: provider, vehicle types, `by_category` (count per type), address (if published), whether the station is renting/returning. Unavailable while the provider does not report the station. |
| `sensor.shared_mobility_<station>_<type>_available` | Only for stations holding several vehicle types whose provider reports each vehicle: one count per type. Types are learned while the station has vehicles, so a sensor can appear later. While a provider does not say how the vehicles present split, these sensors are unknown. Some providers (e.g. Velospot) only publish which types a station accepts — those stations get the single "Vehicles" sensor. |

## Automations

On Home Assistant 2026.10 or newer the integration adds its own entries to the automation editor's trigger list, on 2026.11 or newer also to the condition list. They target the integration's own sensors (pick an entity, an entry's device or an area); the usual *for* duration and behaviour options apply.

| Trigger | Fires when |
|---|---|
| **Vehicle count crossed a threshold** | the number of available vehicles of an area or a station (all vehicles or one category) crosses the threshold you set |
| **Nearest vehicle crossed a distance** | the distance to the nearest vehicle of an area crosses the distance you set (metres) |

| Condition | Passes while |
|---|---|
| **Vehicles are available** | at least the **minimum number** of vehicles is available |
| **Nearest vehicle is within** | the nearest vehicle is within the **distance** in metres |

```yaml
triggers:
  - trigger: swiss_shared_mobility.vehicle_count_crossed_threshold
    target:
      entity_id: sensor.shared_mobility_zurich_hb_e_bike_available
    options:
      threshold:
        type: above
        value:
          number: 0
conditions:
  - condition: swiss_shared_mobility.nearest_vehicle_within
    target:
      entity_id: sensor.shared_mobility_zurich_hb_nearest
    options:
      metres: 300
```

**Tell me when a vehicle comes within 200 m, as long as at least two are in the area** (the trigger on the distance sensor, the condition on the count):

```yaml
triggers:
  - trigger: swiss_shared_mobility.nearest_vehicle_crossed_distance
    target:
      entity_id: sensor.shared_mobility_zurich_hb_nearest
    options:
      threshold:
        type: below
        value:
          number: 200
conditions:
  - condition: swiss_shared_mobility.vehicles_available
    target:
      entity_id: sensor.shared_mobility_zurich_hb_available
    options:
      level: 2
```

## Dashboard

The integration ships a **dashboard strategy**: a recipe Home Assistant renders in the browser, rather than a dashboard written into your configuration. Nothing is stored, nothing is overwritten, and the result follows your setup — add a config entry and its section appears on the next page load; remove one and it is gone.

The integration deliberately does not create or modify any dashboard on your behalf — your dashboards stay entirely under your own control.

### Adding the strategy as a resource

The integration serves the strategy file, but registering it as a Lovelace resource is left to you — the resource list is part of your dashboard configuration, and an integration has no business writing into it. It is a one-time step:

**Settings → Dashboards → ⋮ (top right) → Resources → + Add resource**

| Field | Value |
|---|---|
| URL | `/swiss_shared_mobility_files/swiss-shared-mobility-dashboard.js` |
| Resource type | JavaScript module |

The *Resources* entry is only shown when **Advanced mode** is enabled in your user profile (click your name at the bottom of the sidebar). Then reload the page (Ctrl/Cmd+Shift+R).

### Using the strategy

1. **Settings → Dashboards → + Add dashboard → New dashboard from scratch**, give it a name.
2. Open it, then **✏️ (edit) → ⋮ → Raw configuration editor**.
3. Replace the entire content with:

```yaml
strategy:
  type: custom:swiss-shared-mobility
views: []
```

4. Save.

You get:

- a **Map** view — the vehicles currently reported around your areas on a full-screen map, zoomed to fit them. It is only there while an area has *show on map* enabled and vehicles are reported; the markers are transient, so the view appears and disappears with them;
- an **Areas** view — one section per area: the total, the distance to the nearest vehicle and one tile per vehicle type;
- a **Stations** view — one section per favourite station with its vehicle count, and one tile per type for stations that report several. The source is credited at the bottom.

The strategy also appears under **+ Add dashboard** as *Swiss Shared Mobility*, which does the same thing without the raw editor.

Everything the strategy produces is a normal Home Assistant dashboard built from standard cards. If you would rather arrange things yourself, the entities above are all you need — the strategy is an offer, not a requirement.

### Adjusting the strategy

A strategy dashboard has no card editor — the layout is generated fresh on every load. You still have two ways to shape it without giving that up:

**Options.** Anything you add under `strategy:` is passed to the recipe:

```yaml
strategy:
  type: custom:swiss-shared-mobility
  title: My title
  max_columns: 3
views: []
```

| Option | Effect |
|---|---|
| `title` | dashboard title |
| `max_columns` | column count of the generated section views |
| `map: false` | leave out the map view |

**One view inside your own dashboard.** Instead of a separate dashboard, let the strategy fill a single view of one you already have. Open your dashboard's raw configuration editor and add a view:

```yaml
views:
  - title: Home
    # ... your own cards ...
  - title: Swiss Shared Mobility
    strategy:
      type: custom:swiss-shared-mobility
```

That view is regenerated like the full dashboard is, so new config entries still appear by themselves, while every other view stays yours to edit. The same options work here too.

> **Take control** (⋮ menu) turns a strategy dashboard into a static one you can edit card by card — but it is one-way: the dashboard stops following your config entries from then on. Prefer the two approaches above.

## Installation

### Home Assistant Marketplace (recommended)

1. Open **Settings → Marketplace** (Home Assistant 2026.11 or newer; on older versions open **HACS**), search for **"Swiss Shared Mobility"** and download it — or use the button, which opens the integration directly in your Marketplace:

   [![Open in Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=prusuino&repository=ha_swiss_shared_mobility&category=integration)

2. Restart Home Assistant.

The integration is listed in the Marketplace default catalog (formerly the HACS default store), so no custom repository is needed.

### Manual

1. Copy the `custom_components/swiss_shared_mobility` folder into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.

## Setup

1. Go to **Settings → Devices & Services → Add Integration** and search for **"Swiss Shared Mobility"**.
2. Choose:
   - **Area around a location**: give it a name, place the circle on the map (it starts at your home location; radius 100–2000 m), tick the vehicle types and set the update interval (default 2 min).
   - **Favorite station**: search the station by name (e.g. "Bern Bahnhof"), then pick it from the list. Only station-based systems have stations; free-floating vehicles are covered by an area.
3. Later changes via **Configure** on the integration entry:

| Option | Default | Description |
|---|---|---|
| Vehicle types | as chosen at setup | Area only: which types count, one sensor each. A deselected type's sensor is removed. |
| Providers | all | Area only: count vehicles of the selected providers; the list shows the providers seen in the area. |
| Update interval | 2 min | 1–10 minutes (area and station). |
| Show on map | off | Area only: the 50 nearest vehicles as `geo_location` markers. |

**Changing an entry later.** Open the entry's menu (⋮) under **Settings → Devices & Services** and choose **Reconfigure**: an area takes a new name, location, radius, categories or interval, a station entry runs the station search again. The entry keeps its id and the other options; entities keep their ids where the selection stays.

## Removal

1. **Settings → Devices & services → Swiss Shared Mobility**, open the entry's menu (⋮) and choose **Delete**; repeat for every area and station. The entities, their history, the map markers and the device go with the entry.
2. Remove the integration itself in the **Marketplace** (or HACS), then restart Home Assistant. With a manual installation, delete `custom_components/swiss_shared_mobility` instead.

## Troubleshooting

- **There are no markers on the map.** *Show on map* is off by default; switch it on in the area's **Configure** dialog (see [Setup](https://github.com/prusuino/ha_swiss_shared_mobility#setup)). Only the 50 nearest available vehicles get a marker, and the markers are withdrawn while sharedmobility.ch does not answer.
- **The strategy dashboard has no Map view.** The view is only there while an area has *show on map* enabled and vehicles are reported (see [Using the strategy](https://github.com/prusuino/ha_swiss_shared_mobility#using-the-strategy)).
- **The strategy is not offered under + Add dashboard, or there is no Resources entry.** The strategy file has to be registered as a dashboard resource once, and *Resources* is only shown with **Advanced mode** enabled in your user profile (see [Adding the strategy as a resource](https://github.com/prusuino/ha_swiss_shared_mobility#adding-the-strategy-as-a-resource)).
- **A provider I expect is missing.** Some providers report their vehicles only with the generic type "Other"; tick **Other** under the vehicle types in the **Configure** dialog, and check that the provider is not left out under **Providers** (see [Setup](https://github.com/prusuino/ha_swiss_shared_mobility#setup)).
- **The station search finds nothing.** Only station-based systems have stations; try a shorter or different name. Free-floating vehicles are covered by an area (see [Setup](https://github.com/prusuino/ha_swiss_shared_mobility#setup)).
- **A station has only one "Vehicles" sensor.** Its provider publishes only which types the station accepts, not each vehicle. Where each vehicle is reported, the types are learned while the station has vehicles, so a sensor can appear later (see [Station](https://github.com/prusuino/ha_swiss_shared_mobility#station)).
- **A station sensor stays "unavailable".** The provider does not report the station. After about an hour a notice appears under **Settings → Repairs**; pick another station with **Reconfigure** in the entry's menu, or delete the entry (see [Notes](https://github.com/prusuino/ha_swiss_shared_mobility#notes)).
- **Everything is "unavailable".** sharedmobility.ch cannot be reached; the sensors do not show stale data. They recover on their own, and after three failed refreshes in a row a notice appears under **Settings → Repairs** (see [Notes](https://github.com/prusuino/ha_swiss_shared_mobility#notes)).
- **The integration's triggers or conditions are not in the automation editor.** The triggers need Home Assistant 2026.10 or newer, the conditions 2026.11 or newer (see [Automations](https://github.com/prusuino/ha_swiss_shared_mobility#automations)).
- **Something else.** Switch on debug logging on the integration's page (**Enable debug logging**), reproduce the problem, switch it off again and attach the log and the entry's **Download diagnostics** file (coordinates are redacted, see [Notes](https://github.com/prusuino/ha_swiss_shared_mobility#notes)) to an [issue](https://github.com/prusuino/ha_swiss_shared_mobility/issues).

## Data updates

- Each entry asks sharedmobility.ch at its own interval: every 2 minutes by default, 1 to 10 minutes under **Configure**. The platform itself refreshes about every minute, and how fresh a vehicle's position is depends on its provider's own feed.
- An area is read in pages of 50 offers, four at a time, up to 1500 offers or two minutes. A station is read with one small search around its own position.
- While sharedmobility.ch does not answer, the sensors are unavailable and the map markers are withdrawn, instead of showing old data. Both return with the next successful refresh.

## Known limitations

- **Switzerland only**, and Liechtenstein, where a few providers report too.
- **Only what sharedmobility.ch delivers**: where a vehicle or station is, its type, its provider and whether it is available. There is no battery level, no price and no reservation. Some providers report their vehicles only with the generic type "Other"; tick **Other** if a provider you expect is missing.
- **Not every station says how its vehicles split by type.** In an area such a station counts towards each selected type it offers, so the sensors per type can add up to more than the total.
- **Distances are straight lines** from the centre of the area, not walking distances.
- **At most 1500 offers per area.** In the centre of a big city a large radius can hold more; the attribute `truncated` is then true and the counts are too low.
- **At most 50 map markers per area**, the nearest ones. A marker of a free-floating vehicle comes and goes with it and has no history worth keeping.

## Quality scale

The integration declares **Platinum** on the [Home Assistant integration quality scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/). Bronze: a config flow with tests, unique ids for every sensor, brand images, installation and removal instructions, a connection check before an entry is created, no duplicate entries, runtime data on the config entry. Silver on top of it: the sensors go unavailable and say so in the log while sharedmobility.ch cannot be reached, entries unload cleanly, every setup and Configure parameter is documented, parallel updates are declared, and the tests cover more than 95 % of the code (the test workflow fails below that). Gold on top of that: a device per entry, a diagnostics download, repair notices, a Reconfigure flow, sensor names and error messages from the translation files in German, English, French and Italian, the sensor icons in `icons.json` (a map marker keeps the icon of its vehicle type), and documentation of the data updates, use cases, examples, known limitations and troubleshooting. Platinum on top of that: no Python dependencies and Home Assistant's own web session for every request, and the whole code is typed and checked by mypy in strict mode on every push. The tier is self-assessed, as it is for every custom integration; the per-rule status is in `custom_components/swiss_shared_mobility/quality_scale.yaml`.

## Notes

- **Repairs.** When sharedmobility.ch has not answered for three refreshes in a row, or a favorite station has not been reported for about an hour, a notice appears under **Settings → Repairs**; it disappears on its own when the data is back.
- **Download diagnostics** (entry menu under **Settings → Devices & services**) gives the entry's configuration, what the integration last fetched and the current state of its entities, with coordinates, distances, station names and addresses, credentials and the entry's title and unique id redacted. Entity ids and entity names stay readable and can contain a place or stop name, so look through the file before attaching it to a public issue.

## Data source & license

This integration reads live data from the official sharedmobility.ch REST API (SFOE). Citing the source is required whenever this data is displayed — see [NOTICE.md](https://github.com/prusuino/ha_swiss_shared_mobility/blob/main/NOTICE.md). Every entity sets Home Assistant's `attribution` attribute accordingly.

## Disclaimer

This integration is provided **as-is, without any warranty**. Data is retrieved from a third-party published source and may be inaccurate, delayed, incomplete, or unavailable. A vehicle shown as available may already be taken when you get there — always check the provider's own app before relying on it. The author(s) accept **no responsibility or liability** for any damage, financial loss, incorrect readings, or other issues arising from using this integration, whether it stops working, behaves unexpectedly, or never worked correctly for your setup in the first place.

## License

Source code: MIT — see [LICENSE](https://github.com/prusuino/ha_swiss_shared_mobility/blob/main/LICENSE). Shared-mobility data: see [NOTICE.md](https://github.com/prusuino/ha_swiss_shared_mobility/blob/main/NOTICE.md) for the required attribution.

## Related integrations

More Home Assistant integrations from the same author:

- [Swiss Transport](https://github.com/prusuino/ha_swiss_transport) — live public-transport departure boards and saved connections
- [Swiss Charging Stations](https://github.com/prusuino/ha_swiss_charging_stations) — real-time availability of public EV charging stations in Switzerland
- [Swiss Parking](https://github.com/prusuino/ha_swiss_parking) — live free parking spaces in Swiss cities
- [Austrian Charging Stations](https://github.com/prusuino/ha_austrian_charging_stations) — real-time availability of public EV charging stations in Austria
- [Swiss Waters](https://github.com/prusuino/ha_swiss_waters) — live water temperature, water level, discharge and flood danger levels of Swiss rivers and lakes
- [Swiss Electricity Price](https://github.com/prusuino/ha_swiss_electricity_price) — electricity tariffs of any Swiss grid operator (ElCom)
- [Swiss Solar Reference Price](https://github.com/prusuino/ha_swiss_solar_reference_price) — the Swiss solar reference market price (SFOE)
- [Swiss Earthquakes](https://github.com/prusuino/ha_swiss_earthquakes) — recent Swiss earthquakes on the built-in map
- [Swiss Public Alerts](https://github.com/prusuino/ha_swiss_public_alerts) — official Swiss public alerts (Alertswiss) with home-location matching
- [Swiss Avalanche Bulletin](https://github.com/prusuino/ha_swiss_avalanche_bulletin) — the official SLF avalanche bulletin for your location
- [Swiss Hail Protection](https://github.com/prusuino/ha_swiss_hail_protection) — Swiss hail warnings for your blinds
- [Innoxel Master 3](https://github.com/prusuino/ha_innoxel_master3) — local control of the Innoxel Master 3 home-automation system
- [Swiss Lottery](https://github.com/prusuino/ha_swiss_lottery) — the latest Swiss Lotto, EuroMillions and EuroDreams draws from Swisslos, your tickets checked against every draw, with a dashboard card
- [Swiss Meteo](https://github.com/prusuino/ha_swiss_meteo) — MeteoSwiss open data: local forecast, live station values, official warnings, pollen, radar, station history and dashboard cards
- [Swiss Solar Forecast](https://github.com/prusuino/ha_swiss_solar_forecast) — PV production forecast from the MeteoSwiss local forecast and the Sonnendach solar cadastre
- [Marstek Venus Surplus Control](https://github.com/prusuino/ha_venus_surplus_control) — runs a Marstek Venus battery from PV surplus, also next to an inverter battery
- [RD30 Digital Interface](https://github.com/prusuino/ha_rd30) — 30 contact inputs of an AK MODUL-BUS RD30 over a serial device server
- [Swiss Webcams](https://github.com/prusuino/ha_swiss_webcams) — the weather cameras of MeteoSwiss and any webcam of your own, with a card for panoramas

## Support

If this integration is useful to you, you can support its development:

<a href="https://www.buymeacoffee.com/prusuino"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="41"></a>
