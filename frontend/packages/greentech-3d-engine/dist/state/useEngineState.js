import { useStore } from 'zustand';
export function useEngineState(engine, selector) { return useStore(engine.store, selector); }
//# sourceMappingURL=useEngineState.js.map