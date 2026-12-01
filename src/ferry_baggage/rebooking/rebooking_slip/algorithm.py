from .contracts import RebookingSlip


def calculate(request: RebookingSlip) -> dict:
    legs = {row["position"]: row for row in request.booking_legs}
    slips, matrix, unresolved = [], [], []
    for row in request.capacity_rows:
        position = row["position"]
        original = legs[position]
        checks = {item["sailing"]: item for item in row["capacity_checks"]}
        matrix.append(
            {
                "position": position,
                "leg": row["leg"],
                "disrupted": row["disrupted"],
                "denied_sailings": row["denied_sailings"],
                "recommended_sailing": row["recommended_sailing"],
            }
        )
        if not row["disrupted"]:
            slips.append(
                {
                    "position": position,
                    "leg": row["leg"],
                    "original_sailing": original["original_sailing"],
                    "boarding_sailing": original["original_sailing"],
                    "rebooked": False,
                    "notice_ref": None,
                    "notice_rev": None,
                    "depart_at": original["depart_at"],
                }
            )
            continue
        if row["recommended_sailing"] is None:
            unresolved.append(position)
            slips.append(
                {
                    "position": position,
                    "leg": row["leg"],
                    "original_sailing": original["original_sailing"],
                    "boarding_sailing": None,
                    "rebooked": False,
                    "notice_ref": None,
                    "notice_rev": None,
                    "depart_at": None,
                }
            )
            continue
        chosen = checks[row["recommended_sailing"]]
        slips.append(
            {
                "position": position,
                "leg": row["leg"],
                "original_sailing": original["original_sailing"],
                "boarding_sailing": chosen["sailing"],
                "rebooked": True,
                "notice_ref": chosen["notice_ref"],
                "notice_rev": chosen["notice_rev"],
                "depart_at": chosen["depart_at"],
            }
        )
    valid = bool(matrix) and not unresolved
    return {
        "decision": "rebook-issued" if valid else "refer-transfer",
        "reason": "every-disrupted-leg-rebooked"
        if valid
        else "no-boardable-sailing",
        "rebooking_slips": slips,
        "handoff": {
            "desk": request.case["desk"],
            "issued_at_minute": request.case["now_minute"],
            "party_size": request.case["party_size"],
            "matrix": matrix,
            "review_legs": unresolved,
        },
    }


def make_rebooking_slip_receipt(request: RebookingSlip, output: dict) -> dict:
    if not (len(output["rebooking_slips"]) == len(request.capacity_rows)):
        raise ValueError("rebooking_slip 结果无法与业务输入对账")
    return {
        "slip_legs": len(output["rebooking_slips"]),
        "rebooked_legs": [
            row["position"] for row in output["rebooking_slips"] if row["rebooked"]
        ],
        "cited_notices": sorted(
            row["notice_ref"]
            for row in output["rebooking_slips"]
            if row["notice_ref"] is not None
        ),
        "manual_review_legs": output["handoff"]["review_legs"],
        "agent_counter": request.case["desk"],
        "party_size": request.case["party_size"],
    }
