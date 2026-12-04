import { type StoreApi } from 'zustand/vanilla';
import type { EnterpriseSceneData, ObjectSelection } from '../types/EngineTypes';
import type { EnterpriseRoute } from '../types/RouteTypes';
export type EngineState = {
    enterprise: EnterpriseSceneData | null;
    selected: ObjectSelection | null;
    hovered: ObjectSelection | null;
    running: boolean;
    speedMultiplier: number;
    routeVisibility: Record<string, boolean>;
    setEnterprise: (data: EnterpriseSceneData) => void;
    select: (value: ObjectSelection | null) => void;
    hover: (value: ObjectSelection | null) => void;
    setRunning: (value: boolean) => void;
    setSpeed: (value: number) => void;
    setRouteVisible: (id: string, visible: boolean) => void;
    replaceRoute: (routeId: string, route: EnterpriseRoute | null) => void;
};
export declare function createEngineStore(initial?: EnterpriseSceneData | null): StoreApi<EngineState>;
//# sourceMappingURL=engineStore.d.ts.map