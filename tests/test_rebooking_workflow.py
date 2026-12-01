import io
import json

import pytest

from ferry_baggage.cli import main
from ferry_baggage.rebooking.receipt import digest, verify
from ferry_baggage.rebooking.workflow import (
    STAGES,
    RebookingError,
    known_fields,
    probe,
    run,
)


def test_two_leg_suspended_trip_runs_all_stages_and_issues_slips(rebook_case):
    receipt = run(rebook_case)
    assert receipt["completed"] is True
    assert receipt["stage_count"] == 5
    assert [s["stage"] for s in receipt["stages"]] == list(STAGES)
    result = receipt["result"]
    assert result["decision"] == "rebook-issued"
    assert [s["boarding_sailing"] for s in result["rebooking_slips"]] == [
        "S-130",
        "S-230",
    ]


def test_run_is_deterministic_under_key_reordering(rebook_case):
    permuted = dict(reversed(list(rebook_case.items())))
    assert run(rebook_case)["receipt_sha256"] == run(permuted)["receipt_sha256"]
    assert run(rebook_case)["source_sha256"] == digest(rebook_case)


def test_undeclared_field_is_rejected(rebook_case):
    bad = {**rebook_case, "decision": "forced"}
    with pytest.raises(RebookingError) as problem:
        run(bad)
    assert problem.value.code == "INVALID_DOCUMENT"
    assert problem.value.fields == [
        {"field": "decision", "kind": "unexpected"}
    ]
    assert sorted(rebook_case) == known_fields()


def test_missing_field_is_rejected_with_stage_detail(rebook_case):
    rebook_case.pop("now_minute")
    with pytest.raises(RebookingError) as problem:
        run(rebook_case)
    assert problem.value.code == "INVALID_DOCUMENT"
    assert problem.value.fields == [{"field": "now_minute", "kind": "missing"}]


def test_unknown_stop_stage_is_rejected_before_processing(rebook_case):
    with pytest.raises(RebookingError) as problem:
        run(rebook_case, stop_at="nope")
    assert problem.value.code == "UNKNOWN_STAGE"


def test_partial_run_seals_a_prefix_that_verifies(rebook_case):
    prefix = run(rebook_case, stop_at="connection_check")
    assert prefix["completed"] is False
    assert prefix["stage_count"] == 3
    assert verify(prefix, rebook_case)["valid"] is True


def test_probe_matches_full_pipeline_stage(rebook_case):
    full = run(rebook_case)
    stage = probe("capacity_gate", None)
    assert stage["data"] == next(
        s for s in full["stages"] if s["stage"] == "capacity_gate"
    )["data"]


def test_tampered_stage_output_fails_verification(rebook_case):
    sealed = run(rebook_case)
    sealed["stages"][1]["data"]["option_rows"][0]["open_options"] = []
    explanation = verify(sealed, rebook_case)
    assert explanation["valid"] is False
    assert explanation["damaged_stages"] == ["sailing_options"]


def test_source_amendment_is_distinguished_from_receipt_damage(rebook_case):
    sealed = run(rebook_case)
    changed = {**rebook_case, "party_size": 2}
    explanation = verify(sealed, changed)
    assert explanation["valid"] is False
    assert explanation["receipt_match"] is True
    assert explanation["source_match"] is False
    assert explanation["damaged_stages"] == []


def test_rebook_cli_stdin_matches_pipeline(rebook_case, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(rebook_case)))
    code = main(["rebook", "--input", "-"])
    captured = capsys.readouterr()
    assert code == 0 and captured.err == ""
    assert json.loads(captured.out) == run(rebook_case)


def test_gate_cli_round_trip_with_summary_slip(rebook_case, gate_state, tmp_path, capsys):
    slip_path = tmp_path / "slip.json"
    slip_path.write_text(json.dumps(run(rebook_case, summary=True)))
    state_path = tmp_path / "gate.json"
    state_path.write_text(json.dumps(gate_state))
    code = main(["gate-check", "--input", str(state_path), "--receipt", str(slip_path)])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out["gate_decision"] == "board"


def test_malformed_rebook_document_returns_structured_error(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    code = main(["rebook", "--input", str(bad)])
    assert code == 2
    assert json.loads(capsys.readouterr().err)["error"] == "无法读取 JSON 单据"
