import { describe,expect,it } from 'vitest'
import { generateCityLayout } from '../src/world/ProceduralCity'
import { VehicleAnimationController } from '../src/simulation/VehicleAnimationController'

describe('seeded city and vehicle animations',()=>{
  it('repeats the same city for the same seed and changes it for another seed',()=>{const first=generateCityLayout(18723);expect(generateCityLayout(18723)).toEqual(first);expect(generateCityLayout(18724)).not.toEqual(first);expect(first.roads.length).toBeGreaterThan(10);expect(first.buildings.length).toBeGreaterThan(20);expect(first.tree_crowns.length).toBeGreaterThan(10)})
  it('keeps generated buildings clear of the generated road network',()=>{const city=generateCityLayout(424242);for(const building of city.buildings)for(const road of city.roads){const overlapX=Math.abs(building.x-road.x)<(building.sx+road.sx)/2,overlapZ=Math.abs(building.z-road.z)<(building.sz+road.sz)/2;expect(overlapX&&overlapZ).toBe(false)}})
  it('keeps every generated road connected through intersections and site access roads',()=>{const roads=generateCityLayout(9).roads,seen=new Set<number>([0]),queue=[0];while(queue.length){const index=queue.shift()!,road=roads[index];roads.forEach((other,next)=>{if(seen.has(next))return;const touchesX=Math.abs(road.x-other.x)<=(road.sx+other.sx)/2,touchesZ=Math.abs(road.z-other.z)<=(road.sz+other.sz)/2;if(touchesX&&touchesZ){seen.add(next);queue.push(next)}})}expect(seen.size).toBe(roads.length)})
  it('accepts a service cycle in order and rejects skipping its safety states',()=>{const machine=new VehicleAnimationController();expect(machine.transition('load').accepted).toBe(false);for(const command of ['start-route','approach-container','brake','service','load','resume-route','continue-route','complete'] as const)expect(machine.transition(command).accepted).toBe(true);expect(machine.state).toBe('COMPLETED')})
})
