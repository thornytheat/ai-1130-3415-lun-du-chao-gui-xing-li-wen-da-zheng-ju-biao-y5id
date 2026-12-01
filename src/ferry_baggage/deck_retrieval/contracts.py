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


POLICY = "按原有换乘次序找权威版本，为每段保留同版本的有效容量和引用。"
STAGE = "deck_retrieval"


class VoyageValue(TypedDict):
    day: StrictInt
    long_cm: StrictInt
    route: list[StrictStr]
    volume: StrictInt


class ApplicableValueItem(TypedDict):
    leg: StrictStr
    max_cm: StrictInt
    quote: StrictStr
    ref: StrictStr
    rev: StrictInt
    to: StrictInt
    units: StrictInt
    valid_from: StrictInt
    vehicle: StrictStr


class DeckRetrieval(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    voyage: VoyageValue
    applicable: list[ApplicableValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (len(self.voyage["route"]) <= 12):
            raise ValueError("最多核对十二个航段")
        if not (all(r["rev"] >= 1 for r in self.applicable)):
            raise ValueError("引用条款必须有正的有效版次")
        if not (all(r["ref"].strip() for r in self.applicable)):
            raise ValueError("候选条款须带出处编号")
        if not (all(r["vehicle"].strip() for r in self.applicable)):
            raise ValueError("证据召回需保留适用轮渡舱位")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> DeckRetrieval:
    try:
        return DeckRetrieval.model_validate(values)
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
    model = DeckRetrieval.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
