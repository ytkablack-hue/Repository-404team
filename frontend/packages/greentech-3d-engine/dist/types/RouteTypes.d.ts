import type { Vec3 } from './ObjectTypes';
export type EnterpriseRoute = {
    id: string;
    vehicleId: string;
    waypointIds: string[];
    points: Vec3[];
    color?: string;
    visible?: boolean;
    speedMps?: number;
    progress?: number;
    loop?: boolean;
};
export type RouteChange = {
    routeId: string;
    previous: EnterpriseRoute | null;
    current: EnterpriseRoute | null;
    at: number;
};
//# sourceMappingURL=RouteTypes.d.ts.map