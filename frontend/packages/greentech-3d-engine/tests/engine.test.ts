import { describe,expect,it,vi } from 'vitest'
import { Engine } from '../src/core/Engine'
import { fillBand,validateSceneData } from '../src/core/Validation'
import { createDemoEnterprise } from '../src/demo/createDemoEnterprise'
import { RouteAnimator } from '../src/routes/RouteAnimator'
import { ContainerState } from '../src/simulation/ContainerState'
import { VehicleFailure } from '../src/simulation/VehicleFailure'
import { AssetRegistry } from '../src/assets/AssetRegistry'
import { ModelRegistry } from '../src/assets/ModelRegistry'

describe('3D engine core contracts',()=>{
  it('creates the requested isolated deterministic industrial-yard scenario',()=>{const a=createDemoEnterprise(),b=createDemoEnterprise();expect(a.containers).toHaveLength(24);expect(a.trucks).toHaveLength(4);expect(a.routes).toHaveLength(3);expect(a.buildings.length).toBeGreaterThanOrEqual(3);expect(a).toEqual(b);expect(()=>validateSceneData(a)).not.toThrow()})
  it('derives fill bands and urgent priority from backend fill thresholds',()=>{expect(fillBand(20)).toBe('low');expect(fillBand(50)).toBe('medium');expect(fillBand(85)).toBe('high');expect(fillBand(95)).toBe('critical');expect(ContainerState.priority(84)).toBe(0);expect(ContainerState.priority(85)).toBe(1);expect(()=>fillBand(101)).toThrow()})
  it('rejects duplicated scene object IDs',()=>{const scene=createDemoEnterprise();scene.trucks[0].id=scene.containers[0].id;expect(()=>validateSceneData(scene)).toThrow(/Duplicate/)} )
  it('exposes selection, route changes, and module lifecycles through Engine',async()=>{const engine=new Engine(),scene=createDemoEnterprise(),picked=vi.fn(),changed=vi.fn();engine.setEnterprise(scene);engine.on('object-select',picked);engine.on('route-change',changed);engine.selectById(scene.containers[0].id);expect(picked).toHaveBeenCalledWith(expect.objectContaining({id:scene.containers[0].id,type:'container'}));engine.updateRoutes(scene.routes.slice(1));expect(changed).toHaveBeenCalledWith(expect.objectContaining({routeId:'demo-route-1',route:null}));let active=false;await engine.registerModule({id:'test-module',initialize(){active=true},dispose(){active=false}});expect(active).toBe(true);await engine.dispose();expect(active).toBe(false)})
  it('preserves user route visibility when only the seeded environment changes',()=>{const engine=new Engine(),scene=createDemoEnterprise(),routeId=scene.routes[0].id;engine.setEnterprise(scene);engine.setRouteVisible(routeId,false);engine.setEnterprise({...scene,environmentSeed:987});expect(engine.store.getState().routeVisibility[routeId]).toBe(false)})
  it('moves along a route only while running and begins changed routes at current position',()=>{const route=createDemoEnterprise().routes[0],animator=new RouteAnimator(route);animator.setRunning(false);const still=animator.tick(1)!.position.clone();animator.tick(1);expect(animator.tick(1)!.position.distanceTo(still)).toBeLessThan(.001);animator.setRunning(true);const moving=animator.tick(.5)!.position.clone();expect(moving.distanceTo(still)).toBeGreaterThan(0);const replacement={...route,points:route.points.map(p=>({...p,x:p.x+40}))};animator.setRoute(replacement);expect(animator.tick(.01)!.position.distanceTo(moving)).toBeLessThan(5)})
  it('returns a failed truck to stationary failure status and supports replacement models',()=>{const truck=createDemoEnterprise().trucks[0],failed=VehicleFailure.fail(truck);expect(failed.status).toBe('broken');expect(failed.speedMps).toBe(0);const assets=new AssetRegistry();assets.register({id:'custom',kind:'gltf',url:'/custom.glb'});expect(assets.get('custom').url).toBe('/custom.glb');const models=new ModelRegistry();models.register('truck_default','custom');expect(models.resolve('truck_default')).toBe('custom')})
})
