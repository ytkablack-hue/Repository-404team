export type ObjectKind = 'container' | 'truck' | 'building' | 'loading-point' | 'unloading-point' | 'road';
export type MaterialKind = 'paper' | 'plastic' | 'glass' | 'metal' | 'mixed' | string;
export type FillBand = 'low' | 'medium' | 'high' | 'critical';
export type VehicleStatus = 'available' | 'assigned' | 'driving' | 'loading' | 'unloading' | 'broken' | 'unavailable';
export type VehicleAnimationState = 'IDLE' | 'DRIVING' | 'APPROACHING_CONTAINER' | 'STOPPING' | 'SERVICING' | 'LOADING' | 'RETURNING_TO_ROUTE' | 'FAILED' | 'COMPLETED';
export type Vec3 = {
    x: number;
    y: number;
    z: number;
};
export type SceneObjectBase = {
    id: string;
    position: Vec3;
    rotation?: number;
    visible?: boolean;
    name?: string;
};
export type ContainerObject = SceneObjectBase & {
    type: 'container';
    material: MaterialKind;
    capacityKg: number | null;
    estimatedMassKg?: number;
    tripMinutes?: number;
    fillPercent: number;
    priority: number;
    status: 'idle' | 'scheduled' | 'collecting' | 'serviced' | 'blocked';
    lastServicedAt?: string;
    history?: Array<{
        at: string;
        event: string;
        fillPercent?: number;
    }>;
};
export type TruckObject = SceneObjectBase & {
    type: 'truck';
    vehicleType?: string;
    capacityKg: number;
    loadKg: number | null;
    status: VehicleStatus;
    routeId?: string;
    assignedPointIds?: string[];
    serviceContainerId?: string;
    speedMps: number;
    progress?: number;
    active?: boolean;
    animationState?: VehicleAnimationState;
};
export type BuildingObject = SceneObjectBase & {
    type: 'building';
    width: number;
    height: number;
    depth: number;
    kind: 'factory' | 'warehouse' | 'office' | 'other';
};
export type RoadObject = {
    id: string;
    type: 'road';
    points: Vec3[];
    width: number;
    available: boolean;
    delayMinutes?: number;
};
export type ZoneObject = SceneObjectBase & {
    type: 'loading-point' | 'unloading-point';
    label?: string;
};
export type SelectableObject = ContainerObject | TruckObject | BuildingObject | ZoneObject | RoadObject;
//# sourceMappingURL=ObjectTypes.d.ts.map