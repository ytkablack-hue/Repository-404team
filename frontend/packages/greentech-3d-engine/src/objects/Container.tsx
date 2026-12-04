import { fillBand } from '../core/Validation'
import type { ContainerObject } from '../types/ObjectTypes'
import { useAssetModel } from '../assets/AssetModel'
import { useEngine } from '../core/EngineContext'
import { useSelectableObject } from './selection'
const bands={low:'#3bbd91',medium:'#d0bb55',high:'#e68c38',critical:'#df5148'}
export function Container({data}:{data:ContainerObject}){
  const engine=useEngine(),assetId=engine.models.resolve(`container_${data.material.toLowerCase()}`),model=useAssetModel(engine,assetId),interaction=useSelectableObject({id:data.id,type:'container',data})
  const color=bands[fillBand(data.fillPercent)],scale=data.capacityKg?1.5:1.35,fill=Math.max(.05,data.fillPercent/100*scale),{selected,hovered,onPointerDown,onPointerEnter,onPointerLeave}=interaction
  return <group position={[data.position.x,data.position.y,data.position.z]} visible={data.visible!==false} onPointerDown={onPointerDown} onPointerEnter={onPointerEnter} onPointerLeave={onPointerLeave}>
    {model?<primitive object={model} scale={1.4} position={[0,0,0]}/>:<>
      <mesh position={[0,.72,0]} castShadow receiveShadow><boxGeometry args={[1.8,1.38,1.3]}/><meshStandardMaterial color={hovered||selected?'#e9f5ed':'#687878'} metalness={.35} roughness={.58}/></mesh>
      <mesh position={[0,.08,0]}><boxGeometry args={[1.72,.12,1.22]}/><meshStandardMaterial color={color} emissive={color} emissiveIntensity={selected ? .45 : .12}/></mesh>
      <mesh position={[0,.18+fill/2,.675]}><boxGeometry args={[1.52,fill,.025]}/><meshStandardMaterial color={color} transparent opacity={.78}/></mesh>
      <mesh position={[0,1.48,0]} castShadow><boxGeometry args={[1.86,.13,1.38]}/><meshStandardMaterial color="#465454"/></mesh>
    </>}
    <mesh position={[0,2.05,0]}><sphereGeometry args={[.13,12,8]}/><meshBasicMaterial color={color}/></mesh>
  </group>
}
