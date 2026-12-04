import { Line } from '@react-three/drei'
import type { RoadObject } from '../types/ObjectTypes'
import { useSelectableObject } from '../objects/selection'
function Road({road}:{road:RoadObject}){const{onPointerDown,onPointerEnter,onPointerLeave}=useSelectableObject({id:road.id,type:'road',data:road});return <group><Line points={road.points.map(p=>[p.x,.03,p.z])} color={!road.available?'#df4b42':(road.delayMinutes??0)>0?'#e5a231':'#343b3a'} lineWidth={road.width*8} dashed={!road.available} dashScale={1} onPointerDown={onPointerDown} onPointerEnter={onPointerEnter} onPointerLeave={onPointerLeave}/><Line points={road.points.map(p=>[p.x,.035,p.z])} color="#aab1a8" lineWidth={.7} dashed dashSize={2} gapSize={2}/></group>}
export function Roads({roads}:{roads:RoadObject[]}){return <group>{roads.map(road=><Road key={road.id} road={road}/>)}</group>}
