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

from typing_extensions import NotRequired, TypedDict


POLICY = "只看不晚于截载的班次；最高版次容量通告未确认的最快班次不得选用。"
STAGE = "sailing_options"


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


class SailingOptionValueItem(TypedDict):
    cutoff_at: StrictInt
    depart_at: StrictInt
    leg_position: StrictInt
    sailing: StrictStr


class CapacityNoticeValueItem(TypedDict):
    ref: StrictStr
    rev: StrictInt
    sailing: StrictStr
    seats: NotRequired[StrictInt]
    status: StrictStr


class SailingOptions(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    case: CaseValue
    booking_legs: list[BookingLegValueItem]
    sailing_options: list[SailingOptionValueItem]
    capacity_notices: list[CapacityNoticeValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.booking_legs):
            raise ValueError("改乘行程不能没有航段")
        known = {row["position"] for row in self.booking_legs}
        if not (
            all(
                row["leg_position"] in known
                and row["cutoff_at"] <= row["depart_at"]
                for row in self.sailing_options
            )
        ):
            raise ValueError("替换班次须挂在已登记航段上")
        if not (
            all(
                r["rev"] >= 1
                and r["status"] in ("confirmed", "pending")
                and (r["status"] != "confirmed" or r.get("seats", 0) >= 0)
                for r in self.capacity_notices
            )
        ):
            raise ValueError("容量通告版次与名额必须可核验")
        if not (self.case["now_minute"] >= 0 and self.case["party_size"] > 0):
            raise ValueError("受理时刻和旅客人数须有效")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> SailingOptions:
    try:
        return SailingOptions.model_validate(values)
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
    model = SailingOptions.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
