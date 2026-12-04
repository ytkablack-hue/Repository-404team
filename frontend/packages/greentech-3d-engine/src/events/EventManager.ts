import type { EngineEventMap } from '../types/EngineTypes'
type Listener<T>=(event:T)=>void
export class EventManager {
  private listeners=new Map<keyof EngineEventMap,Set<Listener<any>>>()
  on<K extends keyof EngineEventMap>(type:K,listener:Listener<EngineEventMap[K]>):()=>void{
    const set=this.listeners.get(type)??new Set();set.add(listener);this.listeners.set(type,set)
    return()=>{set.delete(listener);if(!set.size)this.listeners.delete(type)}
  }
  emit<K extends keyof EngineEventMap>(type:K,event:EngineEventMap[K]):void{for(const listener of this.listeners.get(type)??[])listener(event)}
  clear():void{this.listeners.clear()}
  listenerCount(type?:keyof EngineEventMap):number{return type?this.listeners.get(type)?.size??0:[...this.listeners.values()].reduce((n,s)=>n+s.size,0)}
}
