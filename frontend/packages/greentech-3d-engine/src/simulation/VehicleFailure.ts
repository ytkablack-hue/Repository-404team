import type { TruckObject } from '../types/ObjectTypes'
export class VehicleFailure {
  static fail(vehicle:TruckObject):TruckObject{return{...vehicle,status:'broken',active:true,speedMps:0,progress:vehicle.progress??0}}
  static restore(vehicle:TruckObject):TruckObject{return{...vehicle,status:'available',active:true}}
}
