const motions = new WeakMap();
export function publishRouteMotion(engine, routeId, motion) { let current = motions.get(engine); if (!current) {
    current = new Map();
    motions.set(engine, current);
} current.set(routeId, motion); }
export function readRouteMotion(engine, routeId) { return motions.get(engine)?.get(routeId) ?? { progress: 0, speedMps: 0 }; }
//# sourceMappingURL=RouteMotionStore.js.map