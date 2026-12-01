from ferry_baggage.rebooking.capacity_gate.service import execute, inspect
from conftest import drive_rebooking


def _through(rebook_case):
    return drive_rebooking(rebook_case, "connection_check")


def test_insufficient_capacity_sailing_is_denied_even_alongside_a_valid_one(rebook_case):
    document = _through(rebook_case)
    data = execute(document)
    second = next(row for row in data["capacity_rows"] if row["position"] == 2)
    statuses = {item["sailing"]: item["status"] for item in second["capacity_checks"]}
    assert statuses["S-220"] == "capacity-denied"
    assert statuses["S-230"] == "capacity-ok"
    assert second["denied_sailings"] == ["S-220"]
    assert second["recommended_sailing"] == "S-230"


def test_recommendation_is_the_earliest_sailing_with_enough_seats(rebook_case):
    document = _through(rebook_case)
    data = execute(document)
    first = next(row for row in data["capacity_rows"] if row["position"] == 1)
    assert first["recommended_sailing"] == "S-130"


def test_when_every_sailing_is_short_the_leg_has_no_recommendation(rebook_case):
    rebook_case["party_size"] = 8
    document = _through(rebook_case)
    data = execute(document)
    observations = inspect(document)["observations"]
    assert sorted(observations["legs_without_capacity"]) == [1, 2]
    assert all(row["recommended_sailing"] is None for row in data["capacity_rows"])


def test_party_size_boundary_seats_equal_party_is_allowed(rebook_case):
    # S-230 有 4 个名额；4 人整团恰好放行为边界。
    rebook_case["party_size"] = 4
    document = _through(rebook_case)
    data = execute(document)
    second = next(row for row in data["capacity_rows"] if row["position"] == 2)
    assert second["recommended_sailing"] == "S-230"
    assert inspect(document)["observations"]["party_size"] == 4
