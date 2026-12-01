from ferry_baggage.rebooking.gate.service import execute, inspect
from ferry_baggage.rebooking.gate.contracts import GateInputError
import pytest


def _statuses(payload):
    return {row["position"]: row["status"] for row in execute(payload)["leg_checks"]}


def test_gate_boards_every_leg_against_current_notices(gate_payload):
    out = execute(gate_payload)
    assert out["gate_decision"] == "board"
    assert out["boardable_legs"] == [1, 2]
    assert out["voided_legs"] == []
    assert out["receipt_integrity"]["valid"] is True


def test_rule_update_that_supersedes_cited_notice_voids_the_slip(gate_payload):
    # 同编号通告升版（rev 2）：旧回单失去依据，闸口作废。
    gate_payload["capacity_notices"][0] = {
        "ref": "CN-130",
        "sailing": "S-130",
        "rev": 2,
        "status": "confirmed",
        "seats": 6,
    }
    out = execute(gate_payload)
    statuses = _statuses(gate_payload)
    assert statuses[1] == "notice-superseded"
    assert out["voided_legs"] == [1]
    assert out["gate_decision"] == "deny"


def test_replacement_notice_with_new_ref_also_voids_the_leg(gate_payload):
    gate_payload["capacity_notices"][0] = {
        "ref": "CN-130R",
        "sailing": "S-130",
        "rev": 1,
        "status": "confirmed",
        "seats": 6,
    }
    statuses = _statuses(gate_payload)
    assert statuses[1] == "notice-superseded"


def test_withdrawn_evidence_is_detected(gate_payload):
    gate_payload["capacity_notices"] = [
        n for n in gate_payload["capacity_notices"] if n["sailing"] != "S-130"
    ]
    assert _statuses(gate_payload)[1] == "evidence-withdrawn"


def test_capacity_shrink_below_party_size_denies_boarding(gate_payload):
    # 同编号同版次名额下调至 1，少于 3 人：依据未变但当下容量不足。
    gate_payload["capacity_notices"][3] = {
        "ref": "CN-230",
        "sailing": "S-230",
        "rev": 1,
        "status": "confirmed",
        "seats": 1,
    }
    out = execute(gate_payload)
    statuses = _statuses(gate_payload)
    assert statuses[2] == "capacity-denied"
    assert out["gate_decision"] == "deny"


def test_pending_current_notice_is_treated_as_unconfirmed(gate_payload):
    # 同编号同版次被撤回为待确认：依据虽未换版，但当下名额不可核验。
    gate_payload["capacity_notices"][3] = {
        "ref": "CN-230",
        "sailing": "S-230",
        "rev": 1,
        "status": "pending",
    }
    assert _statuses(gate_payload)[2] == "quota-unconfirmed"


def test_sailing_suspended_after_issuance_blocks_the_gate(gate_payload):
    gate_payload["suspended"].append({"sailing": "S-130", "notice_ref": "SUS-9"})
    assert _statuses(gate_payload)[1] == "sailing-suspended"


def test_sailing_withdrawn_from_today_board_is_detected(gate_payload):
    gate_payload["sailing_options"] = [
        row for row in gate_payload["sailing_options"] if row["sailing"] != "S-130"
    ]
    assert _statuses(gate_payload)[1] == "sailing-withdrawn"


def test_arriving_after_cutoff_closes_loading(gate_payload):
    gate_payload["gate_minute"] = 260
    assert _statuses(gate_payload)[2] == "loading-closed"
    assert execute(gate_payload)["gate_decision"] == "deny"


def test_boundary_gate_minute_equal_to_cutoff_is_closed(gate_payload):
    # S-130 截载 140；闸口时刻取到 140 即视为已截载。
    gate_payload["gate_minute"] = 140
    assert _statuses(gate_payload)[1] == "loading-closed"


def test_tampered_receipt_is_rejected(gate_payload):
    gate_payload["receipt"]["result"]["rebooking_slips"][0]["boarding_sailing"] = "S-999"
    out = execute(gate_payload)
    assert out["receipt_integrity"]["valid"] is False
    assert out["gate_decision"] == "deny"


def test_gate_requires_a_rebooking_receipt(gate_payload):
    gate_payload["receipt"] = {"result": {"matrix": []}}
    with pytest.raises(GateInputError):
        execute(gate_payload)


def test_gate_observations_audit_the_decision(gate_payload):
    observed = inspect(gate_payload)
    assert observed["observations"]["gate_decision"] == "board"
    assert observed["observations"]["checked_legs"] == 2
