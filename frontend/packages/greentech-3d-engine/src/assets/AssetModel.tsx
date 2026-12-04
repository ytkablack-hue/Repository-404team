import { useEffect,useState } from 'react'
import type { AnimationClip,Object3D } from 'three'
import type { Engine } from '../core/Engine'
export type LoadedAssetModel={scene:Object3D;animations:AnimationClip[]}
export function useAssetBundle(engine:Engine,assetId?:string):LoadedAssetModel|null{
  const[bundle,setBundle]=useState<LoadedAssetModel|null>(null)
  useEffect(()=>{let active=true;let instance:Object3D|null=null;setBundle(null);if(!assetId||!engine.assets.has(assetId))return()=>{active=false};engine.assetLoader.loadModel(assetId).then(gltf=>{instance=engine.assetLoader.cloneScene(gltf.scene);instance.traverse(object=>{const mesh=object as typeof object&{isMesh?:boolean;material?:any};if(!mesh.isMesh||!mesh.material)return;mesh.material=Array.isArray(mesh.material)?mesh.material.map((material:any)=>material.clone()):mesh.material.clone()});if(active)setBundle({scene:instance,animations:gltf.animations})}).catch(error=>{engine.events.emit('asset-error',{assetId,error});if(active)setBundle(null)});return()=>{active=false;instance?.traverse(object=>{const mesh=object as typeof object&{isMesh?:boolean;material?:any};for(const material of Array.isArray(mesh.material)?mesh.material:mesh.material?[mesh.material]:[])material.dispose?.()})}},[assetId,engine])
  return bundle
}
export function useAssetModel(engine:Engine,assetId?:string):Object3D|null{return useAssetBundle(engine,assetId)?.scene??null}
