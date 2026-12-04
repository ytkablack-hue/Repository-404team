import { ContainerState } from './ContainerState';
import { TrafficSimulation } from './TrafficSimulation';
import { VehicleFailure } from './VehicleFailure';
export class SimulationManager {
    constructor(engine, backend) {
        this.engine = engine;
        this.backend = backend;
    }
    async dispatch(event) {
        this.engine.events.emit('simulation-event', event);
        try {
            if (event.type === 'container-fill') {
                const current = this.engine.getEnterprise()?.containers.find(x => x.id === event.containerId);
                if (!current)
                    throw new Error(`Unknown container ${event.containerId}`);
                const next = ContainerState.apply(current, event.fillPercent);
                this.engine.updateContainer(current.id, next);
                await this.backend?.updateFill(current.id, event.fillPercent);
                return { event, accepted: true };
            }
            if (event.type === 'vehicle-failure' || event.type === 'vehicle-restored') {
                const truck = this.engine.getEnterprise()?.trucks.find(x => x.id === event.vehicleId);
                if (!truck)
                    throw new Error(`Unknown vehicle ${event.vehicleId}`);
                const next = event.type === 'vehicle-failure' ? VehicleFailure.fail(truck) : VehicleFailure.restore(truck);
                this.engine.updateTruck(truck.id, next);
                let plan;
                if (this.backend) {
                    const snapshot = await this.backend.loadOperations();
                    const vehicle = snapshot.vehicles.find(x => x.id === truck.id);
                    if (!vehicle)
                        throw new Error(`Vehicle ${truck.id} is not present in backend`);
                    await this.backend.setVehicleAvailability(vehicle, event.type === 'vehicle-restored');
                    plan = await this.backend.optimize();
                    this.applyAssignments(plan);
                }
                return { event, accepted: true, plan };
            }
            const scene = this.engine.getEnterprise();
            if (!scene)
                throw new Error('Enterprise scene is not loaded');
            const road = scene.roads.find(item => item.id === event.roadId);
            if (!road)
                throw new Error(`Unknown road ${event.roadId}`);
            if (event.type === 'road-availability') {
                this.replaceRoad(TrafficSimulation.setAvailability(road, event.available));
                return { event, accepted: true, message: 'Visual road state updated locally; current optimizer has no road-segment contract' };
            }
            if (event.type === 'traffic-delay') {
                if (event.delayMinutes < 0 || !Number.isFinite(event.delayMinutes))
                    throw new RangeError('Traffic delay must be non-negative');
                this.replaceRoad(TrafficSimulation.delay(road, event.delayMinutes));
                const ids = event.affectedPointIds ?? [];
                if (this.backend && ids.length) {
                    await this.backend.applyTrafficDelay(ids, event.delayMinutes);
                    for (const id of ids) {
                        const item = this.engine.getEnterprise()?.containers.find(x => x.id === id);
                        if (item)
                            this.engine.updateContainer(id, { tripMinutes: (item.tripMinutes ?? 0) + event.delayMinutes });
                    }
                    const plan = await this.backend.optimize();
                    this.applyAssignments(plan);
                    return { event, accepted: true, plan };
                }
                return { event, accepted: true, message: 'Road visualization updated locally; no affected trip IDs were sent to the optimizer' };
            }
            return { event, accepted: false, message: 'Unsupported simulation event' };
        }
        catch (error) {
            const result = { event, accepted: false, message: error instanceof Error ? error.message : String(error) };
            this.engine.events.emit('simulation-result', result);
            return result;
        }
    }
    replaceRoad(road) { const scene = this.engine.getEnterprise(); if (scene)
        this.engine.setEnterprise({ ...scene, roads: scene.roads.map(item => item.id === road.id ? road : item) }); }
    applyAssignments(plan) { const scene = this.engine.getEnterprise(); if (!scene || !plan?.assignments)
        return; const trucks = scene.trucks.map(truck => ({ ...truck, assignedPointIds: plan.assignments[truck.id] ?? [] })); this.engine.setEnterprise({ ...scene, trucks }); this.engine.events.emit('simulation-result', plan); }
}
//# sourceMappingURL=SimulationManager.js.map