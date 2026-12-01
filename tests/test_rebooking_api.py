from ferry_baggage.rebooking.workflow import STAGES


def test_rebooking_routes_expose_every_stage_contract(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/rebooking/run" in paths
    assert "/api/rebooking/gate" in paths
    for stage in STAGES:
        assert f"/api/rebooking/{stage}/inspect" in paths
        schema = client.get(f"/api/rebooking/{stage}/schema").json()
        assert schema["stage"] == stage
        assert set(schema["required"]) == schema["fields"].keys()


def test_stage_endpoint_agrees_with_full_rebooking_run(client, rebook_case):
    full = client.post("/api/rebooking/run", json=rebook_case).json()
    for stage in STAGES:
        probe = client.post(
            f"/api/rebooking/{stage}/inspect", json={"values": {}}
        ).json()
        expected = next(s for s in full["stages"] if s["stage"] == stage)
        assert probe == expected


def test_suspended_scenario_end_to_end_over_http(client, gate_state):
    scenario = client.get("/api/rebooking/scenarios/suspended")
    assert scenario.status_code == 200
    slip = client.post("/api/rebooking/run", json=scenario.json()["values"])
    assert slip.status_code == 200
    body = slip.json()
    assert body["completed"] is True and body["stage_count"] == 5
    assert body["result"]["decision"] == "rebook-issued"
    gate = client.post(
        "/api/rebooking/gate", json={**gate_state, "receipt": body}
    )
    assert gate.status_code == 200
    decision = gate.json()
    assert decision["gate_decision"] == "board"
    assert decision["boardable_legs"] == [1, 2]


def test_rule_update_voids_slip_at_the_gate_over_http(client, sealed_slip, gate_state):
    gate_state["capacity_notices"][0] = {
        "ref": "CN-130",
        "sailing": "S-130",
        "rev": 2,
        "status": "confirmed",
        "seats": 6,
    }
    response = client.post(
        "/api/rebooking/gate", json={**gate_state, "receipt": sealed_slip}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["gate_decision"] == "deny"
    assert body["voided_legs"] == [1]


def test_invalid_rebooking_document_returns_field_error(client, rebook_case):
    del rebook_case["desk"]
    response = client.post("/api/rebooking/run", json=rebook_case)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_DOCUMENT"


def test_stage_validation_failure_identifies_module(client, rebook_case):
    rebook_case["party_size"] = -1
    response = client.post(
        "/api/rebooking/disruption_intake/inspect", json={"values": rebook_case}
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["stage"] == "disruption_intake"
    assert detail["code"] == "STAGE_INPUT_REJECTED"


def test_rebooking_verify_endpoint_validates_sealed_receipt(client, rebook_case):
    sealed = client.post("/api/rebooking/run", json=rebook_case).json()
    response = client.post(
        "/api/rebooking/verify", json={"receipt": sealed, "source": rebook_case}
    )
    assert response.status_code == 200
    assert response.json()["valid"] is True


def test_unknown_stop_stage_returns_404(client, rebook_case):
    response = client.post(
        "/api/rebooking/run", json=rebook_case, params={"stop_at": "ghost"}
    )
    assert response.status_code == 404


def test_existing_baggage_pipeline_is_unchanged(client, case):
    response = client.post("/api/run", json=case)
    assert response.status_code == 200
    assert response.json()["stage_count"] == 5
