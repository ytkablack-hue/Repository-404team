import { describe,expect,it,vi } from 'vitest'
import { GreenTechBackendAdapter } from '../src/backend/GreenTechBackendAdapter'
import { Engine } from '../src/core/Engine'
import { SimulationManager } from '../src/simulation/SimulationManager'
import type { EnterpriseSceneData } from '../src/types/EngineTypes'

const backend={points:[{id:'P1',name:'Paper point',material:'Paper',fill_percent:90,mass_kg:18,trip_minutes:14}],vehicles:[{id:'V1',max_mass_kg:30,max_minutes:25,available:true}],shift:{state:'READY',completed:[]}}
const plan={assignments:{V1:['P1']},urgent_served:['P1'],total_mass_kg:18,vehicle_minutes:{V1:14},remaining_limits:{V1:{mass_kg:12,minutes:11}},deferred:[],rejection_reasons:{},objective:{urgent_count:1,total_mass_kg:18,total_minutes:14}}

describe('backend adapter boundary',()=>{
  it('does not invent coordinates or container capacity absent from backend',()=>{
    const adapter=new GreenTechBackendAdapter(),snapshot={points:backend.points,vehicles:backend.vehicles,shift:backend.shift},result=adapter.mapToScene(snapshot,'live-site','Live site',{})
    expect(result.unplacedIds).toEqual(['P1','V1']);expect(result.scene.containers).toHaveLength(0)
    const placed=adapter.mapToScene(snapshot,'live-site','Live site',{P1:{x:10,y:0,z:3},V1:{x:0,y:0,z:0}})
    expect(placed.scene.containers[0].position).toEqual({x:10,y:0,z:3});expect(placed.scene.containers[0].capacityKg).toBeNull();expect(placed.scene.routes).toEqual([])
  })
  it('uses the existing API contract for a vehicle failure and exact re-optimization',async()=>{
    const calls:Array<{url:string;method:string;body?:any}>=[]
    const fetcher:typeof fetch=async(input,init={})=>{const url=String(input),method=init.method??'GET';let payload:any
      if(url.endsWith('/points'))payload=backend.points
      else if(url.endsWith('/vehicles'))payload=backend.vehicles
      else if(url.endsWith('/shift'))payload=backend.shift
      else if(url.endsWith('/vehicles/V1'))payload=JSON.parse(String(init.body))
      else if(url.endsWith('/optimize'))payload=plan
      else throw new Error(`Unexpected API path: ${url}`)
      calls.push({url,method,body:init.body?JSON.parse(String(init.body)):undefined})
      return new Response(JSON.stringify(payload),{status:200,headers:{'content-type':'application/json'}})
    }
    const adapter=new GreenTechBackendAdapter('http://mock/api',fetcher),engine=new Engine()
    const scene:EnterpriseSceneData={id:'live',name:'Live yard',units:'meters',origin:{x:0,y:0,z:0},containers:[{id:'P1',type:'container',position:{x:2,y:0,z:1},material:'Paper',capacityKg:null,estimatedMassKg:18,fillPercent:90,priority:1,status:'idle'}],trucks:[{id:'V1',type:'truck',position:{x:0,y:0,z:0},capacityKg:30,loadKg:null,status:'available',speedMps:0,active:true}],buildings:[],roads:[],loadingPoints:[],unloadingPoints:[],routes:[]}
    engine.setEnterprise(scene)
    const result=await new SimulationManager(engine,adapter).dispatch({type:'vehicle-failure',vehicleId:'V1'})
    expect(result.accepted).toBe(true);expect(result.plan).toEqual(plan);expect(engine.getEnterprise()!.trucks[0].status).toBe('broken');expect(engine.getEnterprise()!.trucks[0].assignedPointIds).toEqual(['P1'])
    expect(calls.map(call=>`${call.method} ${call.url.split('/api')[1]}`)).toEqual(['GET /points','GET /vehicles','GET /shift','PUT /vehicles/V1','POST /optimize'])
    expect(calls[3].body.available).toBe(false);await engine.dispose()
  })
})
