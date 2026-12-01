from collections import defaultdict

from .contracts import GateCheck
from ..receipt import verify


def _authority(notices):
    grouped = defaultdict(list)
    for notice in notices:
        grouped[notice["sailing"]].append(notice)
    return {
        sailing: max(rows, key=lambda row: row["rev"])
        for sailing, rows in grouped.items()
    }


def evaluate_slip(slip, *, notices, options, suspended, party_size, gate_minute):
    sailing = slip["boarding_sailing"]
    if not slip["rebooked"] or sailing is None:
        return "not-rebooked", None
    if sailing in suspended:
        return "sailing-suspended", None
    option = options.get(sailing)
    if option is None:
        return "sailing-withdrawn", None
    if gate_minute >= option["cutoff_at"]:
        return "loading-closed", None
    if slip["notice_ref"] is None:
        return "evidence-withdrawn", None
    current = notices.get(sailing)
    if current is None:
        return "evidence-withdrawn", None
    if current["ref"] != slip["notice_ref"] or current["rev"] != slip["notice_rev"]:
        return "notice-superseded", current
    if current["status"] != "confirmed":
        return "quota-unconfirmed", current
    if current["seats"] < party_size:
        return "capacity-denied", current
    return "boardable", current


def calculate(request: GateCheck) -> dict:
    receipt_integrity = verify(request.receipt)
    notices = _authority(request.capacity_notices)
    options = {row["sailing"]: row for row in request.sailing_options}
    suspended = {row["sailing"] for row in request.suspended}
    slips = request.receipt["result"]["rebooking_slips"]
    legs = []
    for slip in slips:
        status, current = evaluate_slip(
            slip,
            notices=notices,
            options=options,
            suspended=suspended,
            party_size=request.party_size,
            gate_minute=request.gate_minute,
        )
        legs.append(
            {
                "position": slip["position"],
                "leg": slip["leg"],
                "boarding_sailing": slip["boarding_sailing"],
                "status": status,
                "cited_ref": slip["notice_ref"],
                "cited_rev": slip["notice_rev"],
                "current_ref": current["ref"] if current is not None else None,
                "current_rev": current["rev"] if current is not None else None,
            }
        )
    voided = [
        row["position"]
        for row in legs
        if row["status"]
        in ("notice-superseded", "evidence-withdrawn", "quota-unconfirmed")
    ]
    boardable = [row["position"] for row in legs if row["status"] == "boardable"]
    decision = "board" if receipt_integrity["valid"] and len(boardable) == len(legs) else "deny"
    return {
        "gate_decision": decision,
        "gate_minute": request.gate_minute,
        "receipt_integrity": receipt_integrity,
        "leg_checks": legs,
        "voided_legs": voided,
        "boardable_legs": boardable,
    }


def make_gate_receipt(request: GateCheck, output: dict) -> dict:
    if not (len(output["leg_checks"]) == len(
        request.receipt["result"]["rebooking_slips"]
    )):
        raise ValueError("gate_check 结果无法与回单对账")
    return {
        "checked_legs": len(output["leg_checks"]),
        "boardable_legs": output["boardable_legs"],
        "voided_legs": output["voided_legs"],
        "blocking_statuses": sorted(
            {
                row["status"]
                for row in output["leg_checks"]
                if row["status"] != "boardable"
            }
        ),
        "receipt_seal_valid": output["receipt_integrity"]["valid"],
        "gate_decision": output["gate_decision"],
    }
