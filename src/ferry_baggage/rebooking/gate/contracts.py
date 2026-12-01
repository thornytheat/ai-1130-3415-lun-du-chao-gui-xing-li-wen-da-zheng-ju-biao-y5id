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


POLICY = "闸口按当下通告核验回单：依据失效即作废，并复核停航、截载与容量。"
STAGE = "gate_check"


class CapacityNoticeValueItem(TypedDict):
    ref: StrictStr
    rev: StrictInt
    sailing: StrictStr
    seats: NotRequired[StrictInt]
    status: StrictStr


class SailingOptionValueItem(TypedDict):
    cutoff_at: StrictInt
    depart_at: StrictInt
    leg_position: StrictInt
    sailing: StrictStr


class SuspendedValueItem(TypedDict):
    notice_ref: StrictStr
    sailing: StrictStr


class SlipValueItem(TypedDict):
    boarding_sailing: StrictStr | None
    depart_at: StrictInt | None
    leg: StrictStr
    notice_ref: StrictStr | None
    notice_rev: StrictInt | None
    original_sailing: StrictStr
    position: StrictInt
    rebooked: bool


class GateCheck(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    receipt: dict
    capacity_notices: list[CapacityNoticeValueItem]
    sailing_options: list[SailingOptionValueItem]
    suspended: list[SuspendedValueItem]
    party_size: StrictInt
    gate_minute: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.party_size > 0 and self.gate_minute >= 0):
            raise ValueError("闸口时刻和旅客人数须有效")
        result = self.receipt.get("result")
        if not isinstance(result, dict) or not isinstance(
            result.get("rebooking_slips"), list
        ):
            raise ValueError("闸口只受理改乘回单决策单")
        if not result["rebooking_slips"]:
            raise ValueError("改乘回单不能没有分段凭据")
        if not (
            all(
                r["rev"] >= 1 and r["status"] in ("confirmed", "pending")
                for r in self.capacity_notices
            )
        ):
            raise ValueError("当下容量通告须可核验")
        return self


class GateInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> GateCheck:
    try:
        return GateCheck.model_validate(values)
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
        raise GateInputError(issues) from error


def inventory() -> dict:
    model = GateCheck.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
