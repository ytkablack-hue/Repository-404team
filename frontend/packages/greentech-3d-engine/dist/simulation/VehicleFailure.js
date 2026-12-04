export class VehicleFailure {
    static fail(vehicle) { return { ...vehicle, status: 'broken', animationState: 'FAILED', active: true, speedMps: 0, progress: vehicle.progress ?? 0 }; }
    static restore(vehicle) { return { ...vehicle, status: 'available', animationState: 'IDLE', serviceContainerId: undefined, active: true }; }
}
//# sourceMappingURL=VehicleFailure.js.map