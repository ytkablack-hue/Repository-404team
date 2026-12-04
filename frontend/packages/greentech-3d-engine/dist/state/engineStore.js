import { createStore } from 'zustand/vanilla';
export function createEngineStore(initial = null) {
    return createStore((set) => ({ enterprise: initial, selected: null, hovered: null, running: false, speedMultiplier: 1, routeVisibility: {},
        setEnterprise: data => set(state => ({ enterprise: data, routeVisibility: Object.fromEntries(data.routes.map(route => [route.id, state.routeVisibility[route.id] ?? route.visible !== false])) })),
        select: selected => set({ selected }), hover: hovered => set({ hovered }), setRunning: running => set({ running }),
        setSpeed: speedMultiplier => { if (!Number.isFinite(speedMultiplier) || speedMultiplier < 0)
            throw new RangeError('Speed multiplier must be non-negative'); set({ speedMultiplier }); },
        setRouteVisible: (id, visible) => set(s => ({ routeVisibility: { ...s.routeVisibility, [id]: visible } })),
        replaceRoute: (routeId, route) => set(s => { if (!s.enterprise)
            return s; const routes = s.enterprise.routes.filter(r => r.id !== routeId); if (route)
            routes.push(route); return { enterprise: { ...s.enterprise, routes } }; })
    }));
}
//# sourceMappingURL=engineStore.js.map