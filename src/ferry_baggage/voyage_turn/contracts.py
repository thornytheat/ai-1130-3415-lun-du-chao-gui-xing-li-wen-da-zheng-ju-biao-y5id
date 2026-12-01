from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictBool,
    StrictInt,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = "新路线替换上次航段，行李尺寸只在行李未明确更换时沿用。"
STAGE = "voyage_turn"


class TurnsValueItem(TypedDict):
    day: NotRequired[StrictInt]
    long_cm: NotRequired[StrictInt]
    new_bag: NotRequired[StrictBool]
    route: NotRequired[list[JsonValue]]
    volume: NotRequired[StrictInt]


class VoyageTurn(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    turns: list[TurnsValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (len(self.turns) <= 15):
            raise ValueError("问答不可超过十五轮")
        if not (all(t.get("day") is None or t["day"] >= 0 for t in self.turns)):
            raise ValueError("轮渡服务日不得为负")
        if not (
            all(all(leg.strip() for leg in t.get("route", [])) for t in self.turns)
        ):
            raise ValueError("有效登船航段不能为空")
        if not (all(t.get("volume") is None or t["volume"] > 0 for t in self.turns)):
            raise ValueError("旅客行李容量应为正数")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> VoyageTurn:
    try:
        return VoyageTurn.model_validate(values)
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
    model = VoyageTurn.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
