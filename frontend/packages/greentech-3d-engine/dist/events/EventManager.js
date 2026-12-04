export class EventManager {
    constructor() {
        this.listeners = new Map();
    }
    on(type, listener) {
        const set = this.listeners.get(type) ?? new Set();
        set.add(listener);
        this.listeners.set(type, set);
        return () => { set.delete(listener); if (!set.size)
            this.listeners.delete(type); };
    }
    emit(type, event) { for (const listener of this.listeners.get(type) ?? [])
        listener(event); }
    clear() { this.listeners.clear(); }
    listenerCount(type) { return type ? this.listeners.get(type)?.size ?? 0 : [...this.listeners.values()].reduce((n, s) => n + s.size, 0); }
}
//# sourceMappingURL=EventManager.js.map