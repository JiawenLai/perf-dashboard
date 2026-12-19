from pydantic import BaseModel, ConfigDict, Field, StrictBool


class FocusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    benchmark_id: str = Field(min_length=1)
    focused: StrictBool


class RunFocus(BaseModel):
    benchmark_ids: list[str]
