import type { EnterpriseSceneData, EngineEventMap, ObjectSelection } from '../types/EngineTypes'
import type { ContainerObject, TruckObject } from '../types/ObjectTypes'
import type { EnterpriseRoute } from '../types/RouteTypes'
import { EventManager } from '../events/EventManager'
import { createEngineStore } from '../state/engineStore'
import { validateSceneData } from './Validation'
import { RouteManager } from '../routes/RouteManager'
import { AssetRegistry, type RegisteredAsset } from '../assets/AssetRegistry'
import { AssetLoader } from '../assets/AssetLoader'
import { ModelRegistry } from '../assets/ModelRegistry'
import { ModuleRegistry } from '../modules/ModuleRegistry'
import { CameraManager } from './CameraManager'
import type { StoreApi } from 'zustand/vanilla'
import type { EngineState } from '../state/engineStore'

export class Engine {
  readonly events=new EventManager()
  readonly store:StoreApi<EngineState>=createEngineStore()
  readonly assets=new AssetRegistry()
  readonly assetLoader=new AssetLoader(this.assets)
  readonly models=new ModelRegistry()
  readonly modules=new ModuleRegistry()
  camera:CameraManager|null=null
  readonly routes=new RouteManager(change=>{
    const route=change.current
    this.store.getState().replaceRoute(change.routeId,route)
    this.events.emit('route-change',{routeId:change.routeId,route})
  })
  private disposed=false
  constructor(){for(const asset of DEFAULT_ASSETS)this.assets.register(asset)}
  setEnterprise(data:EnterpriseSceneData):void{this.assertActive();validateSceneData(data);this.store.getState().setEnterprise(data);this.routes.setRoutes(data.routes);this.events.emit('scene-update',data)}
  getEnterprise():EnterpriseSceneData|null{return this.store.getState().enterprise}
  updateContainer(id:string,patch:Partial<Omit<ContainerObject,'id'|'type'>>):void{this.updateObject('containers',id,patch)}
  updateTruck(id:string,patch:Partial<Omit<TruckObject,'id'|'type'>>):void{this.updateObject('trucks',id,patch)}
  updateRoutes(routes:EnterpriseRoute[]):void{const current=this.getEnterprise();if(!current)throw new Error('Set enterprise data before changing routes');const next={...current,routes};validateSceneData(next);this.store.getState().setEnterprise(next);this.routes.setRoutes(routes);this.events.emit('scene-update',next)}
  selectObject(id:string|null):ObjectSelection|null{const data=this.getEnterprise();if(!data||id===null){this.store.getState().select(null);this.events.emit('object-select',null);return null}const object=[...data.containers,...data.trucks,...data.buildings,...data.loadingPoints,...data.unloadingPoints,...data.roads].find(value=>value.id===id);if(!object)throw new Error(`Unknown scene object: ${id}`);const selection={id:object.id,type:object.type,data:object} as ObjectSelection;this.store.getState().select(selection);this.events.emit('object-select',selection);return selection}
  hoverObject(id:string|null):void{const selected=id?this.findObject(id):null;this.store.getState().hover(selected);this.events.emit('object-hover',selected)}
  selectById(id:string):ObjectSelection|null{return this.selectObject(id)}
  attachCamera(manager:CameraManager|null):void{this.camera=manager}
  focusObject(id:string):void{const selected=this.findObject(id);if(!selected)throw new Error(`Unknown scene object: ${id}`);const position='position'in selected.data?selected.data.position:selected.data.points[0];this.camera?.focus(position);this.events.emit('camera-focus',{id,position})}
  getSelectedObject():ObjectSelection|null{return this.store.getState().selected}
  setRunning(running:boolean):void{this.store.getState().setRunning(running)}
  setSpeedMultiplier(value:number):void{this.store.getState().setSpeed(value)}
  setRouteVisible(routeId:string,visible:boolean):void{this.store.getState().setRouteVisible(routeId,visible)}
  on<K extends keyof EngineEventMap>(type:K,listener:(event:EngineEventMap[K])=>void):()=>void{return this.events.on(type,listener)}
  async registerModule(module:import('../types/EngineTypes').EngineModule):Promise<void>{await this.modules.register(module,this)}
  async dispose():Promise<void>{if(this.disposed)return;this.disposed=true;await this.modules.dispose();this.routes.clear();await this.assetLoader.dispose();this.camera=null;this.events.emit('engine-dispose',undefined);this.events.clear()}
  private assertActive():void{if(this.disposed)throw new Error('Engine has been disposed')}
  private findObject(id:string):ObjectSelection|null{const data=this.getEnterprise();if(!data)return null;const object=[...data.containers,...data.trucks,...data.buildings,...data.loadingPoints,...data.unloadingPoints,...data.roads].find(value=>value.id===id);return object?{id:object.id,type:object.type,data:object} as ObjectSelection:null}
  private updateObject<K extends 'containers'|'trucks'>(key:K,id:string,patch:K extends 'containers'?Partial<ContainerObject>:Partial<TruckObject>):void{this.assertActive();const current=this.getEnterprise();if(!current)throw new Error('Set enterprise data before updating objects');const items=current[key] as Array<any>;if(!items.some(item=>item.id===id))throw new Error(`Unknown ${key==='containers'?'container':'truck'}: ${id}`);const next={...current,[key]:items.map(item=>item.id===id?{...item,...patch}:item)} as EnterpriseSceneData;validateSceneData(next);this.store.getState().setEnterprise(next);this.events.emit('scene-update',next)}
}

const DEFAULT_ASSETS:RegisteredAsset[]=[
  {id:'truck.compact',url:'/3d-assets/vehicles/truck_compact.glb',kind:'gltf',replaceable:true},
  {id:'truck.medium',url:'/3d-assets/vehicles/truck_medium.glb',kind:'gltf',replaceable:true},
  {id:'truck.large',url:'/3d-assets/vehicles/truck_large.glb',kind:'gltf',replaceable:true},
  {id:'container.plastic',url:'/3d-assets/containers/container_plastic.glb',kind:'gltf',replaceable:true},
  {id:'container.paper',url:'/3d-assets/containers/container_paper.glb',kind:'gltf',replaceable:true},
  {id:'container.glass',url:'/3d-assets/containers/container_glass.glb',kind:'gltf',replaceable:true},
  {id:'container.metal',url:'/3d-assets/containers/container_metal.glb',kind:'gltf',replaceable:true},
  {id:'container.mixed',url:'/3d-assets/containers/container_mixed.glb',kind:'gltf',replaceable:true},
  {id:'container.large-industrial',url:'/3d-assets/containers/container_large_industrial.glb',kind:'gltf',replaceable:true},
  {id:'container.mobile',url:'/3d-assets/containers/container_mobile.glb',kind:'gltf',replaceable:true},
  {id:'building.factory',url:'/3d-assets/buildings/factory_main.glb',kind:'gltf',replaceable:true},
  {id:'building.warehouse',url:'/3d-assets/buildings/warehouse_default.glb',kind:'gltf',replaceable:true},
  {id:'environment.industrial-site',url:'/3d-assets/environment/industrial_site.glb',kind:'gltf',replaceable:true},
  {id:'texture.ground',url:'/3d-assets/textures/ground.webp',kind:'texture',replaceable:true},
  {id:'material.ground',kind:'material',color:'#879b87',roughness:.95,mapAssetId:'texture.ground',replaceable:true}
]
