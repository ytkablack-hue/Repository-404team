export class TrafficSimulation {
    static delay(road, delayMinutes) { if (!Number.isFinite(delayMinutes) || delayMinutes < 0)
        throw new RangeError('Traffic delay must be non-negative'); return { ...road, delayMinutes: (road.delayMinutes ?? 0) + delayMinutes }; }
    static setAvailability(road, available) { return { ...road, available }; }
}
//# sourceMappingURL=TrafficSimulation.js.map