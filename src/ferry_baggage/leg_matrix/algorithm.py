from .contracts import LegMatrix


def calculate(request: LegMatrix) -> dict:
    leg_sources = request.leg_sources
    voyage = request.voyage
    result = []
    for proof in leg_sources:
        limits = {(r["max_cm"], r["units"]) for r in proof["sources"]}
        if not limits:
            status = "missing-evidence"
        elif len(limits) > 1:
            status = "conflict"
        elif voyage["long_cm"] is None or voyage["volume"] is None:
            status = "dimensions-needed"
        else:
            long_max, units_max = next(iter(limits))
            status = (
                "fits"
                if voyage["long_cm"] <= long_max and voyage["volume"] <= units_max
                else "oversize"
            )
        result.append(
            {
                "position": proof["position"],
                "leg": proof["leg"],
                "status": status,
                "cites": proof["sources"],
            }
        )
    return {"matrix": result}


def make_leg_matrix_receipt(request: LegMatrix, output: dict) -> dict:
    if not (len(output["matrix"]) == len(request.leg_sources)):
        raise ValueError("leg_matrix 结果无法与业务输入对账")
    return {
        "checked": sum(x["status"] == "fits" for x in output["matrix"]),
        "oversize_positions": [
            r["position"] for r in output["matrix"] if r["status"] == "oversize"
        ],
        "unordered_capacity_conflicts": [
            r["position"] for r in output["matrix"] if r["status"] == "conflict"
        ],
        "acceptable_route_positions": [
            r["position"] for r in output["matrix"] if r["status"] == "fits"
        ],
        "checked_long_edge_cm": request.voyage["long_cm"],
        "checked_bag_volume": request.voyage["volume"],
        "standing_citation_count": sum(len(r["cites"]) for r in output["matrix"]),
    }
