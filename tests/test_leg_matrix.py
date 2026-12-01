from copy import deepcopy

import pytest

from ferry_baggage.leg_matrix.contracts import StageInputError
from ferry_baggage.leg_matrix.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "leg_sources": [
        {
            "position": 1,
            "leg": "H2",
            "version": 2,
            "sources": [
                {
                    "ref": "BR-4",
                    "quote": "H2 passenger deck accepts up to 130 cm with eight "
                    "volume units.",
                    "max_cm": 130,
                    "units": 8,
                }
            ],
        },
        {
            "position": 2,
            "leg": "H7",
            "version": 3,
            "sources": [
                {
                    "ref": "BR-5",
                    "quote": "H7 accepts items up to 125 cm or six volume units, "
                    "subject to both checks.",
                    "max_cm": 125,
                    "units": 6,
                }
            ],
        },
    ],
    "voyage": {"route": ["H2", "H7"], "long_cm": 124, "volume": 6, "day": 20},
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_leg_matrix_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "matrix.0.status") == "fits"
    assert value_at(data, "matrix.1.status") == "fits"
    assert value_at(data, "matrix.1.cites.0.ref") == "BR-5"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_exceeds_one_limit_even_if_other_fits(inputs):
    change = {"voyage": {"route": ["H2", "H7"], "day": 20, "long_cm": 126, "volume": 6}}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "matrix.0.status") == "fits"
    assert value_at(data, "matrix.1.status") == "oversize"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_measurements_prevents_claim(inputs):
    change = {
        "voyage": {"route": ["H2", "H7"], "day": 20, "long_cm": None, "volume": 6}
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "matrix.0.status") == "dimensions-needed"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_permit_an_exact_volume_boundary(inputs):
    change = {"voyage": {"route": ["H2", "H7"], "day": 20, "long_cm": 125, "volume": 6}}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "matrix.1.status") == "fits"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_leg_sources_is_a_contract_failure(inputs):
    inputs.pop("leg_sources")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "leg_matrix"
    assert invalid.value.fields == [{"field": "leg_sources", "kind": "missing"}]
    assert "leg_sources" in schema()["required"]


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
