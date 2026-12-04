import type { CityLayout,SpatialAnchor } from '@greentech/3d-engine'
export type WorldCoordinate={x:number;y:number;z:number;rotation?:number;type?:string;metadata?:Record<string,unknown>}
export type CollectionPoint={id:string;name:string;material:string;fill_percent:number;mass_kg:number;trip_minutes:number;urgent?:boolean|null;x:number;y:number;z:number;rotation:number;type:'container';metadata:Record<string,unknown>}
export type FleetVehicle={id:string;max_mass_kg:number;max_minutes:number;available:boolean;x:number;y:number;z:number;rotation:number;type:'truck';metadata:Record<string,unknown>}
export type WorldData={seed:number;bounds_radius:number;site:SpatialAnchor;layout:CityLayout|null}
export type DispatchPlan={assignments:Record<string,string[]>;urgent_served:string[];total_mass_kg:number;vehicle_minutes:Record<string,number>;deferred:string[];rejection_reasons:Record<string,string[]>;objective:Record<string,number>}
export type FleetRoute={id:string;vehicle_id:string;start:{x:number;y:number;z:number};end:{x:number;y:number;z:number};points:Array<{x:number;y:number;z:number}>;waypoint_ids:string[];container_ids:string[];stops:Array<{id:string;container_id:string;object_id:string;position:{x:number;y:number;z:number};progress:number;dwell_seconds:number;status:string;requires_approval:boolean}>;status:'planned'|'running'|'paused'|'waiting'|'completed'|'cancelled';speed_mps:number;loop:boolean}
const API='http://127.0.0.1:8000/api'
export async function api<T=any>(path:string,init?:RequestInit):Promise<T>{
  const response=await fetch(API+path,{...init,headers:{'Content-Type':'application/json',...(init?.headers||{})}})
  if(!response.ok){let reason=response.statusText;try{reason=(await response.json()).detail||reason}catch{};throw new Error(String(reason))}
  return response.json() as Promise<T>
}
