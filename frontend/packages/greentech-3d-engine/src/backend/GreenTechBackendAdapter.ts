import type { EnterpriseSceneData } from '../types/EngineTypes'
import type { Vec3, VehicleStatus } from '../types/ObjectTypes'
import type { DispatchPlan } from './contracts'
import type { PointDto, ShiftDto, VehicleDto } from './contracts'
export type BackendSnapshot={points:PointDto[];vehicles:VehicleDto[];shift:ShiftDto}
export type SceneSupplement=Pick<EnterpriseSceneData,'buildings'|'roads'|'loadingPoints'|'unloadingPoints'|'routes'>
export type SceneMapping={scene:EnterpriseSceneData;unplacedIds:string[]}
export class GreenTechBackendAdapter {
  constructor(private baseUrl='http://localhost:8000/api',private fetcher:typeof fetch=fetch){}
  async loadOperations():Promise<BackendSnapshot>{const [points,vehicles,shift]=await Promise.all([this.get<PointDto[]>('/points'),this.get<VehicleDto[]>('/vehicles'),this.get<ShiftDto>('/shift')]);return{points,vehicles,shift}}
  mapToScene(snapshot:BackendSnapshot,sceneId:string,sceneName:string,coordinates:Record<string,Vec3>,supplement:SceneSupplement={buildings:[],roads:[],loadingPoints:[],unloadingPoints:[],routes:[]}):SceneMapping{
    const unplacedIds:string[]=[]
    const containers=snapshot.points.flatMap(point=>{const position=coordinates[point.id];if(!position){unplacedIds.push(point.id);return[]}const completed=snapshot.shift.completed.some(item=>item.point_id===point.id);return[{id:point.id,name:point.name,type:'container' as const,position,material:point.material,capacityKg:null,estimatedMassKg:point.mass_kg,tripMinutes:point.trip_minutes,fillPercent:point.fill_percent,priority:point.fill_percent>=85?1:0,status:completed?'serviced' as const:'idle' as const}]})
    const trucks=snapshot.vehicles.flatMap(vehicle=>{const position=coordinates[vehicle.id];if(!position){unplacedIds.push(vehicle.id);return[]}const status:VehicleStatus=vehicle.available?'available':'unavailable';return[{id:vehicle.id,type:'truck' as const,position,capacityKg:vehicle.max_mass_kg,loadKg:null,vehicleType:undefined,status,speedMps:0,active:vehicle.available}]})
    return{scene:{id:sceneId,name:sceneName,units:'meters',origin:{x:0,y:0,z:0},containers,trucks,...supplement},unplacedIds}
  }
  optimize():Promise<DispatchPlan>{return this.post<DispatchPlan>('/optimize',{})}
  async setVehicleAvailability(vehicle:VehicleDto,available:boolean):Promise<VehicleDto>{return this.put<VehicleDto>(`/vehicles/${encodeURIComponent(vehicle.id)}`,{...vehicle,available})}
  async updateFill(pointId:string,fillPercent:number):Promise<void>{if(!Number.isFinite(fillPercent)||fillPercent<0||fillPercent>100)throw new RangeError('Fill must be within 0–100%');const points=await this.get<PointDto[]>('/points');const updated=points.map(point=>point.id===pointId?{...point,fill_percent:fillPercent}:point);if(!updated.some(point=>point.id===pointId))throw new Error(`Unknown backend point: ${pointId}`);await this.put<PointDto[]>('/points',updated)}
  applyTrafficDelay(pointIds:string[],delayMinutes:number):Promise<{updated_points:string[];delay_minutes:number;model:string}>{return this.post('/simulation/traffic',{point_ids:pointIds,delay_minutes:delayMinutes})}
  failVehicle(vehicle:VehicleDto):Promise<DispatchPlan>{return this.setVehicleAvailability(vehicle,false).then(()=>this.optimize())}
  private async get<T>(path:string):Promise<T>{return this.request<T>(path,{method:'GET'})}
  private async post<T>(path:string,body:unknown):Promise<T>{return this.request<T>(path,{method:'POST',body:JSON.stringify(body)})}
  private async put<T>(path:string,body:unknown):Promise<T>{return this.request<T>(path,{method:'PUT',body:JSON.stringify(body)})}
  private async request<T>(path:string,init:RequestInit):Promise<T>{const response=await this.fetcher(this.baseUrl+path,{...init,headers:{'Content-Type':'application/json',...(init.headers||{})}});if(!response.ok){let reason=response.statusText;try{reason=(await response.json() as any).detail||reason}catch{};throw new Error(`GREENPULSE API ${response.status}: ${reason}`)}return response.json() as Promise<T>}
}
