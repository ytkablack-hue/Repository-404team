import { Vector3, type Camera } from 'three'
import type { Vec3 } from '../types/ObjectTypes'
export type OrbitControlLike={target:Vector3;update:()=>void}
export class CameraManager {
  private initialPosition:Vector3;private initialTarget=new Vector3()
  constructor(private camera:Camera,private controls?:OrbitControlLike){this.initialPosition=camera.position.clone();if(controls)this.initialTarget.copy(controls.target)}
  focus(position:Vec3,distance=18):void{const target=new Vector3(position.x,position.y,position.z);this.camera.position.set(target.x+distance*.7,target.y+distance*.65,target.z+distance*.7);if(this.controls){this.controls.target.copy(target);this.controls.update()}else this.camera.lookAt(target)}
  reset():void{this.camera.position.copy(this.initialPosition);if(this.controls){this.controls.target.copy(this.initialTarget);this.controls.update()}else this.camera.lookAt(0,0,0)}
  setPosition(position:Vec3):void{this.camera.position.set(position.x,position.y,position.z);this.controls?.update()}
  get position():Vec3{return{x:this.camera.position.x,y:this.camera.position.y,z:this.camera.position.z}}
}
