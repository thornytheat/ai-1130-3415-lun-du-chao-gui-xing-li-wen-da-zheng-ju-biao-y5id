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


POLICY = "全程每段均有有效许可时发携运回单，否则保留核验矩阵并转人工换乘。"
STAGE = "traveler_slip"


class MatrixValueItem(TypedDict):
    cites: list[JsonValue]
    leg: StrictStr
    position: StrictInt
    status: StrictStr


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


class TravelerSlip(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    matrix: list[MatrixValueItem]
    deck_book: list[DeckBookValueItem]
    desk: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (bool(self.desk.strip())):
            raise ValueError("候船问询柜台不能为空")
        if not (
            all(
                r["status"]
                in (
                    "fits",
                    "oversize",
                    "missing-evidence",
                    "conflict",
                    "dimensions-needed",
                )
                for r in self.matrix
            )
        ):
            raise ValueError("行李回单应有明确的分段状态")
        if not (len({r["position"] for r in self.matrix}) == len(self.matrix)):
            raise ValueError("允许多次登船但不能重复登记同一班次序号")
        if not (all(row["position"] > 0 and row["leg"].strip() for row in self.matrix)):
            raise ValueError("人工安排须能按序定位待处理航段")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> TravelerSlip:
    try:
        return TravelerSlip.model_validate(values)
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
    model = TravelerSlip.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
