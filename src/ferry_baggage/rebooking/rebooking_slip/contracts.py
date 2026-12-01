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


POLICY = "逐段出具改乘回单；任一段没有可乘班次则保留核验矩阵并转人工换乘。"
STAGE = "rebooking_slip"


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


class CapacityCheckValueItem(TypedDict):
    depart_at: StrictInt
    notice_ref: StrictStr
    notice_rev: StrictInt
    party_size: StrictInt
    sailing: StrictStr
    seats: StrictInt
    status: StrictStr


class CapacityRowValueItem(TypedDict):
    capacity_checks: list[CapacityCheckValueItem]
    denied_sailings: list[StrictStr]
    disrupted: bool
    leg: StrictStr
    position: StrictInt
    recommended_sailing: StrictStr | None


class RebookingSlip(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    case: CaseValue
    booking_legs: list[BookingLegValueItem]
    capacity_rows: list[CapacityRowValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.booking_legs and len(self.booking_legs) == len(self.capacity_rows)):
            raise ValueError("回单须逐段引用容量核验")
        if not (
            all(
                row["recommended_sailing"] is None
                or row["recommended_sailing"]
                in {item["sailing"] for item in row["capacity_checks"]}
                for row in self.capacity_rows
            )
        ):
            raise ValueError("推荐班次必须来自已核验班次")
        if not (
            all(
                item["status"] in ("capacity-ok", "capacity-denied")
                for row in self.capacity_rows
                for item in row["capacity_checks"]
            )
        ):
            raise ValueError("容量核验状态须明确")
        if not (self.case["desk"].strip() and self.case["party_size"] > 0):
            raise ValueError("回单须登记柜台和旅客人数")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> RebookingSlip:
    try:
        return RebookingSlip.model_validate(values)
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
    model = RebookingSlip.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
