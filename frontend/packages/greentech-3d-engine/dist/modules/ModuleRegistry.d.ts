import type { EngineModule } from '../types/EngineTypes';
import type { Engine } from '../core/Engine';
export declare class ModuleRegistry {
    private modules;
    register(module: EngineModule, engine: Engine): Promise<void>;
    unregister(id: string): Promise<boolean>;
    list(): Array<Pick<EngineModule, 'id' | 'version'>>;
    dispose(): Promise<void>;
}
//# sourceMappingURL=ModuleRegistry.d.ts.map