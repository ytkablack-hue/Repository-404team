import type { Engine } from '../core/Engine'
export type RouteMotion={progress:number;speedMps:number}
const motions=new WeakMap<Engine,Map<string,RouteMotion>>()
export function publishRouteMotion(engine:Engine,routeId:string,motion:RouteMotion){let current=motions.get(engine);if(!current){current=new Map();motions.set(engine,current)}current.set(routeId,motion)}
export function readRouteMotion(engine:Engine,routeId:string):RouteMotion{return motions.get(engine)?.get(routeId)??{progress:0,speedMps:0}}
