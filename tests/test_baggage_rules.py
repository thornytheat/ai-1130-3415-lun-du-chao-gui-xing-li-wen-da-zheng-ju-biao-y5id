from copy import deepcopy

import pytest

from ferry_baggage.baggage_rules.contracts import StageInputError
from ferry_baggage.baggage_rules.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "voyage": {"route": ["H2", "H7"], "long_cm": 124, "volume": 6, "day": 20},
    "deck_book": [
        {
            "ref": "BR-4",
            "leg": "H2",
            "vehicle": "passenger",
            "valid_from": 10,
            "to": 25,
            "max_cm": 130,
            "units": 8,
            "rev": 2,
            "quote": "H2 passenger deck accepts up to 130 cm with eight volume units.",
        },
        {
            "ref": "BR-5",
            "leg": "H7",
            "vehicle": "passenger",
            "valid_from": 17,
            "to": 25,
            "max_cm": 125,
            "units": 6,
            "rev": 3,
            "quote": "H7 accepts items up to 125 cm or six volume units, subject to both "
            "checks.",
        },
        {
            "ref": "BR-X",
            "leg": "H7",
            "vehicle": "freight",
            "valid_from": 17,
            "to": 30,
            "max_cm": 190,
            "units": 12,
            "rev": 4,
            "quote": "Freight deck only.",
        },
    ],
    "vehicle": "passenger",
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_baggage_rules_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "applicable.0.ref") == "BR-4"
    assert value_at(data, "applicable.1.ref") == "BR-5"
    assert value_at(data, "out_of_scope.0.reason") == "different-deck"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_freight_capacity_does_not_leak_to_passenger_search(inputs):
    change = {"vehicle": "freight"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "applicable.0.ref") == "BR-X"
    assert value_at(data, "out_of_scope.0.reason") == "different-deck"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_future_window_excludes_not_yet_effective_clause(inputs):
    change = {"voyage": {"route": ["H7"], "day": 16, "long_cm": 124, "volume": 6}}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "applicable") == []
    assert value_at(data, "out_of_scope.1.reason") == "outside-validity"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_service_day_leaves_rule_unavailable(inputs):
    change = {
        "voyage": {"route": ["H2", "H7"], "day": None, "long_cm": 124, "volume": 6}
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "applicable") == []
    assert value_at(data, "out_of_scope.0.reason") == "outside-validity"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_voyage_is_a_contract_failure(inputs):
    inputs.pop("voyage")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "baggage_rules"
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
