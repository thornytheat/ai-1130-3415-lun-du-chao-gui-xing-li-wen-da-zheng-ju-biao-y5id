from collections import defaultdict

from .contracts import SailingOptions


def authority(notices):
    """返回每班船的最高版次容量通告；无通告时返回 None。"""
    grouped = defaultdict(list)
    for notice in notices:
        grouped[notice["sailing"]].append(notice)
    return {
        sailing: max(rows, key=lambda row: row["rev"])
        for sailing, rows in grouped.items()
    }


def calculate(request: SailingOptions) -> dict:
    now_minute = request.case["now_minute"]
    top_notice = authority(request.capacity_notices)
    rows = []
    for leg in request.booking_legs:
        position = leg["position"]
        candidates = [
            row
            for row in request.sailing_options
            if row["leg_position"] == position
        ]
        if not leg["disrupted"]:
            rows.append(
                {
                    "position": position,
                    "leg": leg["leg"],
                    "open_options": [],
                    "excluded": [],
                }
            )
            continue
        open_options, excluded = [], []
        for candidate in sorted(
            candidates, key=lambda row: (row["depart_at"], row["sailing"])
        ):
            notice = top_notice.get(candidate["sailing"])
            if now_minute >= candidate["cutoff_at"]:
                reason = "loading-closed"
            elif notice is None:
                reason = "quota-unconfirmed"
            elif notice["status"] != "confirmed":
                reason = "quota-unconfirmed"
            else:
                open_options.append(
                    {
                        "sailing": candidate["sailing"],
                        "depart_at": candidate["depart_at"],
                        "cutoff_at": candidate["cutoff_at"],
                        "notice_ref": notice["ref"],
                        "notice_rev": notice["rev"],
                        "seats": notice["seats"],
                    }
                )
                continue
            excluded.append(
                {
                    "sailing": candidate["sailing"],
                    "depart_at": candidate["depart_at"],
                    "reason": reason,
                    "notice_ref": notice["ref"] if notice is not None else None,
                }
            )
        rows.append(
            {
                "position": position,
                "leg": leg["leg"],
                "open_options": open_options,
                "excluded": excluded,
            }
        )
    return {"option_rows": rows}


def make_sailing_options_receipt(request: SailingOptions, output: dict) -> dict:
    if not (len(output["option_rows"]) == len(request.booking_legs)):
        raise ValueError("sailing_options 结果无法与业务输入对账")
    return {
        "reviewed_legs": len(output["option_rows"]),
        "open_option_sailings": [
            option["sailing"]
            for row in output["option_rows"]
            for option in row["open_options"]
        ],
        "closed_cutoff_sailings": [
            item["sailing"]
            for row in output["option_rows"]
            for item in row["excluded"]
            if item["reason"] == "loading-closed"
        ],
        "unconfirmed_quota_sailings": [
            item["sailing"]
            for row in output["option_rows"]
            for item in row["excluded"]
            if item["reason"] == "quota-unconfirmed"
        ],
        "earliest_open_per_leg": [
            row["open_options"][0]["sailing"] if row["open_options"] else None
            for row in output["option_rows"]
        ],
    }
