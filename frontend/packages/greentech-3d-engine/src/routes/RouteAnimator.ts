import { CatmullRomCurve3,Vector3 } from 'three'
import type { EnterpriseRoute } from '../types/RouteTypes'
export type RoutePose={position:Vector3;tangent:Vector3;progress:number}
export class RouteAnimator {
  private route:EnterpriseRoute|null=null;private curve:CatmullRomCurve3|null=null;private progress=0;private running=true;private speedMultiplier=1;private previousPosition:Vector3|null=null;private blendLeft=0;private readonly blendDuration=.45
  constructor(route?:EnterpriseRoute){if(route)this.setRoute(route)}
  setRoute(route:EnterpriseRoute|null):void{this.previousPosition=this.sample()?.position.clone()??null;this.route=route;this.curve=route&&route.points.length>=2?new CatmullRomCurve3(route.points.map(p=>new Vector3(p.x,p.y,p.z)),route.loop??false,'centripetal'):null;this.progress=route?.progress??0;this.blendLeft=this.previousPosition&&this.curve?this.blendDuration:0}
  setRunning(running:boolean):void{this.running=running}
  setSpeedMultiplier(speed:number):void{if(!Number.isFinite(speed)||speed<0)throw new RangeError('Speed multiplier must be non-negative');this.speedMultiplier=speed}
  tick(deltaSeconds:number):RoutePose|null{if(!this.curve||!this.route)return null;if(this.running){const speed=this.route.speedMps??0;this.progress+=Math.max(0,deltaSeconds)*speed*this.speedMultiplier/Math.max(this.curve.getLength(),.001);if(this.route.loop)this.progress%=1;else this.progress=Math.min(1,this.progress)}const target=this.curve.getPointAt(this.progress);if(this.blendLeft>0&&this.previousPosition){this.blendLeft=Math.max(0,this.blendLeft-Math.max(0,deltaSeconds));const eased=1-this.blendLeft/this.blendDuration;target.lerpVectors(this.previousPosition,target,eased);if(!this.blendLeft)this.previousPosition=null}return{position:target,tangent:this.curve.getTangentAt(this.progress),progress:this.progress}}
  private sample():RoutePose|null{if(!this.curve)return null;return{position:this.curve.getPointAt(this.progress),tangent:this.curve.getTangentAt(this.progress),progress:this.progress}}
}
