from copy import deepcopy

import pytest

from ferry_baggage.traveler_slip.contracts import StageInputError
from ferry_baggage.traveler_slip.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "matrix": [
        {
            "position": 1,
            "leg": "H2",
            "status": "fits",
            "cites": [
                {
                    "ref": "BR-4",
                    "quote": "H2 passenger deck accepts up to 130 cm with eight volume "
                    "units.",
                    "max_cm": 130,
                    "units": 8,
                }
            ],
        },
        {
            "position": 2,
            "leg": "H7",
            "status": "fits",
            "cites": [
                {
                    "ref": "BR-5",
                    "quote": "H7 accepts items up to 125 cm or six volume units, subject "
                    "to both checks.",
                    "max_cm": 125,
                    "units": 6,
                }
            ],
        },
    ],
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
    "desk": "north-pier",
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_traveler_slip_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "decision") == "carry-aboard"
    assert value_at(data, "handoff.review_legs") == []
    assert value_at(data, "handoff.desk") == "north-pier"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_a_single_denied_leg_vetoes_full_route(inputs):
    change = {
        "matrix": [{"position": 2, "leg": "H7", "status": "oversize", "cites": []}]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "refer-transfer"
    assert value_at(data, "handoff.review_legs") == [2]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_empty_matrix_is_not_an_all_pass(inputs):
    change = {"matrix": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "refer-transfer"
    assert value_at(data, "handoff.review_legs") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_keeps_audit_source_count(inputs):
    change = {"deck_book": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "handoff.checked_catalog_size") == 0
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_matrix_is_a_contract_failure(inputs):
    inputs.pop("matrix")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "traveler_slip"
    assert invalid.value.fields == [{"field": "matrix", "kind": "missing"}]
    assert "matrix" in schema()["required"]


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
