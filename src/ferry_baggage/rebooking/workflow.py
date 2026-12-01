from pydantic import JsonValue

from .disruption_intake import service as disruption_intake
from .sailing_options import service as sailing_options
from .connection_check import service as connection_check
from .capacity_gate import service as capacity_gate
from .rebooking_slip import service as rebooking_slip
from .documents import read_rebooking_scenario
from .receipt import seal

STAGES = {
    "disruption_intake": disruption_intake,
    "sailing_options": sailing_options,
    "connection_check": connection_check,
    "capacity_gate": capacity_gate,
    "rebooking_slip": rebooking_slip,
}
CASE_FIELDS = set(
    [
        "booking",
        "sailing_options",
        "suspended",
        "capacity_notices",
        "party_size",
        "now_minute",
        "desk",
    ]
)


class RebookingError(ValueError):
    def __init__(self, code, stage=None, fields=None):
        super().__init__(code)
        self.payload = dict(code=code, stage=stage, fields=fields or [])
        self.code = code
        self.fields = self.payload["fields"]


def known_fields():
    return sorted(CASE_FIELDS)


def run(
    values: dict[str, JsonValue], *, stop_at: str | None = None, summary: bool = False
):
    if difference := sorted(CASE_FIELDS ^ values.keys()):
        raise RebookingError(
            "INVALID_DOCUMENT",
            fields=[
                dict(field=key, kind="missing" if key in CASE_FIELDS else "unexpected")
                for key in difference
            ],
        )
    if stop_at is not None and stop_at not in STAGES:
        raise RebookingError("UNKNOWN_STAGE", stop_at)
    records, document = [], values.copy()
    stage = None
    for stage in STAGES:
        record = probe(stage, document)
        records.append(record)
        document.update(record["data"])
        if stage == stop_at:
            break
    receipt = seal(values, records, record["data"], completed=stage == "rebooking_slip")
    return (
        {key: receipt[key] for key in ("result", "receipt_sha256", "completed")}
        if summary
        else receipt
    )


def probe(name, values=None):
    if name not in STAGES:
        raise RebookingError("UNKNOWN_STAGE", name)
    if values is None:
        # 用标准停航单据把前置阶段跑全，再单独检视该阶段。
        document = read_rebooking_scenario("suspended")
        for stage_name, service in STAGES.items():
            record = service.inspect(document)
            document.update(record["data"])
            if stage_name == name:
                return record
    try:
        return STAGES[name].inspect(values)
    except ValueError as exc:
        raise RebookingError(
            "STAGE_INPUT_REJECTED", name, getattr(exc, "fields", [])
        ) from exc
