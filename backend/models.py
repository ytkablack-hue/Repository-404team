from typing import Annotated, Literal
from math import fsum, isfinite

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ID = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Positive = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
Limit = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
Fill = Annotated[float, Field(strict=True, ge=0, le=100, allow_inf_nan=False)]
MAX_FREE_POINTS = 200


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Point(Model):
    id: ID
    name: ID
    material: ID
    fill: Fill
    mass: Positive
    time: Positive


class Truck(Model):
    id: ID
    mass_limit: Limit
    time_limit: Limit
    available: bool = True


class CompletedVisit(Model):
    point_id: ID
    truck_id: ID
    mass: Positive
    time: Positive
    fill: Fill
    sequence: Annotated[int, Field(strict=True, gt=0)]


class Shift(Model):
    points: list[Point]
    trucks: Annotated[list[Truck], Field(min_length=1, max_length=8)]
    completed: list[CompletedVisit] = Field(default_factory=list)
    version: Annotated[int, Field(strict=True, ge=0)] = 0

    @model_validator(mode="after")
    def check_ids(self):
        # JSON output uses finite doubles; reject aggregate overflow at input,
        # rather than losing the last correct state during serialization.
        for field in ("mass", "time"):
            try:
                total = fsum(getattr(item, field) for item in [*self.points, *self.completed])
            except OverflowError:
                total = float("inf")
            if not isfinite(total):
                raise ValueError(f"points/completed.{field}: total exceeds supported finite range")
        for field in ("points", "trucks"):
            ids = [item.id for item in getattr(self, field)]
            if len(ids) != len(set(ids)):
                raise ValueError(f"{field}: duplicate ID")
        seen, sequences = set(), set()
        for visit in self.completed:
            if visit.point_id not in {p.id for p in self.points}:
                raise ValueError(f"completed: unknown point {visit.point_id}")
            if visit.truck_id not in {t.id for t in self.trucks}:
                raise ValueError(f"completed: unknown truck {visit.truck_id}")
            if visit.point_id in seen or visit.sequence in sequences:
                raise ValueError("completed: duplicate point or sequence")
            seen.add(visit.point_id)
            sequences.add(visit.sequence)
        free = [p.id for p in self.points if p.id not in seen]
        if len(free) > MAX_FREE_POINTS:
            raise ValueError(f"points: planning supports at most {MAX_FREE_POINTS} uncompleted points; got {len(free)}. Remove/defer extra points before saving.")
        return self


class CompleteRequest(Model):
    version: Annotated[int, Field(strict=True, ge=0)]
    point_id: ID
    truck_id: ID
    actual_mass: Positive | None = None
    actual_time: Positive | None = None


class ResetRequest(Model):
    version: Annotated[int, Field(strict=True, ge=0)]
    mode: Literal["single", "fleet"] = "single"


class RecoveryRequest(Model):
    version: Annotated[int, Field(strict=True, ge=0)]
