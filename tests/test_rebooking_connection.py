from ferry_baggage.rebooking.connection_check.service import execute, inspect
from conftest import drive_rebooking


def _connectable(rebook_case):
    document = drive_rebooking(rebook_case, "connection_check")
    return document, execute(document)


def test_transfer_before_prior_arrival_is_not_a_connection(rebook_case):
    document, data = _connectable(rebook_case)
    second = next(row for row in data["connection_rows"] if row["position"] == 2)
    assert [item["sailing"] for item in second["broken_connections"]] == ["S-210"]
    assert second["broken_connections"][0]["prior_arrive_at"] == 200
    assert "S-210" not in [o["sailing"] for o in second["connectable_options"]]


def test_first_leg_has_no_prior_arrival_constraint(rebook_case):
    _, data = _connectable(rebook_case)
    first = data["connection_rows"][0]
    assert first["prior_arrive_at"] is None
    assert [o["sailing"] for o in first["connectable_options"]] == ["S-130"]


def test_departure_equal_to_prior_arrival_is_connectable(rebook_case):
    # 边界：替换班开船时刻与上一段抵港时刻相等，仍算可联程。
    # S-210 原开船 190 早于抵港 200；改为 200 后恰好衔接。
    s210 = next(
        row for row in rebook_case["sailing_options"] if row["sailing"] == "S-210"
    )
    s210["depart_at"] = 200
    s210["cutoff_at"] = 170
    document, data = _connectable(rebook_case)
    second = next(row for row in data["connection_rows"] if row["position"] == 2)
    assert "S-210" in [o["sailing"] for o in second["connectable_options"]]
    assert inspect(document)["data"] == data


def test_observations_list_legs_without_connections(rebook_case):
    rebook_case["sailing_options"] = [
        row for row in rebook_case["sailing_options"] if row["sailing"] != "S-230"
    ]
    document, data = _connectable(rebook_case)
    observed = inspect(document)
    assert observed["observations"]["legs_without_connections"] == []
    second = next(row for row in data["connection_rows"] if row["position"] == 2)
    assert [o["sailing"] for o in second["connectable_options"]] == ["S-220"]
