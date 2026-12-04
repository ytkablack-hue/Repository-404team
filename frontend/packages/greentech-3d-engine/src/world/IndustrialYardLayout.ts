import type { SpatialAnchor } from './CityTypes'

export type YardBox={id:string;x:number;z:number;width:number;depth:number;rotation:number}
export type YardFence={id:string;x:number;z:number;length:number;rotation:number}
export type IndustrialYardPlan={anchor:{x:number;z:number;rotation:number};buildings:YardBox[];fences:YardFence[];yard:{x:number;z:number;width:number;depth:number;rotation:number}}

/** Shared visual/physical plan for the fenced depot; its east driveway has no gate. */
export function createIndustrialYardPlan(anchor?:SpatialAnchor):IndustrialYardPlan|null{
  if(!anchor)return null
  const rotation=anchor.rotation??0,box=(id:string,x:number,z:number,width:number,depth:number):YardBox=>({id,x,z,width,depth,rotation:0})
  const fence=(id:string,x:number,z:number,length:number,angle:number):YardFence=>({id,x,z,length,rotation:angle})
  const fences=[
    fence('fence-west',-20,0,36,Math.PI/2),fence('fence-north',0,-18,40,0),fence('fence-south-west',-11,18,18,0),fence('fence-south-east',11,18,18,0),
    fence('fence-east-north',20,-10.6,14.8,Math.PI/2),fence('fence-east-south',20,10.6,14.8,Math.PI/2)
  ]
  return{anchor:{x:anchor.x,z:anchor.z,rotation},yard:{x:0,z:0,width:40,depth:36,rotation:0},buildings:[box('recycling-warehouse',-8,7,16,10),box('loading-bay',-8,.8,13,1.8)],fences}
}

export function industrialYardColliders(anchor?:SpatialAnchor):YardBox[]{
  const plan=createIndustrialYardPlan(anchor);if(!plan)return[]
  const site=plan.anchor,c=Math.cos(site.rotation),s=Math.sin(site.rotation),world=(item:YardBox)=>({...item,x:site.x+item.x*c+item.z*s,z:site.z-item.x*s+item.z*c,rotation:site.rotation+item.rotation})
  return[...plan.buildings,...plan.fences.map(fence=>({id:fence.id,x:fence.x,z:fence.z,width:fence.length,depth:.22,rotation:fence.rotation}))].map(world)
}
