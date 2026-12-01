from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from ferry_baggage.api import app
from ferry_baggage.documents import read_scenario
from ferry_baggage.rebooking.documents import read_rebooking_scenario
from ferry_baggage.rebooking.workflow import run as run_rebooking


@pytest.fixture
def client():
    with TestClient(app) as session:
        yield session


@pytest.fixture
def case():
    return deepcopy(read_scenario("regular"))


@pytest.fixture
def exception_case():
    return deepcopy(read_scenario("exception"))


@pytest.fixture
def rebook_case():
    return deepcopy(read_rebooking_scenario("suspended"))


@pytest.fixture
def gate_state():
    return deepcopy(read_rebooking_scenario("gate_state"))


@pytest.fixture
def sealed_slip(rebook_case):
    return run_rebooking(rebook_case)


@pytest.fixture
def gate_payload(gate_state, sealed_slip):
    return {**gate_state, "receipt": sealed_slip}


def value_at(document, path):
    for component in path.split("."):
        position = int(component) if isinstance(document, list) else component
        document = document[position]
    return document


def drive_rebooking(values, through):
    """逐阶段累积文档，返回 through 阶段（含）之后的完整文档。"""
    from ferry_baggage.rebooking import workflow

    document = deepcopy(values)
    for name, service in workflow.STAGES.items():
        document.update(service.execute(document))
        if name == through:
            break
    return document
