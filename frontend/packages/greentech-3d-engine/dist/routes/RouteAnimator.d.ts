import { Vector3 } from 'three';
import type { EnterpriseRoute } from '../types/RouteTypes';
export type RoutePose = {
    position: Vector3;
    tangent: Vector3;
    progress: number;
    speedMps: number;
    steeringAngle: number;
    completed: boolean;
    stopReached?: string;
};
/** Delta-time vehicle motion with braking, scheduled service dwell, and route hot-swapping. */
export declare class RouteAnimator {
    private route;
    private curve;
    private progress;
    private running;
    private speedMultiplier;
    private speedMps;
    private stopIndex;
    private stopProgressValues;
    private dwellLeft;
    private ended;
    private waitingForApproval;
    private previousPosition;
    private blendLeft;
    private readonly blendDuration;
    private lastYaw;
    private steeringAngle;
    constructor(route?: EnterpriseRoute);
    setRoute(route: EnterpriseRoute | null): void;
    setRunning(running: boolean): void;
    setSpeedMultiplier(speed: number): void;
    tick(deltaSeconds: number, speedLimit?: number): RoutePose | null;
    private sample;
}
//# sourceMappingURL=RouteAnimator.d.ts.map