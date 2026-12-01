from .contracts import DisruptionIntake


def calculate(request: DisruptionIntake) -> dict:
    suspended_sailings = {row["sailing"] for row in request.suspended}
    legs = []
    for row in request.booking:
        legs.append(
            {
                "position": row["position"],
                "leg": row["leg"],
                "original_sailing": row["sailing"],
                "depart_at": row["depart_at"],
                "arrive_at": row["arrive_at"],
                "disrupted": row["sailing"] in suspended_sailings,
            }
        )
    return {
        "case": {
            "party_size": request.party_size,
            "now_minute": request.now_minute,
            "desk": request.desk,
        },
        "booking_legs": legs,
        "disruption_refs": sorted(row["notice_ref"] for row in request.suspended),
    }


def make_disruption_intake_receipt(
    request: DisruptionIntake, output: dict
) -> dict:
    if not (len(output["booking_legs"]) == len(request.booking)):
        raise ValueError("disruption_intake 结果无法与业务输入对账")
    disrupted = [row["position"] for row in output["booking_legs"] if row["disrupted"]]
    return {
        "logged_legs": len(output["booking_legs"]),
        "disrupted_positions": disrupted,
        "untouched_positions": [
            row["position"] for row in output["booking_legs"] if not row["disrupted"]
        ],
        "suspension_notices": output["disruption_refs"],
        "party_size": output["case"]["party_size"],
        "accepted_at_minute": output["case"]["now_minute"],
    }
