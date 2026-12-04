import type { RoadObject } from '../types/ObjectTypes'
export class TrafficSimulation {
  static delay(road:RoadObject,delayMinutes:number):RoadObject{if(!Number.isFinite(delayMinutes)||delayMinutes<0)throw new RangeError('Traffic delay must be non-negative');return{...road,delayMinutes:(road.delayMinutes??0)+delayMinutes}}
  static setAvailability(road:RoadObject,available:boolean):RoadObject{return{...road,available}}
}
