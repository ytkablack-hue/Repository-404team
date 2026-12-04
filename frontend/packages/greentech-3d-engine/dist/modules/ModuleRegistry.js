export class ModuleRegistry {
    constructor() {
        this.modules = new Map();
    }
    async register(module, engine) { if (this.modules.has(module.id))
        throw new Error(`Engine module already registered: ${module.id}`); await module.initialize(engine); this.modules.set(module.id, module); }
    async unregister(id) { const module = this.modules.get(id); if (!module)
        return false; await module.dispose?.(); this.modules.delete(id); return true; }
    list() { return [...this.modules.values()].map(({ id, version }) => ({ id, version })); }
    async dispose() { for (const id of [...this.modules.keys()].reverse())
        await this.unregister(id); }
}
//# sourceMappingURL=ModuleRegistry.js.map