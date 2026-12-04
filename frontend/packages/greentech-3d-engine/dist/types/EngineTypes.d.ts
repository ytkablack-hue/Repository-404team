import type { BuildingObject, ContainerObject, RoadObject, TruckObject, Vec3, ZoneObject } from './ObjectTypes';
import type { EnterpriseRoute } from './RouteTypes';
import type { SimulationEvent } from './SimulationTypes';
import type { VehicleAnimationState } from './ObjectTypes';
import type { CityLayout, SpatialAnchor } from '../world/CityTypes';
export type EngineObjectRecord = ContainerObject | TruckObject | BuildingObject | ZoneObject | RoadObject;
export type EnterpriseSceneData = {
    id: string;
    name: string;
    units: 'meters';
    origin: Vec3;
    environmentSeed?: number;
    cityLayout?: CityLayout | null;
    mapBounds?: {
        radius: number;
    };
    industrialSite?: SpatialAnchor;
    containers: ContainerObject[];
    trucks: TruckObject[];
    buildings: BuildingObject[];
    roads: RoadObject[];
    loadingPoints: ZoneObject[];
    unloadingPoints: ZoneObject[];
    routes: EnterpriseRoute[];
    vegetation?: Array<{
        id: string;
        position: Vec3;
        scale?: number;
    }>;
};
export type ObjectSelection = {
    id: string;
    type: EngineObjectRecord['type'];
    data: EngineObjectRecord;
};
export type EngineEventMap = {
    'object-select': ObjectSelection | null;
    'object-hover': ObjectSelection | null;
    'scene-update': EnterpriseSceneData;
    'route-change': {
        routeId: string;
        route: EnterpriseRoute | null;
    };
    'simulation-event': SimulationEvent;
    'simulation-result': unknown;
    'route-completed': {
        routeId: string;
        vehicleId: string;
    };
    'route-stop': {
        routeId: string;
        vehicleId: string;
        stopId: string;
    };
    'vehicle-animation-state': {
        vehicleId: string;
        previous: VehicleAnimationState;
        state: VehicleAnimationState;
    };
    'asset-error': {
        assetId: string;
        error: unknown;
    };
    'camera-focus': {
        id: string;
        position: Vec3;
    };
    'engine-dispose': undefined;
};
export type EngineModule = {
    id: string;
    version?: string;
    initialize(engine: import('../core/Engine').Engine): void | Promise<void>;
    dispose?(): void | Promise<void>;
};
export type AssetDefinition = {
    id: string;
    url: string;
    kind: 'gltf' | 'texture';
    replaceable?: boolean;
};
//# sourceMappingURL=EngineTypes.d.ts.map