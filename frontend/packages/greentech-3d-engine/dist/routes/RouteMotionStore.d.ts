import type { Engine } from '../core/Engine';
export type RouteMotion = {
    progress: number;
    speedMps: number;
};
export declare function publishRouteMotion(engine: Engine, routeId: string, motion: RouteMotion): void;
export declare function readRouteMotion(engine: Engine, routeId: string): RouteMotion;
//# sourceMappingURL=RouteMotionStore.d.ts.map