from pathlib import Path
import os

from ..documents import DocumentError, read_file

REBOOKING_SCENARIOS = {
    "suspended": "ferry_rebooking_suspended.json",
    "gate_state": "ferry_rebooking_gate.json",
}
LOCAL_CASES = Path(__file__).resolve().parents[3] / "sample_data"


def case_dir():
    return Path(os.environ.get("CASE_DATA_DIR") or LOCAL_CASES)


def read_rebooking_scenario(name):
    filename = REBOOKING_SCENARIOS.get(name)
    if filename is None:
        raise DocumentError(f"找不到改乘单据 {name}")
    return read_file(case_dir() / filename)
