export class RouteManager {
    constructor(onChange) {
        this.onChange = onChange;
        this.routes = new Map();
    }
    setRoutes(routes) { const next = new Map(routes.map(route => [route.id, route])); for (const [id, route] of next) {
        const previous = this.routes.get(id) ?? null;
        if (previous !== route)
            this.onChange?.({ routeId: id, previous, current: route, at: Date.now() });
    } for (const [id, previous] of this.routes)
        if (!next.has(id))
            this.onChange?.({ routeId: id, previous, current: null, at: Date.now() }); this.routes = next; }
    updateRoute(routeId, route) { const previous = this.routes.get(routeId) ?? null; if (route)
        this.routes.set(routeId, route);
    else
        this.routes.delete(routeId); this.onChange?.({ routeId, previous, current: route, at: Date.now() }); }
    get(routeId) { return this.routes.get(routeId); }
    list() { return [...this.routes.values()]; }
    clear() { for (const route of this.routes.values())
        this.onChange?.({ routeId: route.id, previous: route, current: null, at: Date.now() }); this.routes.clear(); }
}
//# sourceMappingURL=RouteManager.js.map