import { ContainerState } from './ContainerState';
import { TrafficSimulation } from './TrafficSimulation';
import { VehicleFailure } from './VehicleFailure';
import { VehicleAnimationController } from './VehicleAnimationController';
export class SimulationManager {
    constructor(engine, backend) {
        this.engine = engine;
        this.backend = backend;
        this.vehicleAnimations = new Map();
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
                if (event.type === 'vehicle-failure' && truck.serviceContainerId) {
                    const container = this.engine.getEnterprise()?.containers.find(item => item.id === truck.serviceContainerId);
                    if (container)
                        this.engine.updateContainer(container.id, { status: 'blocked' });
                }
                const controller = this.vehicleAnimations.get(truck.id);
                if (controller) {
                    const previous = controller.state, state = event.type === 'vehicle-failure' ? 'FAILED' : 'IDLE';
                    controller.synchronize(state);
                    this.engine.events.emit('vehicle-animation-state', { vehicleId: truck.id, previous, state });
                }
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
            if (event.type === 'vehicle-animation') {
                const scene = this.engine.getEnterprise(), truck = scene?.trucks.find(item => item.id === event.vehicleId);
                if (!scene || !truck)
                    throw new Error(`Unknown vehicle ${event.vehicleId}`);
                const route = scene.routes.find(item => item.vehicleId === truck.id);
                if (['start-route', 'approach-container', 'continue-route'].includes(event.command) && (!route || route.points.length < 2))
                    return { event, accepted: false, message: 'A real route with at least two coordinates is required' };
                if (event.command === 'approach-container' && (!event.containerId || !route?.waypointIds.includes(event.containerId) || !scene.containers.some(item => item.id === event.containerId)))
                    return { event, accepted: false, message: 'The selected container must be a waypoint on this vehicle route' };
                let controller = this.vehicleAnimations.get(truck.id);
                if (!controller) {
                    controller = new VehicleAnimationController();
                    if (truck.animationState)
                        controller.synchronize(truck.animationState);
                    this.vehicleAnimations.set(truck.id, controller);
                }
                const result = controller.transition(event.command);
                if (!result.accepted)
                    return { event, accepted: false, message: `Transition ${event.command} is not valid from ${result.previous}` };
                const serviceContainerId = event.command === 'approach-container' ? event.containerId : truck.serviceContainerId;
                this.engine.updateTruck(truck.id, { animationState: result.state, serviceContainerId: result.state === 'COMPLETED' || result.state === 'FAILED' ? undefined : serviceContainerId });
                if (serviceContainerId && (event.command === 'service' || event.command === 'resume-route' || result.state === 'FAILED'))
                    this.engine.updateContainer(serviceContainerId, { status: result.state === 'FAILED' ? 'blocked' : event.command === 'service' ? 'collecting' : 'serviced' });
                this.engine.events.emit('vehicle-animation-state', { vehicleId: truck.id, previous: result.previous, state: result.state });
                return { event, accepted: true, message: `${result.previous} → ${result.state}` };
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