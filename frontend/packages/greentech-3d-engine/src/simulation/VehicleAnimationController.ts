export type VehicleAnimationState='IDLE'|'DRIVING'|'APPROACHING_CONTAINER'|'STOPPING'|'SERVICING'|'LOADING'|'RETURNING_TO_ROUTE'|'FAILED'|'COMPLETED'
export type VehicleAnimationCommand='start-route'|'approach-container'|'brake'|'service'|'load'|'resume-route'|'continue-route'|'complete'|'fail'|'restore'
const transitions:Record<VehicleAnimationCommand,Partial<Record<VehicleAnimationState,VehicleAnimationState>>>= {
  'start-route':{IDLE:'DRIVING',COMPLETED:'DRIVING'},'approach-container':{DRIVING:'APPROACHING_CONTAINER'},
  brake:{DRIVING:'STOPPING',APPROACHING_CONTAINER:'STOPPING'},service:{STOPPING:'SERVICING'},load:{SERVICING:'LOADING'},
  'resume-route':{SERVICING:'RETURNING_TO_ROUTE',LOADING:'RETURNING_TO_ROUTE'},'continue-route':{RETURNING_TO_ROUTE:'DRIVING'},
  complete:{DRIVING:'COMPLETED',RETURNING_TO_ROUTE:'COMPLETED'},fail:{IDLE:'FAILED',DRIVING:'FAILED',APPROACHING_CONTAINER:'FAILED',STOPPING:'FAILED',SERVICING:'FAILED',LOADING:'FAILED',RETURNING_TO_ROUTE:'FAILED'},restore:{FAILED:'IDLE'}
}
export class VehicleAnimationController{
  private current:VehicleAnimationState='IDLE'
  get state():VehicleAnimationState{return this.current}
  transition(command:VehicleAnimationCommand):{accepted:boolean;previous:VehicleAnimationState;state:VehicleAnimationState}{const previous=this.current,next=transitions[command][previous];if(!next)return{accepted:false,previous,state:previous};this.current=next;return{accepted:true,previous,state:next}}
  synchronize(state:VehicleAnimationState):void{this.current=state}
}
