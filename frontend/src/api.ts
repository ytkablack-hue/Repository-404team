import type { CityLayout,SpatialAnchor } from '@greentech/3d-engine'
export type WorldCoordinate={x:number;y:number;z:number;rotation?:number;type?:string;metadata?:Record<string,unknown>}
export type CollectionPoint={id:string;name:string;material:string;fill_percent:number;mass_kg:number;trip_minutes:number;urgent?:boolean|null;x:number;y:number;z:number;rotation:number;type:'container';metadata:Record<string,unknown>}
export type FleetVehicle={id:string;max_mass_kg:number;max_minutes:number;available:boolean;x:number;y:number;z:number;rotation:number;type:'truck';metadata:Record<string,unknown>}
export type WorldData={seed:number;bounds_radius:number;site:SpatialAnchor;layout:CityLayout|null}
export type DispatchPlan={assignments:Record<string,string[]>;urgent_served:string[];total_mass_kg:number;vehicle_minutes:Record<string,number>;deferred:string[];rejection_reasons:Record<string,string[]>;rejection_text?:Record<string,string[]>;empty_reason?:string|null;limits?:Record<string,{mass_kg:number;time_min:number;available:boolean}>;objective:Record<string,number>;model?:string;model_reason?:string;solver?:string;optimal_guaranteed?:boolean;calc_ms?:number;version:number;demo?:any;vehicle_loads?:Record<string,any>}
export type FleetRoute={id:string;vehicle_id:string;start:{x:number;y:number;z:number};end:{x:number;y:number;z:number};points:Array<{x:number;y:number;z:number}>;waypoint_ids:string[];container_ids:string[];stops:Array<{id:string;container_id:string;object_id:string;position:{x:number;y:number;z:number};progress:number;dwell_seconds:number;status:string;requires_approval:boolean}>;status:'planned'|'running'|'paused'|'waiting'|'completed'|'cancelled';speed_mps:number;loop:boolean}
let workspace:'main'|'demo'='main'
export function setWorkspace(value:'main'|'demo'){workspace=value}
export function getWorkspace(){return workspace}
const API='/api'
class ApiError extends Error{toString(){return this.message}}
export async function api<T=any>(path:string,init?:RequestInit):Promise<T>{
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),15000)
  try{
    const response=await fetch(API+path,{...init,signal:controller.signal,headers:{'Content-Type':'application/json','X-GreenPulse-Workspace':workspace,...(init?.headers||{})}})
    const body=await response.json().catch(()=>{throw new Error(`API ${response.status}: проверьте запуск backend`)})
    if(!response.ok){const detail=body.detail||body.errors;let sent:any=null;try{sent=typeof init?.body==='string'?JSON.parse(init.body):null}catch{sent=null};throw new ApiError(Array.isArray(detail)?'Исправьте ввод: '+detail.map((e:any)=>humanError(e,sent)).join('; '):humanText(String(detail||response.statusText)))}
    return body as T
  }catch(error){if(controller.signal.aborted)throw new Error('API не ответил за 15 секунд. Обновите данные перед повтором записи.');throw error}
  finally{clearTimeout(timer)}
}

const FIELD_RU:Record<string,string>={fill_percent:'заполнение, %',fill:'заполнение, %',mass_kg:'масса, кг',mass:'масса, кг',trip_minutes:'заезд, мин',time:'заезд, мин',max_mass_kg:'лимит массы, кг',mass_limit:'лимит массы, кг',max_minutes:'лимит времени, мин',time_limit:'лимит времени, мин',id:'ID',name:'название',actual_mass_kg:'фактическая масса, кг',actual_minutes:'фактическое время, мин',point_id:'точка',vehicle_id:'машина'}
function humanText(msg:string){return msg
  .replace(/Value error, /g,'')
  .replace(/points: duplicate ID/g,'повторяющийся ID точки')
  .replace(/duplicate ID/g,'повторяющийся ID')
  .replace(/Input should be less than or equal to (\S+)/g,'должно быть не больше $1')
  .replace(/Input should be greater than or equal to (\S+)/g,'должно быть не меньше $1')
  .replace(/Input should be greater than (\S+)/g,'должно быть больше $1')
  .replace(/Input should be less than (\S+)/g,'должно быть меньше $1')
  .replace(/Input should be a valid number[^;]*/g,'нужно число')
  .replace(/Field required/g,'обязательное поле')}
function humanError(e:any,sent:any){
  const loc:any[]=(e.loc??[]).filter((x:any)=>x!=='body')
  let where=''
  if(typeof loc[0]==='number'&&Array.isArray(sent)){const row=sent[loc[0]];where=row?.id?`точка ${row.id}`:`строка ${loc[0]+1}`;loc.shift()}
  else if(e.field){loc.push(e.field)}
  const field=loc.length?(FIELD_RU[String(loc[loc.length-1])]??String(loc.join('.'))):''
  const label=[where,field].filter(Boolean).join(' · ')
  return `${label?label+': ':''}${humanText(String(e.msg||e.message||''))}`
}
