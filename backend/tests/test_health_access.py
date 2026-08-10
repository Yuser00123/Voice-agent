import pytest

from health_access import classify_symptoms, find_nearest_facilities


def test_classify_symptoms_red_flag() -> None:
    result = classify_symptoms("I have chest pain and difficulty breathing")
    assert result["triage_level"] == "red"
    assert "urgent" in result["recommendation"].lower()
    assert result["snapshot_date"] == "2026-08-10"


def test_classify_symptoms_yellow_flag() -> None:
    result = classify_symptoms("I have a fever and sore throat")
    assert result["triage_level"] == "yellow"
    assert "clinic" in result["recommendation"].lower()


def test_classify_symptoms_green_flag() -> None:
    result = classify_symptoms("I feel a little tired and have an itchy nose")
    assert result["triage_level"] == "green"
    assert "self-care" in result["recommendation"].lower()


def test_find_nearest_facilities_local_city_lookup() -> None:
    result = find_nearest_facilities("Mumbai")
    assert result["data_source"] in {"local city coordinate lookup", "OpenCage Geocoding API"}
    assert result["snapshot_date"] == "2026-08-10"
    assert len(result["facilities"]) >= 1
    assert result["facilities"][0]["city"].lower() == "mumbai"


def test_find_nearest_facilities_invalid_location() -> None:
    with pytest.raises(ValueError):
        find_nearest_facilities("")
