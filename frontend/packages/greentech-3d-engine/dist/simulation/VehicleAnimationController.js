const transitions = {
    'start-route': { IDLE: 'DRIVING', COMPLETED: 'DRIVING' }, 'approach-container': { DRIVING: 'APPROACHING_CONTAINER' },
    brake: { DRIVING: 'STOPPING', APPROACHING_CONTAINER: 'STOPPING' }, service: { STOPPING: 'SERVICING' }, load: { SERVICING: 'LOADING' },
    'resume-route': { SERVICING: 'RETURNING_TO_ROUTE', LOADING: 'RETURNING_TO_ROUTE' }, 'continue-route': { RETURNING_TO_ROUTE: 'DRIVING' },
    complete: { DRIVING: 'COMPLETED', RETURNING_TO_ROUTE: 'COMPLETED' }, fail: { IDLE: 'FAILED', DRIVING: 'FAILED', APPROACHING_CONTAINER: 'FAILED', STOPPING: 'FAILED', SERVICING: 'FAILED', LOADING: 'FAILED', RETURNING_TO_ROUTE: 'FAILED' }, restore: { FAILED: 'IDLE' }
};
export class VehicleAnimationController {
    constructor() {
        this.current = 'IDLE';
    }
    get state() { return this.current; }
    transition(command) { const previous = this.current, next = transitions[command][previous]; if (!next)
        return { accepted: false, previous, state: previous }; this.current = next; return { accepted: true, previous, state: next }; }
    synchronize(state) { this.current = state; }
}
//# sourceMappingURL=VehicleAnimationController.js.map