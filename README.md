# SunriseLedger

SunriseLedger is a GenLayer Intelligent Contract that records sunrise and sunset data for a location and date using the Sunrise-Sunset.org API v2.

The caller provides latitude, longitude, and a date. The contract stores the returned local sunrise, sunset, solar noon, day length, timezone, sun status, source URL, and response SHA-256.

## How it works

1. Call `record_sun_times(latitude, longitude, date)`.
2. The contract queries Sunrise-Sunset.org API v2.
3. The response is checked for the requested date and expected data types.
4. Consensus compares the solar data before the record is stored.
5. The call returns the record ID.

Latitude and longitude are passed as decimal strings, for example `36.720160` and `-4.420340`. The date format is `YYYY-MM-DD`.

## Possible record statuses

- `RECORDED`: Solar data was returned and stored.
- `SOURCE_UNAVAILABLE`: The API could not be reached.
- `UNCLEAR`: The response could not be reliably interpreted.

Sunrise and sunset events can be null in polar regions. The contract preserves null values instead of inferring missing events.

## Contract interface

### `record_sun_times(latitude, longitude, date)`

Looks up and stores solar data.

Example inputs:

    latitude: 36.720160
    longitude: -4.420340
    date: 2026-10-29

### `get_record(record_id)`

Returns a stored record as a JSON string.

### `get_record_count()`

Returns the number of stored records.

## Data source and attribution

Sunrise-Sunset.org API v2:

`https://api.sunrise-sunset.org/v2`

The API is free for reasonable usage and does not require an API key. Attribution is required. Credit [Sunrise-Sunset.org](https://sunrise-sunset.org/) when presenting this data.

Times are returned in the location's timezone. They are informational estimates for a sea-level horizon. Local terrain and atmospheric conditions may affect observed sunrise and sunset.

## Deployment and live test

- Contract: [`0x15813d25D7e55Bb38ac4B2eBC75cD477D22EFcc6`](https://explorer-studio.genlayer.com/address/0x15813d25D7e55Bb38ac4B2eBC75cD477D22EFcc6)
- Deployment transaction: [`0xfcd6ebe60d6a2338e1f635c9a33768bad9dbd373fd912d7200d8067a5a4f222e`](https://explorer-studio.genlayer.com/tx/0xfcd6ebe60d6a2338e1f635c9a33768bad9dbd373fd912d7200d8067a5a4f222e)
- Live record transaction: [`0x9dd04cb42831bc3df9fd6fe187f8485505794f7d8cb49283184f360834307def`](https://explorer-studio.genlayer.com/tx/0x9dd04cb42831bc3df9fd6fe187f8485505794f7d8cb49283184f360834307def)

The live test recorded location coordinates `36.72016, -4.42034` for `2026-10-29` as record ID `0`. The API returned sunrise `07:38:12`, sunset `18:24:01`, solar noon `13:01:21`, timezone `Europe/Madrid`, and day length `38,749` seconds. The response SHA-256 was `b2deb5ed8481bf3c33a3837885b667c32ee6e0cbfef8779b33ef4196581bce8c`.

## Run local tests

    python -m pip install -r requirements-dev.txt
    python -m pytest -q

## Disclaimer

SunriseLedger is an informational demo. Solar event times are estimates for a sea-level horizon and may differ from what an observer sees due to terrain or local atmospheric conditions.
