import { Line } from '@react-three/drei'
import type { EnterpriseRoute } from '../types/RouteTypes'
export function RouteRenderer({route,visible=true}:{route:EnterpriseRoute;visible?:boolean}){if(!visible)return null;const color=route.color??'#38c58b';return <group><Line points={route.points.map(p=>[p.x,.12,p.z])} color={color} lineWidth={2.5} dashed dashSize={1.2} gapSize={.6}/>{route.points.map((p,index)=><mesh key={`${route.id}-${index}`} position={[p.x,.16,p.z]}><sphereGeometry args={[index===0 ? .24 : .16,12,8]}/><meshBasicMaterial color={color}/></mesh>)}</group>}
