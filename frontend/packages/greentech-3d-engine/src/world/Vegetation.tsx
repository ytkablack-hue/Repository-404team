import { useLayoutEffect, useMemo, useRef } from 'react'
import { Color, ConeGeometry, CylinderGeometry, MeshStandardMaterial, Object3D, type InstancedMesh } from 'three'
import type { EnterpriseSceneData } from '../types/EngineTypes'
export function Vegetation({items=[]}:{items?:NonNullable<EnterpriseSceneData['vegetation']>}){
  const trunks=useRef<InstancedMesh|null>(null),crowns=useRef<InstancedMesh|null>(null)
  const trunkGeometry=useMemo(()=>new CylinderGeometry(.16,.22,1.8,6),[])
  const crownGeometry=useMemo(()=>new ConeGeometry(.9,2.1,7),[])
  const trunkMaterial=useMemo(()=>new MeshStandardMaterial({color:'#725e45'}),[])
  const crownMaterial=useMemo(()=>new MeshStandardMaterial({color:'#4c8057'}),[])
  useLayoutEffect(()=>{const object=new Object3D();items.forEach((item,index)=>{const size=item.scale??1;object.position.set(item.position.x,item.position.y+.9*size,item.position.z);object.scale.setScalar(size);object.updateMatrix();trunks.current?.setMatrixAt(index,object.matrix);object.position.y+=1.5*size;object.updateMatrix();crowns.current?.setMatrixAt(index,object.matrix);crowns.current?.setColorAt(index,new Color(index%3===0?'#3e7451':'#5a9061'))});if(trunks.current)trunks.current.instanceMatrix.needsUpdate=true;if(crowns.current){crowns.current.instanceMatrix.needsUpdate=true;if(crowns.current.instanceColor)crowns.current.instanceColor.needsUpdate=true}},[items])
  if(!items.length)return null
  return <group><instancedMesh ref={trunks} args={[trunkGeometry,trunkMaterial,items.length]} castShadow/><instancedMesh ref={crowns} args={[crownGeometry,crownMaterial,items.length]} castShadow/></group>
}
