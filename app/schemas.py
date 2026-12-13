"""The JSON shapes the API accepts (Request) and returns (Response)."""

from pydantic import BaseModel, ConfigDict, Field


class NodeRequest(BaseModel):
    # Remove spaces around text before checking it, so "  " counts as empty.
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)


class NodeResponse(BaseModel):
    # Lets FastAPI build this from a database object, not only from a dict.
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class EdgeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    source: str = Field(min_length=1, max_length=255)
    destination: str = Field(min_length=1, max_length=255)
    # gt=0: must be above zero. strict: a number, not "12.5" or true.
    latency: float = Field(gt=0, strict=True, allow_inf_nan=False)


class EdgeResponse(BaseModel):
    id: int
    source: str
    destination: str
    latency: float


class RouteRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    source: str = Field(min_length=1, max_length=255)
    destination: str = Field(min_length=1, max_length=255)


class RouteResponse(BaseModel):
    total_latency: float
    path: list[str]


class HistoryResponse(BaseModel):
    id: int
    source: str
    destination: str
    total_latency: float | None
    path: list[str]
    created_at: str
