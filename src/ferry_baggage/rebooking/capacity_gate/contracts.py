from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)

from typing_extensions import TypedDict


POLICY = "容量不足的班次必须拒绝登船，同航线另有够用班次也不能放行该班。"
STAGE = "capacity_gate"


class CaseValue(TypedDict):
    desk: StrictStr
    now_minute: StrictInt
    party_size: StrictInt


class BookingLegValueItem(TypedDict):
    arrive_at: StrictInt
    depart_at: StrictInt
    disrupted: bool
    leg: StrictStr
    original_sailing: StrictStr
    position: StrictInt


class ConnectableOptionValueItem(TypedDict):
    cutoff_at: StrictInt
    depart_at: StrictInt
    notice_ref: StrictStr
    notice_rev: StrictInt
    sailing: StrictStr
    seats: StrictInt


class ConnectionRowValueItem(TypedDict):
    broken_connections: list[dict]
    connectable_options: list[ConnectableOptionValueItem]
    leg: StrictStr
    position: StrictInt
    prior_arrive_at: StrictInt | None


class CapacityGate(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    case: CaseValue
    booking_legs: list[BookingLegValueItem]
    connection_rows: list[ConnectionRowValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.booking_legs and len(self.booking_legs) == len(self.connection_rows)):
            raise ValueError("容量核验须逐段对应联程核验")
        if not (
            all(
                option["seats"] >= 0 and option["notice_rev"] >= 1
                for row in self.connection_rows
                for option in row["connectable_options"]
            )
        ):
            raise ValueError("可联程班次须带已确认名额和通告版次")
        if not (self.case["party_size"] > 0):
            raise ValueError("旅客人数须为正")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> CapacityGate:
    try:
        return CapacityGate.model_validate(values)
    except ValidationError as error:
        issues = [
            dict(
                field=".".join(map(str, item["loc"])) or "business_data",
                kind=item["type"],
            )
            for item in error.errors(
                include_input=False, include_context=False, include_url=False
            )
        ]
        for item, issue in zip(error.errors(include_input=False), issues, strict=True):
            if not item["loc"]:
                issue["detail"] = item["msg"]
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = CapacityGate.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
