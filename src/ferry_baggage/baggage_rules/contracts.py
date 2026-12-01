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


POLICY = "先按轮渡班型、航段和服务日筛选可用证据，保留各排除原因。"
STAGE = "baggage_rules"


class VoyageValue(TypedDict):
    day: StrictInt | None
    long_cm: StrictInt
    route: list[StrictStr]
    volume: StrictInt


class DeckBookValueItem(TypedDict):
    leg: StrictStr
    max_cm: StrictInt
    quote: StrictStr
    ref: StrictStr
    rev: StrictInt
    to: StrictInt
    units: StrictInt
    valid_from: StrictInt
    vehicle: StrictStr


class BaggageRules(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    voyage: VoyageValue
    deck_book: list[DeckBookValueItem]
    vehicle: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            bool(self.vehicle.strip())
            and all(
                r["valid_from"] <= r["to"] and r["units"] >= 0 for r in self.deck_book
            )
        ):
            raise ValueError("班型、日期或容积约束错误")
        if not (all(r["max_cm"] > 0 and r["rev"] >= 1 for r in self.deck_book)):
            raise ValueError("装载上限和条款版次须为正")
        if not (len({r["ref"] for r in self.deck_book}) == len(self.deck_book)):
            raise ValueError("轮渡条款编号应唯一")
        if not (all(bool(rule["leg"].strip()) for rule in self.deck_book)):
            raise ValueError("运力条款必须登记服务航段")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> BaggageRules:
    try:
        return BaggageRules.model_validate(values)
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
    model = BaggageRules.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
