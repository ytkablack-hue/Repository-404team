import type { EnterpriseSceneData, ObjectSelection } from '../types/EngineTypes'
import { validateSceneData } from './Validation'
import { EventManager } from '../events/EventManager'
import type { RouteChange } from '../types/RouteTypes'
export class SceneManager {
  private current:EnterpriseSceneData|null=null
  constructor(private events:EventManager,private onChange:(data:EnterpriseSceneData)=>void){}
  setEnterprise(data:EnterpriseSceneData):void{validateSceneData(data);this.current=data;this.onChange(data);this.events.emit('scene-update',data)}
  select(object:ObjectSelection|null):void{this.events.emit('object-select',object)}
  hover(object:ObjectSelection|null):void{this.events.emit('object-hover',object)}
  changeRoute(change:RouteChange):void{if(this.current)this.events.emit('route-change',{routeId:change.routeId,route:change.current})}
}
