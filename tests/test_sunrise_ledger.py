import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest


class _Decorators:
    @staticmethod
    def write(function):
        return function

    @staticmethod
    def view(function):
        return function


class _UserError(Exception):
    pass


_fake_genlayer = types.ModuleType("genlayer")
_fake_genlayer.gl = types.SimpleNamespace(
    Contract=object,
    public=_Decorators(),
    vm=types.SimpleNamespace(UserError=_UserError),
)
_fake_genlayer.u256 = int
_fake_genlayer.TreeMap = dict

_previous_genlayer = sys.modules.get("genlayer")
sys.modules["genlayer"] = _fake_genlayer

try:
    _contract_path = (
        Path(__file__).resolve().parents[1]
        / "contracts"
        / "sunrise_ledger.py"
    )
    _spec = importlib.util.spec_from_file_location(
        "sunrise_ledger_under_test",
        _contract_path,
    )
    _contract = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_contract)
finally:
    if _previous_genlayer is None:
        sys.modules.pop("genlayer", None)
    else:
        sys.modules["genlayer"] = _previous_genlayer


def _sample_response(**overrides):
    payload = {
        "date": "2026-10-29",
        "tzid": "Europe/Madrid",
        "utc_offset": "+01:00",
        "lat": 36.72016,
        "lng": -4.42034,
        "sunrise": "2026-10-29T07:38:12+01:00",
        "sunset": "2026-10-29T18:24:01+01:00",
        "solar_noon": "2026-10-29T13:01:21+01:00",
        "day_length": 38749,
        "sun_status": "normal",
    }
    payload.update(overrides)
    return json.dumps(payload)


def test_coordinate_boundaries_are_valid():
    _contract._validate_coordinates(90, 180)
    _contract._validate_coordinates(-90, -180)


def test_invalid_coordinates_raise_user_error():
    invalid_coordinates = (
        (91, 0),
        (0, 181),
        (float("nan"), 0),
        (0, float("inf")),
    )

    for latitude, longitude in invalid_coordinates:
        with pytest.raises(_UserError):
            _contract._validate_coordinates(latitude, longitude)


def test_clean_date_accepts_iso_date_and_trims_spaces():
    assert _contract._clean_date(" 2026-10-29 ") == "2026-10-29"


def test_clean_date_rejects_wrong_formats():
    for value in ("2026/10/29", "29-10-2026", "2026-1-1"):
        with pytest.raises(_UserError):
            _contract._clean_date(value)


def test_event_time_allows_null_and_iso_timestamp():
    assert _contract._valid_event_time(None)
    assert _contract._valid_event_time(
        "2026-10-29T07:38:12+01:00"
    )


def test_event_time_rejects_invalid_values():
    assert not _contract._valid_event_time(123)
    assert not _contract._valid_event_time("morning")


def test_extract_sun_data_accepts_valid_response():
    result = _contract._extract_sun_data(
        _sample_response(),
        36.72016,
        -4.42034,
        "2026-10-29",
    )

    assert result["status"] == "FOUND"
    assert result["sunrise"] == "2026-10-29T07:38:12+01:00"
    assert result["day_length"] == 38749


def test_extract_sun_data_allows_polar_null_events():
    result = _contract._extract_sun_data(
        _sample_response(
            sunrise=None,
            sunset=None,
            solar_noon=None,
            day_length=0,
            sun_status="polar_night",
        ),
        80,
        0,
        "2026-10-29",
    )

    assert result["status"] == "FOUND"
    assert result["sunrise"] is None
    assert result["day_length"] == 0


def test_extract_sun_data_rejects_wrong_date_bad_coordinates_and_status():
    assert _contract._extract_sun_data(
        _sample_response(date="2026-10-30"),
        36.72016,
        -4.42034,
        "2026-10-29",
    ) is None

    assert _contract._extract_sun_data(
        _sample_response(lat=91),
        36.72016,
        -4.42034,
        "2026-10-29",
    ) is None

    assert _contract._extract_sun_data(
        _sample_response(sun_status="unknown"),
        36.72016,
        -4.42034,
        "2026-10-29",
    ) is None


def test_extract_sun_data_rejects_bad_json_shape_and_oversized_response():
    assert _contract._extract_sun_data(
        "{bad",
        0,
        0,
        "2026-10-29",
    ) is None

    assert _contract._extract_sun_data(
        "[]",
        0,
        0,
        "2026-10-29",
    ) is None

    assert _contract._extract_sun_data(
        "x" * 30001,
        0,
        0,
        "2026-10-29",
    ) is None
