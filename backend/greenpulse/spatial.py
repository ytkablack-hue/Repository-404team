"""Stable backend-owned coordinates for the current generated GREENPULSE yard."""
import random
import zlib
from typing import Iterable, TypeVar

from .models import PointIn, VehicleIn

SpatialModel = TypeVar("SpatialModel", PointIn, VehicleIn)


def _generated_position(kind: str, object_id: str, index: int, seed: int) -> tuple[float, float, float, float]:
    object_seed = (seed ^ zlib.crc32(object_id.encode("utf-8"))) & 0xFFFFFFFF
    randomizer = random.Random(object_seed)
    if kind == "container":
        # Свободная часть огороженного двора (x -18..18, z -16..-3): склад, погрузка и стоянка машин — южнее.
        # Сетка 2.6 м; лишние точки — рядами севернее забора двора, а не на дорогах внутри двора.
        cols, rows, step = 14, 6, 2.6
        if index < cols * rows:
            column, row = index % cols, index // cols
            x = -16.9 + column * step
            z = -15.5 + row * step
        else:
            extra = index - cols * rows
            column, row = extra % 16, extra // 16
            x = -19.5 + column * step
            z = -21.5 - row * step
        x += randomizer.uniform(-0.15, 0.15)
        z += randomizer.uniform(-0.15, 0.15)
        rotation = randomizer.choice((0.0, 0.0, 0.0, 1.57079632679))
    else:
        # Slots ordered by distance to the east exit; the column next to the warehouse (x=2) is not used:
        # a truck parked there is stopped by collision avoidance against the warehouse wall.
        parking = [(14.0, 12.0), (10.0, 12.0), (6.0, 12.0), (14.0, 7.0),
                   (10.0, 7.0), (6.0, 7.0), (14.0, 9.5), (10.0, 9.5)]
        x, z = parking[index % len(parking)]
        x += randomizer.uniform(-0.12, 0.12)
        z += randomizer.uniform(-0.12, 0.12)
        rotation = randomizer.uniform(-0.08, 0.08)
    return round(x, 3), 0.0, round(z, 3), round(rotation, 5)


def ensure_generated_positions(items: Iterable[SpatialModel], kind: str, seed: int) -> list[SpatialModel]:
    ordered = sorted(items, key=lambda item: item.id)
    result: list[SpatialModel] = []
    for index, item in enumerate(ordered):
        generated = item.metadata.get("coordinate_source") == "generated"
        missing = item.x is None or item.y is None or item.z is None
        layout_version = 4 if kind == "truck" else 2
        stale = generated and (item.metadata.get("world_seed") != seed or item.metadata.get("coordinate_layout_version", 1) != layout_version)
        if not (missing or stale):
            result.append(item)
            continue
        x, y, z, rotation = _generated_position(kind, item.id, index, seed)
        metadata = {**item.metadata, "coordinate_source": "generated", "world_seed": seed, "coordinate_layout_version": layout_version}
        result.append(item.model_copy(update={"x": x, "y": y, "z": z, "rotation": rotation, "metadata": metadata}))
    return result


def site_descriptor(seed: int) -> dict:
    return {
        "id": "greentech-site",
        "type": "industrial-site",
        "x": 0.0,
        "y": 0.0,
        "z": 0.0,
        "rotation": 0.0,
        "metadata": {"asset": "/3d-assets/environment/industrial_site.glb", "world_seed": seed},
    }
