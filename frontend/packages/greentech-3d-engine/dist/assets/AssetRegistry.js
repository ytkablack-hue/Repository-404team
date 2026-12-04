export class AssetRegistry {
    constructor() {
        this.values = new Map();
    }
    register(asset, replace = false) { if (this.values.has(asset.id) && !replace)
        throw new Error(`Asset already registered: ${asset.id}`); this.values.set(asset.id, asset); }
    get(id) { const value = this.values.get(id); if (!value)
        throw new Error(`Unknown asset: ${id}`); return value; }
    has(id) { return this.values.has(id); }
    remove(id) { return this.values.delete(id); }
    list() { return [...this.values.values()]; }
    clear() { this.values.clear(); }
}
//# sourceMappingURL=AssetRegistry.js.map