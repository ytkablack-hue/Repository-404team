import type { ContainerObject, FillBand } from '../types/ObjectTypes'
import { fillBand } from '../core/Validation'
export class ContainerState {
  static band(fillPercent:number):FillBand{return fillBand(fillPercent)}
  static priority(fillPercent:number):number{return fillPercent>=85?1:0}
  static apply(container:ContainerObject,fillPercent:number,at=new Date().toISOString()):ContainerObject{
    fillBand(fillPercent)
    return{...container,fillPercent,priority:ContainerState.priority(fillPercent),history:[...(container.history??[]),{at,event:'fill-updated',fillPercent}]}
  }
}
