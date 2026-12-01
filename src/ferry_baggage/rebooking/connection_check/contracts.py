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


POLICY = "换乘船早于上一段抵港开船不算联程，逐段保留联程判定与原因。"
STAGE = "connection_check"


class BookingLegValueItem(TypedDict):
    arrive_at: StrictInt
    depart_at: StrictInt
    disrupted: bool
    leg: StrictStr
    original_sailing: StrictStr
    position: StrictInt


class OpenOptionValueItem(TypedDict):
    cutoff_at: StrictInt
    depart_at: StrictInt
    notice_ref: StrictStr
    notice_rev: StrictInt
    sailing: StrictStr
    seats: StrictInt


class OptionRowValueItem(TypedDict):
    excluded: list[dict]
    leg: StrictStr
    open_options: list[OpenOptionValueItem]
    position: StrictInt


class ConnectionCheck(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    booking_legs: list[BookingLegValueItem]
    option_rows: list[OptionRowValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.booking_legs and len(self.booking_legs) == len(self.option_rows)):
            raise ValueError("联程核验须覆盖每一段行程")
        ordered = [row["position"] for row in self.booking_legs]
        if not (ordered == [row["position"] for row in self.option_rows]):
            raise ValueError("联程核验须沿用原换乘次序")
        if not (
            all(
                option["depart_at"] >= option["cutoff_at"]
                for row in self.option_rows
                for option in row["open_options"]
            )
        ):
            raise ValueError("候选班次截载不得晚于开船")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> ConnectionCheck:
    try:
        return ConnectionCheck.model_validate(values)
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
    model = ConnectionCheck.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
