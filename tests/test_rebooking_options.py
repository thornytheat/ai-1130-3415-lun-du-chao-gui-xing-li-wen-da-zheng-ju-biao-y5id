from ferry_baggage.rebooking.sailing_options.service import execute, inspect
from conftest import drive_rebooking


def _options(rebook_case):
    document = drive_rebooking(rebook_case, "sailing_options")
    return document, execute(document)


def row_for(data, position):
    return next(row for row in data["option_rows"] if row["position"] == position)


def test_fastest_sailing_with_unconfirmed_quota_is_kept_out(rebook_case):
    _, data = _options(rebook_case)
    first = row_for(data, 1)
    excluded = {item["sailing"]: item["reason"] for item in first["excluded"]}
    assert excluded["S-110"] == "quota-unconfirmed"
    assert "S-110" not in [o["sailing"] for o in first["open_options"]]


def test_sailing_at_or_past_cutoff_is_refused_even_with_confirmed_notice(rebook_case):
    _, data = _options(rebook_case)
    first = row_for(data, 1)
    excluded = {item["sailing"]: item["reason"] for item in first["excluded"]}
    # S-120 截载 95，受理时刻 100，已截载；通告确认也不能放行。
    assert excluded["S-120"] == "loading-closed"


def test_open_options_are_ordered_earliest_first(rebook_case):
    document, data = _options(rebook_case)
    first = row_for(data, 1)
    assert [o["sailing"] for o in first["open_options"]] == ["S-130"]
    assert first["open_options"][0]["notice_ref"] == "CN-130"
    assert inspect(document)["data"] == data


def test_a_pending_top_revision_supersedes_a_confirmed_older_notice(rebook_case):
    rebook_case["capacity_notices"].append(
        {"ref": "CN-130b", "sailing": "S-130", "rev": 2, "status": "pending"}
    )
    _, data = _options(rebook_case)
    first = row_for(data, 1)
    assert not first["open_options"]
    assert any(
        item["sailing"] == "S-130" and item["reason"] == "quota-unconfirmed"
        for item in first["excluded"]
    )


def test_non_disrupted_legs_are_not_reoffered(rebook_case):
    rebook_case["suspended"] = [{"sailing": "S-100", "notice_ref": "SUS-1"}]
    _, data = _options(rebook_case)
    second = row_for(data, 2)
    assert second["open_options"] == [] and second["excluded"] == []


def test_receipt_observations_audit_each_exclusion(rebook_case):
    document, _ = _options(rebook_case)
    observed = inspect(document)["observations"]
    assert "S-110" in observed["unconfirmed_quota_sailings"]
    assert "S-120" in observed["closed_cutoff_sailings"]
