from .contracts import CapacityGate


def calculate(request: CapacityGate) -> dict:
    party_size = request.case["party_size"]
    disrupted = {row["position"]: row["disrupted"] for row in request.booking_legs}
    rows = []
    for row in request.connection_rows:
        position = row["position"]
        checks, recommendation = [], None
        for option in row["connectable_options"]:
            enough = option["seats"] >= party_size
            checks.append(
                {
                    "sailing": option["sailing"],
                    "depart_at": option["depart_at"],
                    "notice_ref": option["notice_ref"],
                    "notice_rev": option["notice_rev"],
                    "seats": option["seats"],
                    "party_size": party_size,
                    "status": "capacity-ok" if enough else "capacity-denied",
                }
            )
            if recommendation is None and enough:
                recommendation = option["sailing"]
        rows.append(
            {
                "position": position,
                "leg": row["leg"],
                "disrupted": disrupted[position],
                "capacity_checks": checks,
                "denied_sailings": [
                    item["sailing"] for item in checks if item["status"] == "capacity-denied"
                ],
                "recommended_sailing": recommendation,
            }
        )
    return {"capacity_rows": rows}


def make_capacity_gate_receipt(request: CapacityGate, output: dict) -> dict:
    if not (len(output["capacity_rows"]) == len(request.connection_rows)):
        raise ValueError("capacity_gate 结果无法与业务输入对账")
    return {
        "gated_legs": len(output["capacity_rows"]),
        "denied_sailings": [
            sailing
            for row in output["capacity_rows"]
            for sailing in row["denied_sailings"]
        ],
        "recommended_sailings": [
            row["recommended_sailing"] for row in output["capacity_rows"]
        ],
        "legs_without_capacity": [
            row["position"]
            for row in output["capacity_rows"]
            if row["recommended_sailing"] is None and row["disrupted"]
        ],
        "party_size": request.case["party_size"],
        "checked_sailing_count": sum(
            len(row["capacity_checks"]) for row in output["capacity_rows"]
        ),
    }
