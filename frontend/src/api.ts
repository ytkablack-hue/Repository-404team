import type { CityLayout,SpatialAnchor } from '@greentech/3d-engine'
export type WorldCoordinate={x:number;y:number;z:number;rotation?:number;type?:string;metadata?:Record<string,unknown>}
export type CollectionPoint={id:string;name:string;material:string;fill_percent:number;mass_kg:number;trip_minutes:number;urgent?:boolean|null;x:number;y:number;z:number;rotation:number;type:'container';metadata:Record<string,unknown>}
export type FleetVehicle={id:string;max_mass_kg:number;max_minutes:number;available:boolean;x:number;y:number;z:number;rotation:number;type:'truck';metadata:Record<string,unknown>}
export type WorldData={seed:number;bounds_radius:number;site:SpatialAnchor;layout:CityLayout|null}
export type DispatchPlan={assignments:Record<string,string[]>;urgent_served:string[];total_mass_kg:number;vehicle_minutes:Record<string,number>;deferred:string[];rejection_reasons:Record<string,string[]>;objective:Record<string,number>;model?:string;model_reason?:string;optimal_guaranteed?:boolean;calc_ms?:number;version:number;demo?:any;vehicle_loads?:Record<string,any>}
export type FleetRoute={id:string;vehicle_id:string;start:{x:number;y:number;z:number};end:{x:number;y:number;z:number};points:Array<{x:number;y:number;z:number}>;waypoint_ids:string[];container_ids:string[];stops:Array<{id:string;container_id:string;object_id:string;position:{x:number;y:number;z:number};progress:number;dwell_seconds:number;status:string;requires_approval:boolean}>;status:'planned'|'running'|'paused'|'waiting'|'completed'|'cancelled';speed_mps:number;loop:boolean}
let workspace:'main'|'demo'='main'
export function setWorkspace(value:'main'|'demo'){workspace=value}
export function getWorkspace(){return workspace}
const API='/api'
export async function api<T=any>(path:string,init?:RequestInit):Promise<T>{
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),15000)
  try{
    const response=await fetch(API+path,{...init,signal:controller.signal,headers:{'Content-Type':'application/json','X-GreenPulse-Workspace':workspace,...(init?.headers||{})}})
    const body=await response.json().catch(()=>{throw new Error(`API ${response.status}: проверьте запуск backend`)})
    if(!response.ok){const detail=body.detail||body.errors;throw new Error(Array.isArray(detail)?detail.map((e:any)=>`${e.loc?.join('.')||e.field}: ${e.msg||e.message}`).join('; '):String(detail||response.statusText))}
    return body as T
  }catch(error){if(controller.signal.aborted)throw new Error('API не ответил за 15 секунд. Обновите данные перед повтором записи.');throw error}
  finally{clearTimeout(timer)}
}
