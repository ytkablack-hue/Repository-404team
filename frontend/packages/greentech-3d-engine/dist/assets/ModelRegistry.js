export class ModelRegistry {
    constructor() {
        this.roles = new Map([
            ['truck_default', 'truck.medium'], ['truck_compact', 'truck.compact'], ['truck_medium', 'truck.medium'], ['truck_large', 'truck.large'],
            ['container_plastic', 'container.plastic'], ['container_paper', 'container.paper'], ['container_glass', 'container.glass'], ['container_metal', 'container.metal'], ['container_mixed', 'container.mixed'], ['container_large_industrial', 'container.large-industrial'], ['container_mobile', 'container.mobile'],
            ['factory_main', 'building.factory'], ['warehouse_default', 'building.warehouse']
        ]);
    }
    register(role, assetId, replace = true) { if (!replace && this.roles.has(role))
        throw new Error(`Model role already registered: ${role}`); this.roles.set(role, assetId); }
    resolve(role) { return this.roles.get(role); }
    unregister(role) { return this.roles.delete(role); }
    entries() { return [...this.roles.entries()]; }
}
//# sourceMappingURL=ModelRegistry.js.map