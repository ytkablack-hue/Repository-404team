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
    reverse?: boolean;
    status?: 'planned' | 'running' | 'paused' | 'waiting' | 'completed' | 'cancelled';
    start?: Vec3;
    end?: Vec3;
    containerIds?: string[];
    stops?: Array<{
        id: string;
        containerId?: string;
        objectId?: string;
        position: Vec3;
        progress: number;
        dwellSeconds?: number;
        status?: string;
        requiresApproval?: boolean;
    }>;
};
export type RouteChange = {
    routeId: string;
    previous: EnterpriseRoute | null;
    current: EnterpriseRoute | null;
    at: number;
};
//# sourceMappingURL=RouteTypes.d.ts.map