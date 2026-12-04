import { createStore, type StoreApi } from 'zustand/vanilla'
import type { EnterpriseSceneData, ObjectSelection } from '../types/EngineTypes'
import type { EnterpriseRoute } from '../types/RouteTypes'
export type EngineState={enterprise:EnterpriseSceneData|null;selected:ObjectSelection|null;hovered:ObjectSelection|null;running:boolean;speedMultiplier:number;routeVisibility:Record<string,boolean>;setEnterprise:(data:EnterpriseSceneData)=>void;select:(value:ObjectSelection|null)=>void;hover:(value:ObjectSelection|null)=>void;setRunning:(value:boolean)=>void;setSpeed:(value:number)=>void;setRouteVisible:(id:string,visible:boolean)=>void;replaceRoute:(routeId:string,route:EnterpriseRoute|null)=>void}
export function createEngineStore(initial:EnterpriseSceneData|null=null):StoreApi<EngineState>{
  return createStore<EngineState>((set)=>({enterprise:initial,selected:null,hovered:null,running:false,speedMultiplier:1,routeVisibility:{},
    setEnterprise:data=>set(state=>({enterprise:data,routeVisibility:Object.fromEntries(data.routes.map(route=>[route.id,state.routeVisibility[route.id]??route.visible!==false]))})),
    select:selected=>set({selected}),hover:hovered=>set({hovered}),setRunning:running=>set({running}),
    setSpeed:speedMultiplier=>{if(!Number.isFinite(speedMultiplier)||speedMultiplier<0)throw new RangeError('Speed multiplier must be non-negative');set({speedMultiplier})},
    setRouteVisible:(id,visible)=>set(s=>({routeVisibility:{...s.routeVisibility,[id]:visible}})),
    replaceRoute:(routeId,route)=>set(s=>{if(!s.enterprise)return s;const routes=s.enterprise.routes.filter(r=>r.id!==routeId);if(route)routes.push(route);return{enterprise:{...s.enterprise,routes}}})
  }))
}
