import { Vector3, type Camera } from 'three';
import type { Vec3 } from '../types/ObjectTypes';
export type OrbitControlLike = {
    target: Vector3;
    update: () => void;
};
export declare class CameraManager {
    private camera;
    private controls?;
    private initialPosition;
    private initialTarget;
    constructor(camera: Camera, controls?: OrbitControlLike | undefined);
    focus(position: Vec3, distance?: number): void;
    reset(): void;
    setPosition(position: Vec3): void;
    get position(): Vec3;
}
//# sourceMappingURL=CameraManager.d.ts.map