from .contracts import TravelerSlip


def calculate(request: TravelerSlip) -> dict:
    matrix = request.matrix
    deck_book = request.deck_book
    desk = request.desk
    issues = [row["position"] for row in matrix if row["status"] != "fits"]
    valid = bool(matrix) and not issues
    return {
        "decision": "carry-aboard" if valid else "refer-transfer",
        "reason": "every-leg-fits" if valid else "manual-boarding-review",
        "handoff": {
            "desk": desk,
            "matrix": matrix,
            "review_legs": issues,
            "checked_catalog_size": len(deck_book),
        },
    }


def make_traveler_slip_receipt(request: TravelerSlip, output: dict) -> dict:
    if not (
        (output["decision"] == "carry-aboard")
        == (bool(request.matrix) and not output["handoff"]["review_legs"])
    ):
        raise ValueError("traveler_slip 结果无法与业务输入对账")
    return {
        "legs": len(request.matrix),
        "agent_counter": request.desk,
        "blocked_boardings": output["handoff"]["review_legs"],
        "cleared_legs": [r["leg"] for r in request.matrix if r["status"] == "fits"],
        "transfers_to_north_counter": output["decision"] == "refer-transfer"
        and request.desk == "north-pier",
        "rulebook_actual_size": output["handoff"]["checked_catalog_size"],
        "unresolved_route": not request.matrix,
    }
