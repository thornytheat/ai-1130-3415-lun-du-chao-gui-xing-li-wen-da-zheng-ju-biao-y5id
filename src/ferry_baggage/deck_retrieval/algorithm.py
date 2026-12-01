from .contracts import DeckRetrieval
from collections import defaultdict


def calculate(request: DeckRetrieval) -> dict:
    voyage = request.voyage
    applicable = request.applicable
    by_leg = defaultdict(list)
    for rule in applicable:
        by_leg[rule["leg"]].append(rule)
    proofs = []
    for number, leg in enumerate(voyage["route"], 1):
        options = by_leg[leg]
        revision = max((item["rev"] for item in options), default=None)
        current = sorted(
            (r for r in options if r["rev"] == revision), key=lambda r: r["ref"]
        )
        proofs.append(
            {
                "position": number,
                "leg": leg,
                "version": revision,
                "sources": [
                    {
                        "ref": r["ref"],
                        "quote": r["quote"],
                        "max_cm": r["max_cm"],
                        "units": r["units"],
                    }
                    for r in current
                ],
            }
        )
    return {"leg_sources": proofs}


def make_deck_retrieval_receipt(request: DeckRetrieval, output: dict) -> dict:
    if not (len(output["leg_sources"]) == len(request.voyage["route"])):
        raise ValueError("deck_retrieval 结果无法与业务输入对账")
    return {
        "sourced": sum(bool(r["sources"]) for r in output["leg_sources"]),
        "boarding_without_references": [
            r["position"] for r in output["leg_sources"] if not r["sources"]
        ],
        "coequal_boarding_rules": [
            r["position"] for r in output["leg_sources"] if len(r["sources"]) > 1
        ],
        "active_deck_issue_numbers": [r["version"] for r in output["leg_sources"]],
        "available_capacity_citations": sum(
            len(r["sources"]) for r in output["leg_sources"]
        ),
        "repeated_boardings": len(request.voyage["route"])
        - len(set(request.voyage["route"])),
        "distinct_cited_deck_rules": sorted(
            {ref["ref"] for r in output["leg_sources"] for ref in r["sources"]}
        ),
    }
