from .workflow import run


def compare(original: dict, amendment: dict) -> dict:
    baseline, revised = run(original), run(amendment)
    entries = []
    for prior, update in zip(baseline["stages"], revised["stages"], strict=True):
        if prior["output_sha256"] != update["output_sha256"]:
            entries.append(
                {
                    "stage": prior["stage"],
                    "before": prior["data"],
                    "after": update["data"],
                }
            )
    before, after = baseline["result"], revised["result"]
    return dict(
        before=before,
        after=after,
        changes=entries,
        first_changed_stage=entries[0]["stage"] if entries else None,
        decisions_differ=before["decision"] != after["decision"],
        action=business_action(before, after),
    )


def business_action(before, after):
    old_legs = {item["position"]: item for item in before["handoff"]["matrix"]}
    changes = []
    for item in after["handoff"]["matrix"]:
        previous = old_legs.get(item["position"])
        if previous != item:
            changes.append(
                {
                    "segment": item["leg"],
                    "status": item["status"],
                    "refs": [cite["ref"] for cite in item["cites"]],
                }
            )
    return {
        "desk": after["handoff"]["desk"],
        "replacement_evidence": changes,
        "cancel_prior_slip": before["decision"] == "carry-aboard"
        and after["decision"] != "carry-aboard",
        "recheck_boarding_positions": after["handoff"]["review_legs"],
    }
