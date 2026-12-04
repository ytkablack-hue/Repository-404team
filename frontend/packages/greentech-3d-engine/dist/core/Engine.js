import { EventManager } from '../events/EventManager';
import { createEngineStore } from '../state/engineStore';
import { validateSceneData } from './Validation';
import { RouteManager } from '../routes/RouteManager';
import { AssetRegistry } from '../assets/AssetRegistry';
import { AssetLoader } from '../assets/AssetLoader';
import { ModelRegistry } from '../assets/ModelRegistry';
import { ModuleRegistry } from '../modules/ModuleRegistry';
import { CameraManager } from './CameraManager';
export class Engine {
    constructor() {
        this.events = new EventManager();
        this.store = createEngineStore();
        this.assets = new AssetRegistry();
        this.assetLoader = new AssetLoader(this.assets);
        this.models = new ModelRegistry();
        this.modules = new ModuleRegistry();
        this.camera = null;
        this.routes = new RouteManager(change => {
            const route = change.current;
            this.store.getState().replaceRoute(change.routeId, route);
            this.events.emit('route-change', { routeId: change.routeId, route });
        });
        this.disposed = false;
        for (const asset of DEFAULT_ASSETS)
            this.assets.register(asset);
    }
    setEnterprise(data) { this.assertActive(); validateSceneData(data); this.store.getState().setEnterprise(data); this.routes.setRoutes(data.routes); this.events.emit('scene-update', data); }
    getEnterprise() { return this.store.getState().enterprise; }
    updateContainer(id, patch) { this.updateObject('containers', id, patch); }
    updateTruck(id, patch) { this.updateObject('trucks', id, patch); }
    updateRoutes(routes) { const current = this.getEnterprise(); if (!current)
        throw new Error('Set enterprise data before changing routes'); const next = { ...current, routes }; validateSceneData(next); this.store.getState().setEnterprise(next); this.routes.setRoutes(routes); this.events.emit('scene-update', next); }
    selectObject(id) { const data = this.getEnterprise(); if (!data || id === null) {
        this.store.getState().select(null);
        this.events.emit('object-select', null);
        return null;
    } const object = [...data.containers, ...data.trucks, ...data.buildings, ...data.loadingPoints, ...data.unloadingPoints, ...data.roads].find(value => value.id === id); if (!object)
        throw new Error(`Unknown scene object: ${id}`); const selection = { id: object.id, type: object.type, data: object }; this.store.getState().select(selection); this.events.emit('object-select', selection); return selection; }
    hoverObject(id) { const selected = id ? this.findObject(id) : null; this.store.getState().hover(selected); this.events.emit('object-hover', selected); }
    selectById(id) { return this.selectObject(id); }
    attachCamera(manager) { this.camera = manager; }
    focusObject(id) { const selected = this.findObject(id); if (!selected)
        throw new Error(`Unknown scene object: ${id}`); const position = 'position' in selected.data ? selected.data.position : selected.data.points[0]; this.camera?.focus(position); this.events.emit('camera-focus', { id, position }); }
    getSelectedObject() { return this.store.getState().selected; }
    setRunning(running) { this.store.getState().setRunning(running); }
    setSpeedMultiplier(value) { this.store.getState().setSpeed(value); }
    setRouteVisible(routeId, visible) { this.store.getState().setRouteVisible(routeId, visible); }
    on(type, listener) { return this.events.on(type, listener); }
    async registerModule(module) { await this.modules.register(module, this); }
    async dispose() { if (this.disposed)
        return; this.disposed = true; await this.modules.dispose(); this.routes.clear(); await this.assetLoader.dispose(); this.camera = null; this.events.emit('engine-dispose', undefined); this.events.clear(); }
    assertActive() { if (this.disposed)
        throw new Error('Engine has been disposed'); }
    findObject(id) { const data = this.getEnterprise(); if (!data)
        return null; const object = [...data.containers, ...data.trucks, ...data.buildings, ...data.loadingPoints, ...data.unloadingPoints, ...data.roads].find(value => value.id === id); return object ? { id: object.id, type: object.type, data: object } : null; }
    updateObject(key, id, patch) { this.assertActive(); const current = this.getEnterprise(); if (!current)
        throw new Error('Set enterprise data before updating objects'); const items = current[key]; if (!items.some(item => item.id === id))
        throw new Error(`Unknown ${key === 'containers' ? 'container' : 'truck'}: ${id}`); const next = { ...current, [key]: items.map(item => item.id === id ? { ...item, ...patch } : item) }; validateSceneData(next); this.store.getState().setEnterprise(next); this.events.emit('scene-update', next); }
}
const DEFAULT_ASSETS = [
    { id: 'truck.compact', url: '/3d-assets/vehicles/truck_compact.glb', kind: 'gltf', replaceable: true },
    { id: 'truck.medium', url: '/3d-assets/vehicles/truck_medium.glb', kind: 'gltf', replaceable: true },
    { id: 'truck.large', url: '/3d-assets/vehicles/truck_large.glb', kind: 'gltf', replaceable: true },
    { id: 'container.plastic', url: '/3d-assets/containers/container_plastic.glb', kind: 'gltf', replaceable: true },
    { id: 'container.paper', url: '/3d-assets/containers/container_paper.glb', kind: 'gltf', replaceable: true },
    { id: 'container.glass', url: '/3d-assets/containers/container_glass.glb', kind: 'gltf', replaceable: true },
    { id: 'container.metal', url: '/3d-assets/containers/container_metal.glb', kind: 'gltf', replaceable: true },
    { id: 'container.mixed', url: '/3d-assets/containers/container_mixed.glb', kind: 'gltf', replaceable: true },
    { id: 'container.large-industrial', url: '/3d-assets/containers/container_large_industrial.glb', kind: 'gltf', replaceable: true },
    { id: 'container.mobile', url: '/3d-assets/containers/container_mobile.glb', kind: 'gltf', replaceable: true },
    { id: 'building.factory', url: '/3d-assets/buildings/factory_main.glb', kind: 'gltf', replaceable: true },
    { id: 'building.warehouse', url: '/3d-assets/buildings/warehouse_default.glb', kind: 'gltf', replaceable: true },
    { id: 'environment.industrial-site', url: '/3d-assets/environment/industrial_site.glb', kind: 'gltf', replaceable: true },
    { id: 'texture.ground', url: '/3d-assets/textures/ground.webp', kind: 'texture', replaceable: true },
    { id: 'material.ground', kind: 'material', color: '#879b87', roughness: .95, mapAssetId: 'texture.ground', replaceable: true }
];
//# sourceMappingURL=Engine.js.map