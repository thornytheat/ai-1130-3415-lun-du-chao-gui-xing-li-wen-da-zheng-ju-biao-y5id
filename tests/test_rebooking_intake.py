import pytest

from ferry_baggage.rebooking.disruption_intake.contracts import StageInputError
from ferry_baggage.rebooking.disruption_intake.service import execute, inspect, schema
from conftest import value_at


def test_disruption_intake_marks_only_suspended_legs(rebook_case):
    data = execute(rebook_case)
    assert value_at(data, "booking_legs.0.disrupted") is True
    assert value_at(data, "booking_legs.1.disrupted") is True
    assert data["disruption_refs"] == ["SUS-1", "SUS-2"]
    recorded = inspect(rebook_case)
    assert recorded["data"] == data
    assert recorded["observations"]["disrupted_positions"] == [1, 2]


def test_intake_preserves_original_chronology(rebook_case):
    data = execute(rebook_case)
    legs = data["booking_legs"]
    assert [row["position"] for row in legs] == [1, 2]
    assert legs[0]["original_sailing"] == "S-100"
    assert legs[1]["arrive_at"] == 320


def test_intake_distinguishes_untouched_legs(rebook_case):
    rebook_case["suspended"] = [{"sailing": "S-100", "notice_ref": "SUS-1"}]
    data = execute(rebook_case)
    assert data["booking_legs"][0]["disrupted"] is True
    assert data["booking_legs"][1]["disrupted"] is False
    assert inspect(rebook_case)["observations"]["untouched_positions"] == [2]


def test_non_positive_party_size_is_a_contract_failure(rebook_case):
    rebook_case["party_size"] = 0
    with pytest.raises(StageInputError) as invalid:
        execute(rebook_case)
    assert invalid.value.stage == "disruption_intake"
    assert invalid.value.fields


def test_missing_field_is_a_contract_failure(rebook_case):
    rebook_case.pop("desk")
    with pytest.raises(StageInputError) as invalid:
        execute(rebook_case)
    assert invalid.value.stage == "disruption_intake"
    assert "desk" in schema()["required"]


def test_reinspection_is_stable_and_hermetic(rebook_case):
    first = inspect(rebook_case)
    reordered = dict(reversed(tuple(rebook_case.items())))
    second = inspect({**reordered, "external_ref": "R-1"})
    assert first == second
    assert len(first["input_sha256"]) == 64
