import { Vector3 } from 'three';
import type { EnterpriseRoute } from '../types/RouteTypes';
export type RoutePose = {
    position: Vector3;
    tangent: Vector3;
    progress: number;
};
export declare class RouteAnimator {
    private route;
    private curve;
    private progress;
    private running;
    private speedMultiplier;
    private speedFactor;
    private previousPosition;
    private blendLeft;
    private readonly blendDuration;
    constructor(route?: EnterpriseRoute);
    setRoute(route: EnterpriseRoute | null): void;
    setRunning(running: boolean): void;
    setSpeedMultiplier(speed: number): void;
    tick(deltaSeconds: number): RoutePose | null;
    private sample;
}
//# sourceMappingURL=RouteAnimator.d.ts.map