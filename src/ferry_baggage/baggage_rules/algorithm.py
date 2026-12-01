from .contracts import BaggageRules


def calculate(request: BaggageRules) -> dict:
    voyage = request.voyage
    deck_book = request.deck_book
    vehicle = request.vehicle
    found, excluded = [], []
    service_day = voyage.get("day")
    for rule in sorted(deck_book, key=lambda row: row["ref"]):
        if rule["leg"] not in voyage["route"]:
            reason = "different-leg"
        elif rule["vehicle"] != vehicle:
            reason = "different-deck"
        elif service_day is None or not rule["valid_from"] <= service_day <= rule["to"]:
            reason = "outside-validity"
        else:
            found.append(rule)
            continue
        excluded.append({"ref": rule["ref"], "reason": reason})
    return {"applicable": found, "out_of_scope": excluded}


def make_baggage_rules_receipt(request: BaggageRules, output: dict) -> dict:
    if not (
        len(output["applicable"]) + len(output["out_of_scope"])
        == len(request.deck_book)
    ):
        raise ValueError("baggage_rules 结果无法与业务输入对账")
    return {
        "reachable_rules": len(output["applicable"]),
        "booking_deck": request.vehicle,
        "foreign_deck_exclusions": [
            r["ref"] for r in output["out_of_scope"] if r["reason"] == "different-deck"
        ],
        "out_of_date_rules": [
            r["ref"]
            for r in output["out_of_scope"]
            if r["reason"] == "outside-validity"
        ],
        "eligible_travel_legs": sorted({r["leg"] for r in output["applicable"]}),
        "visible_manifest_versions": sorted({r["rev"] for r in output["applicable"]}),
        "rulebook_rows": len(request.deck_book),
    }
