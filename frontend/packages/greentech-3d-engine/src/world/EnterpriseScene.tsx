import { useEffect } from 'react'
import type { EnterpriseSceneData } from '../types/EngineTypes'
import { useEngine } from '../core/EngineContext'
import { useEngineState } from '../state/useEngineState'
import { Environment } from './Environment'
import { Roads } from './Roads'
import { Buildings } from './Buildings'
import { Vegetation } from './Vegetation'
import { Container } from '../objects/Container'
import { Truck } from '../objects/Truck'
import { LoadingPoint } from '../objects/LoadingPoint'
import { UnloadingPoint } from '../objects/UnloadingPoint'
import { RouteRenderer } from '../routes/RouteRenderer'
import { ProceduralCity } from './ProceduralCity'
import { IndustrialYard } from './IndustrialYard'

export function EnterpriseScene({data:initialData}:{data:EnterpriseSceneData}){
  const engine=useEngine(),data=useEngineState(engine,s=>s.enterprise)??initialData,visible=useEngineState(engine,s=>s.routeVisibility)
  useEffect(()=>{if(engine.getEnterprise()!==initialData)engine.setEnterprise(initialData)},[engine,initialData])
  const routeByVehicle=new Map(data.routes.map(route=>[route.vehicleId,route]))
  return <Environment><ProceduralCity layout={data.cityLayout}/><IndustrialYard anchor={data.industrialSite}/><Roads roads={data.roads}/><Buildings items={data.buildings}/><Vegetation items={data.vegetation}/>{data.loadingPoints.map(item=><LoadingPoint key={item.id} data={item}/>)}{data.unloadingPoints.map(item=><UnloadingPoint key={item.id} data={item}/>)}{data.routes.map(route=><RouteRenderer key={route.id} route={route} visible={visible[route.id]??route.visible!==false}/>)}{data.containers.map(item=><Container key={item.id} data={item}/>)}{data.trucks.map(item=><Truck key={item.id} data={item} route={item.routeId?data.routes.find(route=>route.id===item.routeId):routeByVehicle.get(item.id)}/>)}</Environment>
}

