import type { Engine } from '../core/Engine';
import type { SimulationEvent, SimulationEventResult } from '../types/SimulationTypes';
import type { GreenTechBackendAdapter } from '../backend/GreenTechBackendAdapter';
export declare class SimulationManager {
    private engine;
    private backend?;
    private readonly vehicleAnimations;
    constructor(engine: Engine, backend?: GreenTechBackendAdapter | undefined);
    dispatch(event: SimulationEvent): Promise<SimulationEventResult>;
    private replaceRoad;
    private applyAssignments;
}
//# sourceMappingURL=SimulationManager.d.ts.map