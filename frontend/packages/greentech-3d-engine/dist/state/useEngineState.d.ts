import type { Engine } from '../core/Engine';
import type { EngineState } from './engineStore';
export declare function useEngineState<T>(engine: Engine, selector: (state: EngineState) => T): T;
//# sourceMappingURL=useEngineState.d.ts.map