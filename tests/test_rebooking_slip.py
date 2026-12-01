import pytest

from ferry_baggage.rebooking.rebooking_slip.service import execute
from ferry_baggage.rebooking.workflow import run
from conftest import drive_rebooking


def _full(rebook_case):
    return run(rebook_case)


def test_slip_is_issued_per_leg_with_cited_capacity_notice(rebook_case):
    receipt = _full(rebook_case)
    result = receipt["result"]
    assert result["decision"] == "rebook-issued"
    slips = result["rebooking_slips"]
    assert [(s["position"], s["boarding_sailing"]) for s in slips] == [
        (1, "S-130"),
        (2, "S-230"),
    ]
    assert slips[1]["notice_ref"] == "CN-230" and slips[1]["notice_rev"] == 1
    assert result["handoff"]["review_legs"] == []


def test_unboardable_leg_keeps_matrix_and_refers_to_transfer_desk(rebook_case):
    rebook_case["party_size"] = 9
    receipt = _full(rebook_case)
    result = receipt["result"]
    assert result["decision"] == "refer-transfer"
    assert result["reason"] == "no-boardable-sailing"
    assert result["handoff"]["review_legs"] == [1, 2]
    assert result["handoff"]["desk"] == "north-pier"
    unresolved = next(s for s in result["rebooking_slips"] if s["position"] == 1)
    assert unresolved["boarding_sailing"] is None and unresolved["rebooked"] is False


def test_non_disrupted_leg_keeps_original_sailing_without_rebooking(rebook_case):
    rebook_case["suspended"] = [{"sailing": "S-100", "notice_ref": "SUS-1"}]
    receipt = _full(rebook_case)
    slips = receipt["result"]["rebooking_slips"]
    second = next(s for s in slips if s["position"] == 2)
    assert second["rebooked"] is False
    assert second["boarding_sailing"] == "S-200"
    assert second["notice_ref"] is None


def test_slip_observations_audit_cited_notices(rebook_case):
    receipt = _full(rebook_case)
    stage = next(
        s for s in receipt["stages"] if s["stage"] == "rebooking_slip"
    )
    assert stage["observations"]["cited_notices"] == ["CN-130", "CN-230"]
    assert stage["observations"]["rebooked_legs"] == [1, 2]


def test_slip_contract_rejects_unknown_recommendation(rebook_case):
    from ferry_baggage.rebooking.rebooking_slip.contracts import StageInputError

    document = drive_rebooking(rebook_case, "capacity_gate")
    document["capacity_rows"][0]["recommended_sailing"] = "GHOST"
    with pytest.raises(StageInputError):
        execute(document)
