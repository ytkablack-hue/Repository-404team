import { industrialYardColliders } from '../world/IndustrialYardLayout';
const worlds = new WeakMap();
/** The same oriented rectangle drives both the visible outline and collision checks. */
export function vehicleFootprint(type, center = { x: 0, z: 0 }, heading = { x: 0, z: 1 }) {
    const model = type?.toLowerCase() ?? '', length = model.includes('large') || model.includes('heavy') ? 4.9 : model.includes('compact') || model.includes('small') ? 3.25 : 4.15, width = model.includes('large') || model.includes('heavy') ? 2.05 : model.includes('compact') || model.includes('small') ? 1.48 : 1.82;
    const magnitude = Math.hypot(heading.x, heading.z) || 1, forward = { x: heading.x / magnitude, z: heading.z / magnitude }, side = { x: forward.z, z: -forward.x };
    const point = (forwardDistance, sideDistance) => ({ x: center.x + forward.x * forwardDistance + side.x * sideDistance, z: center.z + forward.z * forwardDistance + side.z * sideDistance });
    return { length, width, polygon: [point(length / 2, -width / 2), point(length / 2, width / 2), point(-length / 2, width / 2), point(-length / 2, -width / 2)] };
}
export function registerVehiclePosition(engine, id, position, heading = { x: 0, z: 1 }, type) {
    const world = getWorld(engine);
    world.vehicles.set(id, { position: { ...position }, heading: { ...heading }, type, footprint: vehicleFootprint(type, position, heading) });
}
export function unregisterVehiclePosition(engine, id) { worlds.get(engine)?.vehicles.delete(id); }
/** Caps forward speed before polygon contact. At shared junctions, lower ID has stable priority. */
export function collisionSpeedLimit(engine, id, position, heading, type) {
    const world = getWorld(engine), self = world.vehicles.get(id), footprint = self?.footprint ?? vehicleFootprint(type, position, heading), forward = normalize(heading), side = { x: forward.z, z: -forward.x };
    let limit = Infinity, obstacleId;
    for (const collider of world.staticColliders) {
        const speed = approachSpeedLimit(position, footprint.polygon, collider.polygon, forward, side);
        if (speed < limit) {
            limit = speed;
            obstacleId = collider.id;
        }
    }
    for (const [otherId, other] of world.vehicles) {
        if (otherId === id)
            continue;
        const speed = approachSpeedLimit(position, footprint.polygon, other.footprint.polygon, forward, side), centerDistance = Math.hypot(other.position.x - position.x, other.position.z - position.z), crossingOrHeadOn = Math.abs(dot(forward, normalize(other.heading))) < .72 || dot(forward, normalize(other.heading)) < -.72;
        const yieldToOther = crossingOrHeadOn && centerDistance < footprint.length + other.footprint.length && id.localeCompare(otherId) > 0;
        const safeSpeed = yieldToOther ? 0 : speed;
        if (safeSpeed < limit) {
            limit = safeSpeed;
            obstacleId = otherId;
        }
    }
    if (!Number.isFinite(limit))
        return { speed: Infinity, blocked: false };
    return { speed: limit, obstacleId, blocked: limit < .08 };
}
function getWorld(engine) {
    let world = worlds.get(engine);
    if (!world) {
        world = { scene: null, staticColliders: [], vehicles: new Map() };
        worlds.set(engine, world);
    }
    const scene = engine.getEnterprise();
    if (scene !== world.scene) {
        world.scene = scene;
        world.staticColliders = scene ? buildColliders(scene) : [];
        for (const vehicle of scene?.trucks ?? [])
            if (!world.vehicles.has(vehicle.id)) {
                const heading = { x: Math.sin(vehicle.rotation ?? 0), z: Math.cos(vehicle.rotation ?? 0) };
                registerVehiclePosition(engine, vehicle.id, vehicle.position, heading, vehicle.vehicleType);
            }
    }
    return world;
}
function buildColliders(scene) {
    const result = [];
    for (const building of scene.cityLayout?.buildings ?? [])
        result.push(boxPolygon(building.id, building.x, building.z, building.sx, building.sz, building.rotation));
    for (const tree of scene.cityLayout?.tree_trunks ?? [])
        result.push(boxPolygon(tree.id, tree.x, tree.z, Math.max(tree.sx, .35), Math.max(tree.sz, .35), tree.rotation));
    for (const lamp of scene.cityLayout?.lamps ?? [])
        result.push(boxPolygon(lamp.id, lamp.x, lamp.z, Math.max(lamp.sx, .18), Math.max(lamp.sz, .18), lamp.rotation));
    for (const building of scene.buildings)
        result.push(boxPolygon(building.id, building.position.x, building.position.z, building.width, building.depth, building.rotation));
    for (const container of scene.containers)
        result.push(boxPolygon(container.id, container.position.x, container.position.z, 1.35, 1.05, container.rotation));
    for (const item of industrialYardColliders(scene.industrialSite))
        result.push(boxPolygon(item.id, item.x, item.z, item.width, item.depth, item.rotation));
    return result;
}
function boxPolygon(id, x, z, width, depth, rotation = 0) { const c = Math.cos(rotation), s = Math.sin(rotation); return { id, polygon: [[-width / 2, -depth / 2], [width / 2, -depth / 2], [width / 2, depth / 2], [-width / 2, depth / 2]].map(([lx, lz]) => ({ x: x + lx * c + lz * s, z: z - lx * s + lz * c })) }; }
function approachSpeedLimit(position, body, obstacle, forward, side) {
    const relative = obstacle.map(point => ({ x: point.x - position.x, z: point.z - position.z })), along = project(relative, forward), across = project(relative, side), bodyForward = project(body.map(point => ({ x: point.x - position.x, z: point.z - position.z })), forward), bodySide = project(body.map(point => ({ x: point.x - position.x, z: point.z - position.z })), side), front = Math.max(...bodyForward), rear = Math.min(...bodyForward), halfWidth = (Math.max(...bodySide) - Math.min(...bodySide)) / 2;
    const gap = Math.min(...along) - front, lateralGap = Math.max(Math.min(...across) - halfWidth, Math.min(...bodySide) - Math.max(...across));
    if (lateralGap > 0 || Math.max(...along) < rear - .15)
        return Infinity;
    return Math.sqrt(2 * 4.6 * Math.max(0, gap - .18));
}
function project(points, axis) { return points.map(point => dot(point, axis)); }
function normalize(vector) { const magnitude = Math.hypot(vector.x, vector.z) || 1; return { x: vector.x / magnitude, z: vector.z / magnitude }; }
function dot(a, b) { return a.x * b.x + a.z * b.z; }
//# sourceMappingURL=CollisionAvoidance.js.map