export type VehicleAnimationState = 'IDLE' | 'DRIVING' | 'APPROACHING_CONTAINER' | 'STOPPING' | 'SERVICING' | 'LOADING' | 'RETURNING_TO_ROUTE' | 'FAILED' | 'COMPLETED';
export type VehicleAnimationCommand = 'start-route' | 'approach-container' | 'brake' | 'service' | 'load' | 'resume-route' | 'continue-route' | 'complete' | 'fail' | 'restore';
export declare class VehicleAnimationController {
    private current;
    get state(): VehicleAnimationState;
    transition(command: VehicleAnimationCommand): {
        accepted: boolean;
        previous: VehicleAnimationState;
        state: VehicleAnimationState;
    };
    synchronize(state: VehicleAnimationState): void;
}
//# sourceMappingURL=VehicleAnimationController.d.ts.map