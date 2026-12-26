# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *
import hashlib
import json
import math
import re


MAX_RESPONSE_LENGTH = 30000
_ALLOWED_SUN_STATUSES = {"normal", "midnight_sun", "polar_night"}


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _validate_coordinates(latitude, longitude):
    if (
        isinstance(latitude, bool)
        or not isinstance(latitude, (int, float))
        or not math.isfinite(latitude)
        or latitude < -90
        or latitude > 90
    ):
        raise gl.vm.UserError("Latitude must be between -90 and 90")

    if (
        isinstance(longitude, bool)
        or not isinstance(longitude, (int, float))
        or not math.isfinite(longitude)
        or longitude < -180
        or longitude > 180
    ):
        raise gl.vm.UserError("Longitude must be between -180 and 180")


def _clean_date(value: str) -> str:
    if not isinstance(value, str):
        raise gl.vm.UserError("Date must be text in YYYY-MM-DD format")

    date_text = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text) is None:
        raise gl.vm.UserError("Use date format YYYY-MM-DD")

    return date_text


def _valid_event_time(value) -> bool:
    return value is None or (
        isinstance(value, str)
        and 0 < len(value) <= 40
        and "T" in value
    )


def _extract_sun_data(
    payload_text: str,
    requested_latitude: float,
    requested_longitude: float,
    requested_date: str,
):
    if (
        not isinstance(payload_text, str)
        or not payload_text.strip()
        or len(payload_text) > MAX_RESPONSE_LENGTH
    ):
        return None

    try:
        payload = json.loads(payload_text)
    except Exception:
        return None

    if not isinstance(payload, dict):
        return None

    if payload.get("date") != requested_date:
        return None

    timezone = payload.get("tzid")
    utc_offset = payload.get("utc_offset")
    latitude = payload.get("lat")
    longitude = payload.get("lng")
    sunrise = payload.get("sunrise")
    sunset = payload.get("sunset")
    solar_noon = payload.get("solar_noon")
    day_length = payload.get("day_length")
    sun_status = payload.get("sun_status")

    if not isinstance(timezone, str) or not timezone:
        return None

    if not isinstance(utc_offset, str) or not utc_offset:
        return None

    if (
        isinstance(latitude, bool)
        or not isinstance(latitude, (int, float))
        or not math.isfinite(latitude)
        or latitude < -90
        or latitude > 90
    ):
        return None

    if (
        isinstance(longitude, bool)
        or not isinstance(longitude, (int, float))
        or not math.isfinite(longitude)
        or longitude < -180
        or longitude > 180
    ):
        return None

    if not _valid_event_time(sunrise):
        return None

    if not _valid_event_time(sunset):
        return None

    if not _valid_event_time(solar_noon):
        return None

    if day_length is not None and (
        isinstance(day_length, bool)
        or not isinstance(day_length, int)
        or day_length < 0
        or day_length > 86400
    ):
        return None

    if sun_status not in _ALLOWED_SUN_STATUSES:
        return None

    return {
        "status": "FOUND",
        "date": requested_date,
        "latitude": latitude,
        "longitude": longitude,
        "timezone": timezone,
        "utc_offset": utc_offset,
        "sunrise": sunrise,
        "sunset": sunset,
        "solar_noon": solar_noon,
        "day_length": day_length,
        "sun_status": sun_status,
    }


class SunriseLedger(gl.Contract):
    record_count: u256
    records: TreeMap[u256, str]

    def __init__(self):
        self.record_count = 0
        self.records = TreeMap()

    @gl.public.write
    def record_sun_times(
        self,
        latitude: str,
        longitude: str,
        date: str,
    ) -> u256:
        try:
            latitude = float(latitude.strip())
            longitude = float(longitude.strip())
        except Exception:
            raise gl.vm.UserError(
                "Latitude and longitude must be decimal numbers"
            )

        _validate_coordinates(latitude, longitude)
        date = _clean_date(date)

        latitude_text = format(float(latitude), ".6f")
        longitude_text = format(float(longitude), ".6f")

        source_url = (
            "https://api.sunrise-sunset.org/v2"
            "?lat="
            + latitude_text
            + "&lng="
            + longitude_text
            + "&date="
            + date
        )

        def evaluate_source() -> str:
            try:
                response = gl.nondet.web.get(source_url)
                response_text = response.body.decode("utf-8")
            except Exception:
                return _json({"status": "SOURCE_UNAVAILABLE"})

            sun_data = _extract_sun_data(
                response_text,
                float(latitude),
                float(longitude),
                date,
            )

            if sun_data is None:
                return _json({"status": "EXTRACTION_UNCLEAR"})

            sun_data["source_sha256"] = hashlib.sha256(
                response_text.encode("utf-8")
            ).hexdigest()

            return _json(sun_data)

        principle = (
            "Inspect the Sunrise-Sunset.org API v2 JSON. Both evaluations must "
            "agree on status and requested date. For FOUND, require agreement "
            "on latitude, longitude, timezone, UTC offset, sunrise, sunset, "
            "solar noon, day length, and sun status. Event times and day length "
            "may be null, especially near polar regions. Do not infer a missing "
            "event or invent solar data."
        )

        consensus_output = gl.eq_principle.prompt_comparative(
            evaluate_source,
            principle=principle,
        )

        try:
            if isinstance(consensus_output, str):
                observed = json.loads(consensus_output)
            elif isinstance(consensus_output, dict):
                observed = consensus_output
            else:
                observed = {"status": "EXTRACTION_UNCLEAR"}
        except Exception:
            observed = {"status": "EXTRACTION_UNCLEAR"}

        status = "UNCLEAR"
        observed_latitude = None
        observed_longitude = None
        timezone = ""
        utc_offset = ""
        sunrise = None
        sunset = None
        solar_noon = None
        day_length = None
        sun_status = ""
        source_sha256 = ""

        if isinstance(observed, dict):
            observed_status = observed.get("status")

            if observed_status == "SOURCE_UNAVAILABLE":
                status = "SOURCE_UNAVAILABLE"

            elif (
                observed_status == "FOUND"
                and observed.get("date") == date
                and isinstance(observed.get("latitude"), (int, float))
                and not isinstance(observed.get("latitude"), bool)
                and math.isfinite(observed.get("latitude"))
                and isinstance(observed.get("longitude"), (int, float))
                and not isinstance(observed.get("longitude"), bool)
                and math.isfinite(observed.get("longitude"))
                and isinstance(observed.get("timezone"), str)
                and isinstance(observed.get("utc_offset"), str)
                and _valid_event_time(observed.get("sunrise"))
                and _valid_event_time(observed.get("sunset"))
                and _valid_event_time(observed.get("solar_noon"))
                and (
                    observed.get("day_length") is None
                    or (
                        isinstance(observed.get("day_length"), int)
                        and not isinstance(observed.get("day_length"), bool)
                        and 0 <= observed.get("day_length") <= 86400
                    )
                )
                and observed.get("sun_status") in _ALLOWED_SUN_STATUSES
            ):
                status = "RECORDED"
                observed_latitude = observed.get("latitude")
                observed_longitude = observed.get("longitude")
                timezone = observed.get("timezone", "")
                utc_offset = observed.get("utc_offset", "")
                sunrise = observed.get("sunrise")
                sunset = observed.get("sunset")
                solar_noon = observed.get("solar_noon")
                day_length = observed.get("day_length")
                sun_status = observed.get("sun_status", "")
                source_sha256 = observed.get("source_sha256", "")

        record_id = self.record_count
        record = {
            "id": int(record_id),
            "status": status,
            "requested_latitude": float(latitude),
            "requested_longitude": float(longitude),
            "requested_date": date,
            "latitude": observed_latitude,
            "longitude": observed_longitude,
            "timezone": timezone,
            "utc_offset": utc_offset,
            "sunrise": sunrise,
            "sunset": sunset,
            "solar_noon": solar_noon,
            "day_length": day_length,
            "sun_status": sun_status,
            "source_name": "Sunrise-Sunset.org API v2",
            "source_url": source_url,
            "source_sha256": source_sha256,
            "notice": (
                "Solar event times are informational estimates for a "
                "sea-level horizon. Local terrain and atmospheric conditions "
                "may affect observed sunrise and sunset. Credit "
                "Sunrise-Sunset.org when presenting this data."
            ),
        }

        self.records[record_id] = _json(record)
        self.record_count += 1
        return record_id

    @gl.public.view
    def get_record(self, record_id: u256) -> str:
        return self.records.get(record_id, "")

    @gl.public.view
    def get_record_count(self) -> u256:
        return self.record_count
