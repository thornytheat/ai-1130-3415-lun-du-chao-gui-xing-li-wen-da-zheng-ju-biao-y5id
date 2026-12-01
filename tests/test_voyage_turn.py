from copy import deepcopy

import pytest

from ferry_baggage.voyage_turn.contracts import StageInputError
from ferry_baggage.voyage_turn.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "turns": [
        {"route": ["H1", "H9"], "long_cm": 124, "volume": 6, "day": 20},
        {"route": ["H2", "H7"]},
    ]
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_voyage_turn_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "voyage.route") == ["H2", "H7"]
    assert value_at(data, "voyage.long_cm") == 124
    assert value_at(data, "voyage.volume") == 6
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_a_new_bag_does_not_inherit_old_measurement(inputs):
    change = {
        "turns": [
            {"route": ["H2"], "long_cm": 124, "volume": 6, "day": 20},
            {"new_bag": True, "volume": 3},
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "voyage.long_cm") == None
    assert value_at(data, "voyage.volume") == 3
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_blank_question_is_unresolved(inputs):
    change = {"turns": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "voyage.route") == []
    assert value_at(data, "voyage.day") == None
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_route_replacement_never_concatenates_different_bookings(inputs):
    change = {"turns": [{"route": ["H2"], "day": 20}, {"route": ["H7"]}]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "voyage.route") == ["H7"]
    assert value_at(data, "voyage.day") == 20
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_turns_is_a_contract_failure(inputs):
    inputs.pop("turns")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "voyage_turn"
    assert invalid.value.fields == [{"field": "turns", "kind": "missing"}]
    assert "turns" in schema()["required"]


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
