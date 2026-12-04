export type WorldCoordinate={x:number;y:number;z:number}
export type CollectionPoint={id:string;name:string;material:string;fill_percent:number;mass_kg:number;trip_minutes:number;urgent?:boolean|null;position?:WorldCoordinate}
export type FleetVehicle={id:string;max_mass_kg:number;max_minutes:number;available:boolean;position?:WorldCoordinate}
export type DispatchPlan={assignments:Record<string,string[]>;urgent_served:string[];total_mass_kg:number;vehicle_minutes:Record<string,number>;deferred:string[];rejection_reasons:Record<string,string[]>;objective:Record<string,number>}
const API='http://127.0.0.1:8000/api'
export async function api<T=any>(path:string,init?:RequestInit):Promise<T>{
  const response=await fetch(API+path,{...init,headers:{'Content-Type':'application/json',...(init?.headers||{})}})
  if(!response.ok){let reason=response.statusText;try{reason=(await response.json()).detail||reason}catch{};throw new Error(String(reason))}
  return response.json() as Promise<T>
}
