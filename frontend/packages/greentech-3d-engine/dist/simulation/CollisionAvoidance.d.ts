import type { Engine } from '../core/Engine';
import type { Vec3 } from '../types/ObjectTypes';
export type FootprintPoint = {
    x: number;
    z: number;
};
export type VehicleFootprint = {
    length: number;
    width: number;
    polygon: FootprintPoint[];
};
/** The same oriented rectangle drives both the visible outline and collision checks. */
export declare function vehicleFootprint(type?: string, center?: FootprintPoint, heading?: FootprintPoint): VehicleFootprint;
export declare function registerVehiclePosition(engine: Engine, id: string, position: Vec3, heading?: FootprintPoint, type?: string): void;
export declare function unregisterVehiclePosition(engine: Engine, id: string): void;
/** Caps forward speed before polygon contact. At shared junctions, lower ID has stable priority. */
export declare function collisionSpeedLimit(engine: Engine, id: string, position: Vec3, heading: FootprintPoint, type?: string): {
    speed: number;
    obstacleId?: string;
    blocked: boolean;
};
//# sourceMappingURL=CollisionAvoidance.d.ts.map