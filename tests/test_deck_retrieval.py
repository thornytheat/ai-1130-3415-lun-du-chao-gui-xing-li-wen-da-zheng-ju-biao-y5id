from copy import deepcopy

import pytest

from ferry_baggage.deck_retrieval.contracts import StageInputError
from ferry_baggage.deck_retrieval.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "voyage": {"route": ["H2", "H7"], "long_cm": 124, "volume": 6, "day": 20},
    "applicable": [
        {
            "leg": "H2",
            "max_cm": 130,
            "quote": "H2 passenger deck accepts up to 130 cm with eight volume units.",
            "ref": "BR-4",
            "rev": 2,
            "to": 25,
            "units": 8,
            "valid_from": 10,
            "vehicle": "passenger",
        },
        {
            "leg": "H7",
            "max_cm": 125,
            "quote": "H7 accepts items up to 125 cm or six volume units, subject to both "
            "checks.",
            "ref": "BR-5",
            "rev": 3,
            "to": 25,
            "units": 6,
            "valid_from": 17,
            "vehicle": "passenger",
        },
    ],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_deck_retrieval_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "leg_sources.0.leg") == "H2"
    assert value_at(data, "leg_sources.1.version") == 3
    assert value_at(data, "leg_sources.1.sources.0.ref") == "BR-5"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_repeated_leg_is_still_two_distinct_boardings(inputs):
    change = {"voyage": {"route": ["H2", "H2"], "day": 20, "long_cm": 124, "volume": 6}}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "leg_sources.1.position") == 2
    assert value_at(data, "leg_sources.1.leg") == "H2"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_absent_evidence_keeps_missing_position(inputs):
    change = {"applicable": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "leg_sources.1.version") == None
    assert value_at(data, "leg_sources.1.sources") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_route_has_no_sources(inputs):
    change = {"voyage": {"route": [], "day": 20, "long_cm": 124, "volume": 6}}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "leg_sources") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_voyage_is_a_contract_failure(inputs):
    inputs.pop("voyage")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "deck_retrieval"
    assert invalid.value.fields == [{"field": "voyage", "kind": "missing"}]
    assert "voyage" in schema()["required"]


def test_reinspection_preserves_the_original_document(inputs):
    original = deepcopy(inputs)
    first = inspect(inputs)
    reordered = dict(reversed(tuple(inputs.items())))
    second = inspect({**reordered, "unrelated_document_reference": "R-extern"})
    assert first == second
    assert inputs == original
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64


def test_result_edits_do_not_contaminate_a_second_review(inputs):
    prior = inspect(inputs)
    expected = deepcopy(prior)
    prior["data"].clear()
    prior["observations"].clear()
    assert inspect(inputs) == expected
    assert set(expected["inputs"]) == inputs.keys()
