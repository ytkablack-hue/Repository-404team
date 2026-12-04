import type { EnterpriseRoute, RouteChange } from '../types/RouteTypes'
export class RouteManager {
  private routes=new Map<string,EnterpriseRoute>()
  constructor(private onChange?:(change:RouteChange)=>void){}
  setRoutes(routes:EnterpriseRoute[]):void{const next=new Map(routes.map(route=>[route.id,route]));for(const[id,route]of next){const previous=this.routes.get(id)??null;if(previous!==route)this.onChange?.({routeId:id,previous,current:route,at:Date.now()})}for(const[id,previous]of this.routes)if(!next.has(id))this.onChange?.({routeId:id,previous,current:null,at:Date.now()});this.routes=next}
  updateRoute(routeId:string,route:EnterpriseRoute|null):void{const previous=this.routes.get(routeId)??null;if(route)this.routes.set(routeId,route);else this.routes.delete(routeId);this.onChange?.({routeId,previous,current:route,at:Date.now()})}
  get(routeId:string):EnterpriseRoute|undefined{return this.routes.get(routeId)}
  list():EnterpriseRoute[]{return [...this.routes.values()]}
  clear():void{for(const route of this.routes.values())this.onChange?.({routeId:route.id,previous:route,current:null,at:Date.now()});this.routes.clear()}
}
