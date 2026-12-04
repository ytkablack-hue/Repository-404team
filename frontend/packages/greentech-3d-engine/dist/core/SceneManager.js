import { validateSceneData } from './Validation';
import { EventManager } from '../events/EventManager';
export class SceneManager {
    constructor(events, onChange) {
        this.events = events;
        this.onChange = onChange;
        this.current = null;
    }
    setEnterprise(data) { validateSceneData(data); this.current = data; this.onChange(data); this.events.emit('scene-update', data); }
    select(object) { this.events.emit('object-select', object); }
    hover(object) { this.events.emit('object-hover', object); }
    changeRoute(change) { if (this.current)
        this.events.emit('route-change', { routeId: change.routeId, route: change.current }); }
}
//# sourceMappingURL=SceneManager.js.map