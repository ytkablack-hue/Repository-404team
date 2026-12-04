import type { ThreeEvent } from '@react-three/fiber'
import type { ObjectSelection } from '../types/EngineTypes'
import { useEngineState } from '../state/useEngineState'
import { useEngine } from '../core/EngineContext'
export function useSelectableObject(object:ObjectSelection){const engine=useEngine(),selected=useEngineState(engine,s=>s.selected?.id===object.id),hovered=useEngineState(engine,s=>s.hovered?.id===object.id);return{selected,hovered,onPointerDown:(event:ThreeEvent<PointerEvent>)=>{event.stopPropagation();engine.selectObject(object.id)},onPointerEnter:(event:ThreeEvent<PointerEvent>)=>{event.stopPropagation();engine.hoverObject(object.id)},onPointerLeave:()=>engine.hoverObject(null)}}
