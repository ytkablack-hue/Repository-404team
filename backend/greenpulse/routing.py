"""Road-network route geometry derived from the backend-owned city layout."""
from __future__ import annotations

import heapq
import math
from typing import Any

Point2 = tuple[float, float]


def build_routes(assignments: dict[str, list[str]], vehicles: list[Any], points: list[Any], layout: dict | None, statuses: dict[str, str] | None = None) -> list[dict]:
    if not layout or not layout.get("roads"):
        return []
    segments = _segments(layout["roads"])
    anchors: dict[str, tuple[Point2, Point2]] = {}
    service_positions: dict[str, tuple[float, float, float]] = {}
    objects: dict[str, Any] = {p.id: p for p in points}
    for vehicle in vehicles:
        if not assignments.get(vehicle.id):
            continue
        anchors[f"start:{vehicle.id}"] = _snap((vehicle.x, vehicle.z), segments)
        for point_id in assignments[vehicle.id]:
            point = objects.get(point_id)
            if point:
                anchors[f"stop:{vehicle.id}:{point_id}"] = _snap((point.x, point.z), segments)
                service_positions[f"stop:{vehicle.id}:{point_id}"] = _service_position(point, anchors[f"stop:{vehicle.id}:{point_id}"][0])
    graph = _build_graph(segments, anchors)
    routes = []
    for vehicle in vehicles:
        assigned = [objects[pid] for pid in assignments.get(vehicle.id, []) if pid in objects]
        if not assigned:
            continue
        start_pos = (float(vehicle.x), float(vehicle.y), float(vehicle.z))
        current_key = f"start:{vehicle.id}"
        remaining = list(assigned)
        ordered: list[Any] = []
        while remaining:
            src = anchors[current_key][1]
            distances, _ = _dijkstra(graph, src)
            chosen = min(remaining, key=lambda p: distances.get(anchors[f"stop:{vehicle.id}:{p.id}"][1], math.inf) + _distance(anchors[f"stop:{vehicle.id}:{p.id}"][0], (p.x, p.z)))
            ordered.append(chosen)
            remaining.remove(chosen)
            current_key = f"stop:{vehicle.id}:{chosen.id}"

        path: list[tuple[float, float, float]] = [start_pos]
        stop_indices: list[tuple[Any, int]] = []
        current_key = f"start:{vehicle.id}"
        for point in ordered:
            target_key = f"stop:{vehicle.id}:{point.id}"
            src_projection = anchors[current_key][1]
            dst_projection = anchors[target_key][1]
            _, previous = _dijkstra(graph, src_projection)
            graph_path = _path(previous, src_projection, dst_projection)
            _append_path(path, [(x, 0.0, z) for x, z in graph_path[1:] if graph_path])
            _append_path(path, [service_positions[target_key]])
            stop_indices.append((point, len(path) - 1))
            current_key = target_key
        src_projection = anchors[current_key][1]
        dst_projection = anchors[f"start:{vehicle.id}"][1]
        _, previous = _dijkstra(graph, src_projection)
        return_path = _path(previous, src_projection, dst_projection)
        _append_path(path, [(x, 0.0, z) for x, z in return_path[1:]])
        _append_path(path, [start_pos])
        total = sum(_distance3(a, b) for a, b in zip(path, path[1:])) or 1.0
        cumulative = 0.0
        lengths = [0.0]
        for a, b in zip(path, path[1:]):
            cumulative += _distance3(a, b)
            lengths.append(cumulative)
        stops = [{
            "id": f"{vehicle.id}-stop-{index + 1}", "container_id": point.id,
            "object_id": point.id, "position": _vec(service_positions[f"stop:{vehicle.id}:{point.id}"]),
            "progress": lengths[path_index] / total, "dwell_seconds": 2.0, "status": "planned", "requires_approval": True,
        } for index, (point, path_index) in enumerate(stop_indices)]
        route_id = f"route-{vehicle.id}"
        routes.append({
            "id": route_id, "vehicle_id": vehicle.id, "start": _vec(start_pos), "end": _vec(start_pos),
            "points": [_vec(p) for p in path], "waypoint_ids": [point.id for point in ordered],
            "container_ids": [point.id for point in ordered], "stops": stops,
            "status": (statuses or {}).get(route_id, "planned"), "speed_mps": 4.2, "loop": False,
        })
    return routes


def _segments(roads: list[dict]) -> list[dict]:
    result = []
    for road in roads:
        x, z, sx, sz = float(road["x"]), float(road["z"]), float(road["sx"]), float(road["sz"])
        horizontal = sx >= sz
        result.append({"horizontal": horizontal, "axis": z if horizontal else x,
                       "lo": (x if horizontal else z) - (sx if horizontal else sz) / 2,
                       "hi": (x if horizontal else z) + (sx if horizontal else sz) / 2,
                       "y": float(road.get("y", 0.0)), "breaks": set()})
    for index, first in enumerate(result):
        for second in result[index + 1:]:
            if first["horizontal"] == second["horizontal"]:
                if abs(first["axis"] - second["axis"]) < 0.3 and max(first["lo"], second["lo"]) <= min(first["hi"], second["hi"]) + 0.3:
                    for segment, other in ((first, second), (second, first)):
                        for value in (other["lo"], other["hi"]):
                            if segment["lo"] <= value <= segment["hi"]:
                                segment["breaks"].add(value)
                continue
            horizontal, vertical = (first, second) if first["horizontal"] else (second, first)
            px, pz = vertical["axis"], horizontal["axis"]
            if horizontal["lo"] - .3 <= px <= horizontal["hi"] + .3 and vertical["lo"] - .3 <= pz <= vertical["hi"] + .3:
                horizontal["breaks"].add(px)
                vertical["breaks"].add(pz)
    for segment in result:
        segment["breaks"].update((segment["lo"], segment["hi"]))
    return result


def _snap(anchor: Point2, segments: list[dict]) -> tuple[Point2, Point2]:
    x, z = anchor
    best: tuple[float, Point2, dict] | None = None
    for segment in segments:
        value = min(segment["hi"], max(segment["lo"], x if segment["horizontal"] else z))
        projected = (value, segment["axis"]) if segment["horizontal"] else (segment["axis"], value)
        distance = _distance(anchor, projected)
        if best is None or distance < best[0]:
            best = (distance, projected, segment)
    if best is None:
        return anchor, anchor
    _, projected, segment = best
    segment["breaks"].add(projected[0] if segment["horizontal"] else projected[1])
    return projected, projected


def _build_graph(segments: list[dict], anchors: dict[str, tuple[Point2, Point2]]) -> dict[Point2, dict[Point2, float]]:
    graph: dict[Point2, dict[Point2, float]] = {}
    for segment in segments:
        coords = sorted(segment["breaks"])
        nodes = [(value, segment["axis"]) if segment["horizontal"] else (segment["axis"], value) for value in coords]
        for node in nodes:
            graph.setdefault(node, {})
        for first, second in zip(nodes, nodes[1:]):
            distance = _distance(first, second)
            if distance:
                graph[first][second] = distance
                graph[second][first] = distance
    return graph


def _dijkstra(graph: dict[Point2, dict[Point2, float]], source: Point2) -> tuple[dict[Point2, float], dict[Point2, Point2]]:
    distances = {source: 0.0}
    previous: dict[Point2, Point2] = {}
    queue = [(0.0, source)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance != distances.get(node):
            continue
        for neighbor, weight in graph.get(node, {}).items():
            candidate = distance + weight
            if candidate < distances.get(neighbor, math.inf):
                distances[neighbor] = candidate
                previous[neighbor] = node
                heapq.heappush(queue, (candidate, neighbor))
    return distances, previous


def _path(previous: dict[Point2, Point2], source: Point2, target: Point2) -> list[Point2]:
    if source == target:
        return [source]
    if target not in previous:
        return [source, target]
    result = [target]
    while result[-1] != source:
        result.append(previous[result[-1]])
    result.reverse()
    return result


def _append_path(path: list[tuple[float, float, float]], segment: list[tuple[float, float, float]]) -> None:
    for point in segment:
        if not path or _distance3(path[-1], point) > .001:
            path.append(point)


def _vec(point: tuple[float, float, float]) -> dict[str, float]:
    return {"x": round(point[0], 3), "y": round(point[1], 3), "z": round(point[2], 3)}


def _service_position(point: Any, road: Point2) -> tuple[float, float, float]:
    """Stop beside a bin on its road approach, leaving a truck-sized clearance."""
    dx, dz = road[0] - float(point.x), road[1] - float(point.z)
    distance = math.hypot(dx, dz)
    if distance < 0.01:
        return float(point.x), float(point.y), float(point.z)
    offset = min(distance, 2.7)
    return float(point.x) + dx / distance * offset, float(point.y), float(point.z) + dz / distance * offset


def _distance(a: Point2, b: Point2) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _distance3(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return math.dist(a, b)
