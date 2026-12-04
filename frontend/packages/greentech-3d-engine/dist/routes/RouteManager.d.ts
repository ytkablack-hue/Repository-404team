import type { EnterpriseRoute, RouteChange } from '../types/RouteTypes';
export declare class RouteManager {
    private onChange?;
    private routes;
    constructor(onChange?: ((change: RouteChange) => void) | undefined);
    setRoutes(routes: EnterpriseRoute[]): void;
    updateRoute(routeId: string, route: EnterpriseRoute | null): void;
    get(routeId: string): EnterpriseRoute | undefined;
    list(): EnterpriseRoute[];
    clear(): void;
}
//# sourceMappingURL=RouteManager.d.ts.map