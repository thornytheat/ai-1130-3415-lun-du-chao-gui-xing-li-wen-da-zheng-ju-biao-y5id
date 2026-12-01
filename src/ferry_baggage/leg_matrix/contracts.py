from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "对每段同时核验最长边与舱容。阈值冲突时拒绝自行选择宽松版本。"
STAGE = "leg_matrix"


class LegSourcesValueItem(TypedDict):
    leg: StrictStr
    position: StrictInt
    sources: list[JsonValue]
    version: StrictInt


class VoyageValue(TypedDict):
    day: StrictInt
    long_cm: StrictInt | None
    route: list[StrictStr]
    volume: StrictInt


class LegMatrix(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    leg_sources: list[LegSourcesValueItem]
    voyage: VoyageValue

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            all(
                v is None or v > 0
                for v in (self.voyage["long_cm"], self.voyage["volume"])
            )
        ):
            raise ValueError("行李最长边和容量单位必须为正")
        if not (
            len({row["position"] for row in self.leg_sources}) == len(self.leg_sources)
        ):
            raise ValueError("同一登船序号只能分配一次证据")
        if not (all(row["position"] > 0 for row in self.leg_sources)):
            raise ValueError("登船顺序从一开始")
        if not (
            all(
                cite["max_cm"] > 0 and cite["units"] >= 0
                for r in self.leg_sources
                for cite in r["sources"]
            )
        ):
            raise ValueError("航段核验应使用已校对的容量数值")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> LegMatrix:
    try:
        return LegMatrix.model_validate(values)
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
    model = LegMatrix.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
