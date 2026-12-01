from .contracts import VoyageTurn


def calculate(request: VoyageTurn) -> dict:
    turns = request.turns
    state = {"route": [], "long_cm": None, "volume": None, "day": None}
    for entry in turns:
        if entry.get("new_bag"):
            state.update(long_cm=None, volume=None)
        for field in state:
            if field in entry:
                state[field] = entry[field]
    return {"voyage": state, "reply_turns": len(turns)}


def make_voyage_turn_receipt(request: VoyageTurn, output: dict) -> dict:
    if not (output["reply_turns"] == len(request.turns)):
        raise ValueError("voyage_turn 结果无法与业务输入对账")
    return {
        "legs": len(output["voyage"]["route"]),
        "boarding_segments": output["voyage"]["route"],
        "luggage_cm": output["voyage"]["long_cm"],
        "luggage_units": output["voyage"]["volume"],
        "service_day": output["voyage"]["day"],
        "bag_replacements": sum(bool(t.get("new_bag")) for t in request.turns),
        "route_revisions": sum("route" in t for t in request.turns),
    }
