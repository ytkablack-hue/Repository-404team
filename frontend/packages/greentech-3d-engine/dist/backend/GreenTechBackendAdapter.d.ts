import type { EnterpriseSceneData } from '../types/EngineTypes';
import type { Vec3 } from '../types/ObjectTypes';
import type { DispatchPlan } from './contracts';
import type { PointDto, ShiftDto, VehicleDto } from './contracts';
export type BackendSnapshot = {
    points: PointDto[];
    vehicles: VehicleDto[];
    shift: ShiftDto;
};
export type SceneSupplement = Pick<EnterpriseSceneData, 'buildings' | 'roads' | 'loadingPoints' | 'unloadingPoints' | 'routes'>;
export type SceneMapping = {
    scene: EnterpriseSceneData;
    unplacedIds: string[];
};
export declare class GreenTechBackendAdapter {
    private baseUrl;
    private fetcher;
    constructor(baseUrl?: string, fetcher?: typeof fetch);
    loadOperations(): Promise<BackendSnapshot>;
    mapToScene(snapshot: BackendSnapshot, sceneId: string, sceneName: string, coordinates: Record<string, Vec3>, supplement?: SceneSupplement): SceneMapping;
    optimize(): Promise<DispatchPlan>;
    setVehicleAvailability(vehicle: VehicleDto, available: boolean): Promise<VehicleDto>;
    updateFill(pointId: string, fillPercent: number): Promise<void>;
    applyTrafficDelay(pointIds: string[], delayMinutes: number): Promise<{
        updated_points: string[];
        delay_minutes: number;
        model: string;
    }>;
    failVehicle(vehicle: VehicleDto): Promise<DispatchPlan>;
    private get;
    private post;
    private put;
    private request;
}
//# sourceMappingURL=GreenTechBackendAdapter.d.ts.map