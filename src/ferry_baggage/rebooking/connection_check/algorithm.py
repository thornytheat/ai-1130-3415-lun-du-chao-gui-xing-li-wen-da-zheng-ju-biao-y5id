from .contracts import ConnectionCheck


def calculate(request: ConnectionCheck) -> dict:
    legs = {row["position"]: row for row in request.booking_legs}
    rows = []
    for row in request.option_rows:
        position = row["position"]
        previous = legs.get(position - 1)
        prior_arrival = previous["arrive_at"] if previous is not None else None
        reachable, broken = [], []
        for option in row["open_options"]:
            if prior_arrival is not None and option["depart_at"] < prior_arrival:
                broken.append(
                    {
                        "sailing": option["sailing"],
                        "depart_at": option["depart_at"],
                        "prior_arrive_at": prior_arrival,
                        "reason": "departs-before-prior-arrival",
                    }
                )
            else:
                reachable.append(option)
        rows.append(
            {
                "position": position,
                "leg": row["leg"],
                "prior_arrive_at": prior_arrival,
                "connectable_options": reachable,
                "broken_connections": broken,
            }
        )
    return {"connection_rows": rows}


def make_connection_check_receipt(request: ConnectionCheck, output: dict) -> dict:
    if not (len(output["connection_rows"]) == len(request.option_rows)):
        raise ValueError("connection_check 结果无法与业务输入对账")
    return {
        "checked_legs": len(output["connection_rows"]),
        "connectable_sailings": [
            option["sailing"]
            for row in output["connection_rows"]
            for option in row["connectable_options"]
        ],
        "broken_connection_sailings": [
            item["sailing"]
            for row in output["connection_rows"]
            for item in row["broken_connections"]
        ],
        "legs_without_connections": [
            row["position"]
            for row in output["connection_rows"]
            if not row["connectable_options"]
        ],
        "first_leg_unconstrained": output["connection_rows"][0][
            "prior_arrive_at"
        ]
        is None,
    }
