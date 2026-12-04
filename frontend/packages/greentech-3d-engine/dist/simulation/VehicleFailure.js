export class VehicleFailure {
    static fail(vehicle) { return { ...vehicle, status: 'broken', active: true, speedMps: 0, progress: vehicle.progress ?? 0 }; }
    static restore(vehicle) { return { ...vehicle, status: 'available', active: true }; }
}
//# sourceMappingURL=VehicleFailure.js.map