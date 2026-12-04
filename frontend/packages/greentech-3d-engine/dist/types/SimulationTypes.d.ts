import type { ContainerObject, RoadObject, TruckObject } from './ObjectTypes';
import type { VehicleAnimationCommand } from '../simulation/VehicleAnimationController';
export type SimulationEvent = {
    type: 'vehicle-animation';
    vehicleId: string;
    command: VehicleAnimationCommand;
    containerId?: string;
} | {
    type: 'traffic-delay';
    roadId: string;
    delayMinutes: number;
    affectedPointIds?: string[];
} | {
    type: 'road-availability';
    roadId: string;
    available: boolean;
} | {
    type: 'vehicle-failure';
    vehicleId: string;
    reason?: string;
} | {
    type: 'vehicle-restored';
    vehicleId: string;
} | {
    type: 'container-fill';
    containerId: string;
    fillPercent: number;
};
export type SimulationEventResult = {
    event: SimulationEvent;
    accepted: boolean;
    plan?: unknown;
    message?: string;
};
export type SimulationSnapshot = {
    trucks: TruckObject[];
    containers: ContainerObject[];
    roads: RoadObject[];
    running: boolean;
};
//# sourceMappingURL=SimulationTypes.d.ts.map