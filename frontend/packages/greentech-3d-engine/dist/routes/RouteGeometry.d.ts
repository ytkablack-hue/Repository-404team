import { CatmullRomCurve3, Vector3 } from 'three';
import type { Vec3 } from '../types/ObjectTypes';
/** Rounds road corners with a small fillet so both the line and vehicle stay in the road corridor. */
export declare function smoothRoutePoints(points: Vec3[], radius?: number, pinned?: Vec3[]): Vector3[];
export declare function createRouteCurve(points: Vec3[], pinned?: Vec3[]): CatmullRomCurve3 | null;
//# sourceMappingURL=RouteGeometry.d.ts.map