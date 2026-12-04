export function validateSceneData(data) {
    if (!data.id.trim() || !data.name.trim())
        throw new Error('Scene id and name are required');
    if (data.units !== 'meters')
        throw new Error('Scene coordinates must use meters');
    if (![data.origin.x, data.origin.y, data.origin.z].every(Number.isFinite))
        throw new Error('Scene origin has invalid coordinates');
    const ids = new Set();
    const add = (id) => { if (!id.trim())
        throw new Error('Object IDs cannot be empty'); if (ids.has(id))
        throw new Error(`Duplicate scene object ID: ${id}`); ids.add(id); };
    const vector = (p, id) => { if (![p.x, p.y, p.z].every(Number.isFinite))
        throw new Error(`Object ${id} has invalid coordinates`); };
    for (const p of data.containers) {
        add(p.id);
        vector(p.position, p.id);
        if (p.capacityKg !== null && (p.capacityKg < 0 || !Number.isFinite(p.capacityKg)))
            throw new Error(`Container ${p.id} has invalid capacity`);
        if (p.fillPercent < 0 || p.fillPercent > 100 || !Number.isFinite(p.fillPercent))
            throw new Error(`Container ${p.id} fill must be within 0–100%`);
    }
    for (const v of data.trucks) {
        add(v.id);
        vector(v.position, v.id);
        if (!Number.isFinite(v.capacityKg) || v.capacityKg < 0 || (v.loadKg !== null && (!Number.isFinite(v.loadKg) || v.loadKg < 0)) || !Number.isFinite(v.speedMps) || v.speedMps < 0)
            throw new Error(`Vehicle ${v.id} has invalid metrics`);
    }
    for (const b of data.buildings) {
        add(b.id);
        vector(b.position, b.id);
        if ([b.width, b.height, b.depth].some(n => !Number.isFinite(n) || n <= 0))
            throw new Error(`Building ${b.id} has invalid dimensions`);
    }
    for (const r of data.roads) {
        add(r.id);
        if (r.width <= 0 || r.points.length < 2)
            throw new Error(`Road ${r.id} requires positive width and at least 2 points`);
        r.points.forEach(p => vector(p, r.id));
    }
    for (const z of [...data.loadingPoints, ...data.unloadingPoints]) {
        add(z.id);
        vector(z.position, z.id);
    }
    const routeIds = new Set();
    for (const route of data.routes) {
        if (!route.id.trim() || !route.vehicleId.trim())
            throw new Error('Route and vehicle IDs are required');
        if (routeIds.has(route.id))
            throw new Error(`Duplicate route ID: ${route.id}`);
        routeIds.add(route.id);
        if (!data.trucks.some(truck => truck.id === route.vehicleId))
            throw new Error(`Route ${route.id} refers to unknown vehicle ${route.vehicleId}`);
        if (route.points.length < 2)
            throw new Error(`Route ${route.id} requires at least 2 waypoints`);
        route.points.forEach(p => vector(p, route.id));
    }
}
export function fillBand(fillPercent) {
    if (!Number.isFinite(fillPercent) || fillPercent < 0 || fillPercent > 100)
        throw new RangeError('Fill must be within 0–100%');
    return fillPercent >= 95 ? 'critical' : fillPercent >= 85 ? 'high' : fillPercent >= 50 ? 'medium' : 'low';
}
//# sourceMappingURL=Validation.js.map