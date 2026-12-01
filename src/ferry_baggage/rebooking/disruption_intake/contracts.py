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


POLICY = "原船停航时才受理改乘：按原订航段次序登记，并标出受停航影响的航段。"
STAGE = "disruption_intake"


class BookingValueItem(TypedDict):
    position: StrictInt
    leg: StrictStr
    sailing: StrictStr
    depart_at: StrictInt
    arrive_at: StrictInt


class SailingOptionValueItem(TypedDict):
    leg_position: StrictInt
    sailing: StrictStr
    depart_at: StrictInt
    cutoff_at: StrictInt


class SuspendedValueItem(TypedDict):
    sailing: StrictStr
    notice_ref: StrictStr


class CapacityNoticeValueItem(TypedDict):
    ref: StrictStr
    sailing: StrictStr
    rev: StrictInt
    status: StrictStr
    seats: NotRequired[StrictInt]


class DisruptionIntake(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    booking: list[BookingValueItem]
    sailing_options: list[SailingOptionValueItem]
    suspended: list[SuspendedValueItem]
    capacity_notices: list[CapacityNoticeValueItem]
    party_size: StrictInt
    now_minute: StrictInt
    desk: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.booking and len(self.booking) <= 12):
            raise ValueError("改乘行程至少一段且不超过十二段")
        positions = [row["position"] for row in self.booking]
        if not (positions == list(range(1, len(positions) + 1))):
            raise ValueError("原订航段必须按一到末段连续编号")
        if not (
            all(
                row["leg"].strip()
                and row["sailing"].strip()
                and row["arrive_at"] >= row["depart_at"]
                for row in self.booking
            )
        ):
            raise ValueError("原订航段须标明航线、班次和有效时刻")
        if not (
            all(
                1 <= row["leg_position"] <= len(self.booking)
                and row["sailing"].strip()
                and row["cutoff_at"] <= row["depart_at"]
                for row in self.sailing_options
            )
        ):
            raise ValueError("替换班次须归属有效航段且截载不晚于开船")
        if not (len({r["sailing"] for r in self.suspended}) == len(self.suspended)):
            raise ValueError("停航通告不应重复登记同一班次")
        if not (
            all(r["notice_ref"].strip() and r["sailing"].strip() for r in self.suspended)
        ):
            raise ValueError("停航通告须带编号和班次")
        if not (
            all(
                r["ref"].strip()
                and r["sailing"].strip()
                and r["rev"] >= 1
                and r["status"] in ("confirmed", "pending")
                and (r["status"] != "confirmed" or r.get("seats", 0) >= 0)
                for r in self.capacity_notices
            )
        ):
            raise ValueError("容量通告版次须为正，确认通告须登记可用名额")
        refs = [r["ref"] for r in self.capacity_notices]
        if not (len(refs) == len(set(refs))):
            raise ValueError("容量通告编号应唯一")
        if not (self.party_size > 0 and self.now_minute >= 0):
            raise ValueError("旅客人数须为正，受理时刻不得为负")
        if not (self.desk.strip()):
            raise ValueError("问询柜台不能为空")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> DisruptionIntake:
    try:
        return DisruptionIntake.model_validate(values)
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
    model = DisruptionIntake.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
