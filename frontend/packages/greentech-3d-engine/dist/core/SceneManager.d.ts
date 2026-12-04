import type { EnterpriseSceneData, ObjectSelection } from '../types/EngineTypes';
import { EventManager } from '../events/EventManager';
import type { RouteChange } from '../types/RouteTypes';
export declare class SceneManager {
    private events;
    private onChange;
    private current;
    constructor(events: EventManager, onChange: (data: EnterpriseSceneData) => void);
    setEnterprise(data: EnterpriseSceneData): void;
    select(object: ObjectSelection | null): void;
    hover(object: ObjectSelection | null): void;
    changeRoute(change: RouteChange): void;
}
//# sourceMappingURL=SceneManager.d.ts.map