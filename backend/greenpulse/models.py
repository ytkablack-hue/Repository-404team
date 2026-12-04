from typing import Any, Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

class PointIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=100)
    material: str = Field(min_length=1, max_length=50)
    fill_percent: float = Field(ge=0, le=100)
    mass_kg: float = Field(ge=0)
    trip_minutes: float = Field(ge=0)
    urgent: bool | None = None
    x: float | None = Field(default=None, allow_inf_nan=False)
    y: float | None = Field(default=None, allow_inf_nan=False)
    z: float | None = Field(default=None, allow_inf_nan=False)
    rotation: float = Field(default=0, allow_inf_nan=False)
    type: str = "container"
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_position(self):
        coordinates = (self.x, self.y, self.z)
        if any(value is not None for value in coordinates) and not all(value is not None for value in coordinates):
            raise ValueError("x, y and z must be supplied together")
        if self.type != "container":
            raise ValueError("Point type must be 'container'")
        return self

class VehicleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=40)
    max_mass_kg: float = Field(ge=0)
    max_minutes: float = Field(ge=0)
    available: bool = True
    x: float | None = Field(default=None, allow_inf_nan=False)
    y: float | None = Field(default=None, allow_inf_nan=False)
    z: float | None = Field(default=None, allow_inf_nan=False)
    rotation: float = Field(default=0, allow_inf_nan=False)
    type: str = "truck"
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_position(self):
        coordinates = (self.x, self.y, self.z)
        if any(value is not None for value in coordinates) and not all(value is not None for value in coordinates):
            raise ValueError("x, y and z must be supplied together")
        if self.type != "truck":
            raise ValueError("Vehicle type must be 'truck'")
        return self


class SpatialInstanceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=120)
    type: str = Field(min_length=1, max_length=40)
    x: float = Field(allow_inf_nan=False)
    y: float = Field(allow_inf_nan=False)
    z: float = Field(allow_inf_nan=False)
    rotation: float = Field(default=0, allow_inf_nan=False)
    sx: float = Field(gt=0, allow_inf_nan=False)
    sy: float = Field(gt=0, allow_inf_nan=False)
    sz: float = Field(gt=0, allow_inf_nan=False)
    color: str = Field(min_length=1, max_length=32)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CityLayoutIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seed: int = Field(ge=0, le=4294967295)
    bounds_radius: float = Field(gt=100, le=1000, allow_inf_nan=False)
    roads: list[SpatialInstanceIn]
    sidewalks: list[SpatialInstanceIn]
    buildings: list[SpatialInstanceIn]
    parks: list[SpatialInstanceIn]
    tree_trunks: list[SpatialInstanceIn]
    tree_crowns: list[SpatialInstanceIn]
    lamps: list[SpatialInstanceIn]

    @model_validator(mode="after")
    def validate_unique_ids(self):
        ids = [item.id for field in ("roads", "sidewalks", "buildings", "parks", "tree_trunks", "tree_crowns", "lamps") for item in getattr(self, field)]
        if len(ids) != len(set(ids)):
            raise ValueError("World object IDs must be unique")
        return self

class LimitsIn(BaseModel):
    vehicle_id: str
    max_mass_kg: float = Field(ge=0)
    max_minutes: float = Field(ge=0)

class CompleteTripIn(BaseModel):
    point_id: str
    vehicle_id: str
    actual_mass_kg: float | None = Field(default=None, ge=0)
    actual_minutes: float | None = Field(default=None, ge=0)

class BreakdownIn(BaseModel):
    vehicle_id: str
    new_max_minutes: float = Field(ge=0)

class TrafficDelayIn(BaseModel):
    point_ids: list[str] = Field(min_length=1)
    delay_minutes: float = Field(gt=0, le=240)

class RouteStatusIn(BaseModel):
    status: Literal["planned", "running", "paused", "waiting", "completed", "cancelled"]
