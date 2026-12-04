import type { EngineEventMap } from '../types/EngineTypes';
type Listener<T> = (event: T) => void;
export declare class EventManager {
    private listeners;
    on<K extends keyof EngineEventMap>(type: K, listener: Listener<EngineEventMap[K]>): () => void;
    emit<K extends keyof EngineEventMap>(type: K, event: EngineEventMap[K]): void;
    clear(): void;
    listenerCount(type?: keyof EngineEventMap): number;
}
export {};
//# sourceMappingURL=EventManager.d.ts.map