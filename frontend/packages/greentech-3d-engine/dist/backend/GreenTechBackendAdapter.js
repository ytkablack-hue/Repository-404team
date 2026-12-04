export class GreenTechBackendAdapter {
    constructor(baseUrl = 'http://localhost:8000/api', fetcher = fetch) {
        this.baseUrl = baseUrl;
        this.fetcher = fetcher;
    }
    async loadOperations() { const [points, vehicles, shift] = await Promise.all([this.get('/points'), this.get('/vehicles'), this.get('/shift')]); return { points, vehicles, shift }; }
    mapToScene(snapshot, sceneId, sceneName, coordinates, supplement = { buildings: [], roads: [], loadingPoints: [], unloadingPoints: [], routes: [] }) {
        const unplacedIds = [];
        const containers = snapshot.points.flatMap(point => { const position = coordinates[point.id]; if (!position) {
            unplacedIds.push(point.id);
            return [];
        } const completed = snapshot.shift.completed.some(item => item.point_id === point.id); return [{ id: point.id, name: point.name, type: 'container', position, material: point.material, capacityKg: null, estimatedMassKg: point.mass_kg, tripMinutes: point.trip_minutes, fillPercent: point.fill_percent, priority: point.fill_percent >= 85 ? 1 : 0, status: completed ? 'serviced' : 'idle' }]; });
        const trucks = snapshot.vehicles.flatMap(vehicle => { const position = coordinates[vehicle.id]; if (!position) {
            unplacedIds.push(vehicle.id);
            return [];
        } const status = vehicle.available ? 'available' : 'unavailable'; return [{ id: vehicle.id, type: 'truck', position, capacityKg: vehicle.max_mass_kg, loadKg: null, vehicleType: undefined, status, speedMps: 0, active: vehicle.available }]; });
        return { scene: { id: sceneId, name: sceneName, units: 'meters', origin: { x: 0, y: 0, z: 0 }, containers, trucks, ...supplement }, unplacedIds };
    }
    optimize() { return this.post('/optimize', {}); }
    async setVehicleAvailability(vehicle, available) { return this.put(`/vehicles/${encodeURIComponent(vehicle.id)}`, { ...vehicle, available }); }
    async updateFill(pointId, fillPercent) { if (!Number.isFinite(fillPercent) || fillPercent < 0 || fillPercent > 100)
        throw new RangeError('Fill must be within 0–100%'); const points = await this.get('/points'); const updated = points.map(point => point.id === pointId ? { ...point, fill_percent: fillPercent } : point); if (!updated.some(point => point.id === pointId))
        throw new Error(`Unknown backend point: ${pointId}`); await this.put('/points', updated); }
    applyTrafficDelay(pointIds, delayMinutes) { return this.post('/simulation/traffic', { point_ids: pointIds, delay_minutes: delayMinutes }); }
    failVehicle(vehicle) { return this.setVehicleAvailability(vehicle, false).then(() => this.optimize()); }
    async get(path) { return this.request(path, { method: 'GET' }); }
    async post(path, body) { return this.request(path, { method: 'POST', body: JSON.stringify(body) }); }
    async put(path, body) { return this.request(path, { method: 'PUT', body: JSON.stringify(body) }); }
    async request(path, init) { const response = await this.fetcher(this.baseUrl + path, { ...init, headers: { 'Content-Type': 'application/json', ...(init.headers || {}) } }); if (!response.ok) {
        let reason = response.statusText;
        try {
            reason = (await response.json()).detail || reason;
        }
        catch { }
        ;
        throw new Error(`GREENPULSE API ${response.status}: ${reason}`);
    } return response.json(); }
}
//# sourceMappingURL=GreenTechBackendAdapter.js.map