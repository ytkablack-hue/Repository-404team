import { useStore } from 'zustand'
import type { Engine } from '../core/Engine'
import type { EngineState } from './engineStore'
export function useEngineState<T>(engine:Engine,selector:(state:EngineState)=>T):T{return useStore(engine.store,selector)}
