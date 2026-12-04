import { BoxGeometry,Color,InstancedMesh,MeshStandardMaterial,Object3D } from 'three'
import { useLayoutEffect,useMemo,useRef } from 'react'
import type { EnterpriseSceneData } from '../types/EngineTypes'
import { createIndustrialYardPlan } from './IndustrialYardLayout'

const padMaterial=new MeshStandardMaterial({color:'#727b76',roughness:.96}),fenceMaterial=new MeshStandardMaterial({color:'#596b61',roughness:.83}),trimMaterial=new MeshStandardMaterial({color:'#e1d1a0',roughness:.66})
const postGeometry=new BoxGeometry(.16,2.05,.16),railGeometry=new BoxGeometry(1,.12,.12),barGeometry=new BoxGeometry(.07,1.7,.07),concreteGeometry=new BoxGeometry(1,.16,1)

/** Fenced recycling depot with a permanently open, drivable east-side driveway. */
export function IndustrialYard({anchor}:{anchor?:EnterpriseSceneData['industrialSite']}){
  const plan=useMemo(()=>createIndustrialYardPlan(anchor),[anchor?.x,anchor?.z,anchor?.rotation]),posts=useMemo(()=>plan?.fences.flatMap(fence=>Array.from({length:Math.floor(fence.length/2.2)+1},(_,index)=>fenceInstance(fence,-fence.length/2+index*2.2,.16,2.05,.16,'#66776d')))??[],[plan]),bars=useMemo(()=>plan?.fences.flatMap(fence=>Array.from({length:Math.floor(fence.length/.65)},(_,index)=>fenceInstance(fence,-fence.length/2+.38+index*.65,.07,1.7,.07,'#63756c')))??[],[plan])
  if(!anchor||!plan)return null
  const {x,z,rotation}=anchor
  return <group position={[x,0,z]} rotation-y={rotation}>
    <mesh position={[0,-.08,0]} geometry={concreteGeometry} scale={[40,1,36]} material={padMaterial} receiveShadow/>
    <mesh position={[22,.015,0]} geometry={concreteGeometry} scale={[8,.9,7]} material={padMaterial} receiveShadow/>
    <Warehouse/>
    <mesh position={[-8,.16,.8]} scale={[13,.32,2.1]}><boxGeometry args={[1,1,1]}/><meshStandardMaterial color="#747d76" roughness={.93}/></mesh>
    <FenceRuns fences={plan.fences}/>
    <FenceInstances geometry={postGeometry} items={posts}/><FenceInstances geometry={barGeometry} items={bars}/>
    {[0,4,8,12,16].map(x=><mesh key={`parking-x-${x}`} position={[x,0.02,9]}><boxGeometry args={[.12,.025,12]}/><meshStandardMaterial color="#b9b69f"/></mesh>)}
    {[3,9,15].map(z=><mesh key={`parking-z-${z}`} position={[8,0.02,z]}><boxGeometry args={[16,.025,.12]}/><meshStandardMaterial color="#b9b69f"/></mesh>)}
    {[-2,0,2].map(offset=><mesh key={offset} position={[20,0.035,offset]} rotation-y={Math.PI/2}><boxGeometry args={[.28,.025,.42]}/><meshStandardMaterial color="#dedbc9"/></mesh>)}
    {[-2,0,2].map(offset=><mesh key={`exit-${offset}`} position={[offset,0.035,17]}><boxGeometry args={[.42,.025,.28]}/><meshStandardMaterial color="#dedbc9"/></mesh>)}
  </group>
}

function Warehouse(){return <group>
  <mesh position={[-8,4,7]} castShadow receiveShadow><boxGeometry args={[16,8,10]}/><meshStandardMaterial color="#a4b0aa" roughness={.79}/></mesh>
  <mesh position={[-8,8.2,7]} castShadow><boxGeometry args={[16.8,.45,10.8]}/><meshStandardMaterial color="#465b52" roughness={.76}/></mesh>
  <mesh position={[-8,8.5,7]}><boxGeometry args={[16.4,.16,.22]}/><meshStandardMaterial color="#d5cda9"/></mesh>
  {[-14,-8,-2].map(x=><group key={x}><mesh position={[x,2.05,1.92]}><boxGeometry args={[3.3,3.7,.12]}/><meshStandardMaterial color="#687771"/></mesh><mesh position={[x,3.98,1.94]}><boxGeometry args={[3.7,.16,.18]}/><meshStandardMaterial color="#ddcfaa"/></mesh><mesh position={[x,2.1,2.03]}><boxGeometry args={[.12,3.2,.08]}/><meshStandardMaterial color="#abb5ad"/></mesh></group>)}
  {[[-15.5,7],[-8,7],[-.5,7]].map(([x,z])=><mesh key={x} position={[x,5.8,z-5.05]}><boxGeometry args={[2.4,1.1,.08]}/><meshStandardMaterial color="#617d82" metalness={.15} roughness={.42}/></mesh>)}
  <mesh position={[-16.5,1.05,2.6]}><boxGeometry args={[.36,2.1,.3]}/><meshStandardMaterial color="#d4b962"/></mesh><mesh position={[.5,1.05,2.6]}><boxGeometry args={[.36,2.1,.3]}/><meshStandardMaterial color="#d4b962"/></mesh>
</group>}

function FenceRuns({fences}:{fences:Array<{id:string;x:number;z:number;length:number;rotation:number}>}){return <group>{fences.map(fence=><group key={fence.id} position={[fence.x,0,fence.z]} rotation-y={fence.rotation}>
  <mesh position={[0,.72,0]} geometry={railGeometry} scale={[fence.length,1,1]} material={fenceMaterial} castShadow/>
  <mesh position={[0,1.72,0]} geometry={railGeometry} scale={[fence.length,1,1]} material={fenceMaterial} castShadow/>
  <mesh position={[0,1.24,0]} geometry={railGeometry} scale={[fence.length,1,1]} material={trimMaterial}/>
</group>)}</group>}

type FenceInstance={x:number;y:number;z:number;rotation:number;sx:number;sy:number;sz:number;color:string}
function fenceInstance(fence:{x:number;z:number;rotation:number},localX:number,sx:number,sy:number,sz:number,color:string):FenceInstance{return{x:fence.x+localX*Math.cos(fence.rotation),y:sy/2,z:fence.z-localX*Math.sin(fence.rotation),rotation:fence.rotation,sx,sy,sz,color}}
function FenceInstances({geometry,items}:{geometry:BoxGeometry;items:FenceInstance[]}){const ref=useRef<InstancedMesh>(null);useLayoutEffect(()=>{const mesh=ref.current;if(!mesh)return;const node=new Object3D();items.forEach((item,index)=>{node.position.set(item.x,item.y,item.z);node.rotation.set(0,item.rotation,0);node.scale.set(item.sx,item.sy,item.sz);node.updateMatrix();mesh.setMatrixAt(index,node.matrix);mesh.setColorAt(index,new Color(item.color))});mesh.instanceMatrix.needsUpdate=true;if(mesh.instanceColor)mesh.instanceColor.needsUpdate=true},[items]);return <instancedMesh ref={ref} args={[geometry,fenceMaterial,items.length]} castShadow receiveShadow dispose={null}/>}
