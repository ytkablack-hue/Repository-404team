from pydantic import BaseModel, Field, ConfigDict

class PointIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=100)
    material: str = Field(min_length=1, max_length=50)
    fill_percent: float = Field(ge=0, le=100)
    mass_kg: float = Field(ge=0)
    trip_minutes: float = Field(ge=0)
    urgent: bool | None = None

class VehicleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=40)
    max_mass_kg: float = Field(ge=0)
    max_minutes: float = Field(ge=0)
    available: bool = True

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
