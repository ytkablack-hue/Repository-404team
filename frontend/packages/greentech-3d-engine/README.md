# `@greentech/3d-engine`

Design-independent React Three Fiber engine for an industrial recycling yard. It provides a typed scene model, procedural fallback geometry, GLTF/GLB loading, scene objects, route animation, object selection, camera controls, simulation events, and the current GREENPULSE backend adapter. It does not create Dashboard panels, navigation, or product styling.

## Build and test

From `frontend/`:

```powershell
npm install
npm run build:engine
npm run test:engine
```

The engine is a workspace package. `npm run build` builds the library and existing frontend. Current tests exercise scene contracts, route motion, selection, module lifecycle, coordinate mapping, and the existing API failure/replan contract.

## Minimal use

```tsx
import { useMemo } from 'react'
import {
  Engine, EngineCanvas, createDemoEnterprise,
  GreenTechBackendAdapter, SimulationManager,
} from '@greentech/3d-engine'

export function YardScene() {
  const engine = useMemo(() => new Engine(), [])
  const demo = useMemo(() => createDemoEnterprise(), [])
  const simulation = useMemo(() => new SimulationManager(
    engine,
    new GreenTechBackendAdapter('http://localhost:8000/api'),
  ), [engine])

  return <EngineCanvas
    engine={engine}
    data={demo}
    style={{ height: 620 }}
    onObjectSelect={object => console.log('selected', object)}
  />
}
```

The caller owns the `Engine` lifetime. Call `await engine.dispose()` when permanently removing it. The example mock is intentionally separate from live backend data; it is never sent to SQLite.

## Public engine API

- `new Engine()` creates a per-scene Zustand store, typed event manager, default asset registry, model roles, route manager, and extension registry.
- `engine.setEnterprise(data)` validates IDs, meter coordinates, object dimensions, and route-to-truck references; then atomically publishes the scene.
- `engine.updateContainer(id, patch)` / `engine.updateTruck(id, patch)` change one object without replacing the entire scene list.
- `engine.updateRoutes(routes)` changes route data in place; truck animation eases from its current position to the new path.
- `engine.selectObject(id|null)`, `engine.selectById(id)`, `engine.hoverObject(id|null)`, `engine.getSelectedObject()` drive selection without building information panels.
- `engine.focusObject(id)` and `engine.camera?.reset()` focus or reset the camera after the canvas mounts. `CameraManager` can also be used directly.
- `engine.setRunning(bool)`, `engine.setSpeedMultiplier(number)`, and `engine.setRouteVisible(id, bool)` control the animated scene.
- `engine.on(eventName, handler)` subscribes to typed selection, hover, scene, route, camera, simulation, asset-error, and disposal events. It returns an unsubscribe callback.
- `new SimulationManager(engine, adapter?)` dispatches container-fill, vehicle-failure/restoration, per-trip traffic-delay, and local road-availability events.

Example selection and camera binding:

```ts
const unsubscribe = engine.on('object-select', selection => {
  if (selection) engine.focusObject(selection.id)
})
engine.selectById('container-12')
unsubscribe()
```

Fill state bands are `low` (<50), `medium` (50–84), `high` (85–94), and `critical` (95–100). Priority is derived at 85% and above.

## Scene data and coordinate convention

`EnterpriseSceneData.units` is fixed to `meters`. Coordinates use Three.js axes: **x east/west, y up, z north/south**. Positions are absolute within the scene origin. Scene IDs and all selectable object IDs must be unique. `ContainerObject.capacityKg` is nullable because the current backend has no container-capacity field; `estimatedMassKg` retains the backend's per-trip mass estimate without mislabeling it as capacity.

The `createDemoEnterprise()` fixture contains 24 containers, 4 vehicles, 3 ordered mock routes, 4 buildings, a road network, load/unload points, and repeated vegetation instances. It is deterministic for tests and presentation work only.

## GLB/GLTF assets and replacements

The GreenTech Asset Pack 1 vehicle and container GLBs are included under `frontend/public/3d-assets/` and load directly in the viewer. For replacement or additional resources, use these paths:

```text
vehicles/      truck_compact.glb, truck_medium.glb, truck_large.glb
containers/    container_plastic.glb, container_paper.glb, container_glass.glb
buildings/     factory_main.glb, warehouse_default.glb
environment/   optional environment GLB files
textures/      registered image textures
materials/     material definitions are registered in TypeScript
```

If a registered file is missing or invalid, the scene emits `asset-error` and renders its procedural Three.js object.

Register or replace resources without changing simulation logic:

```ts
engine.assets.register({
  id: 'fleet.electric-van', kind: 'gltf',
  url: '/3d-assets/vehicles/electric-van.glb', replaceable: true,
})
engine.models.register('truck_default', 'fleet.electric-van')

engine.assets.register({
  id: 'surface.gravel', kind: 'texture',
  url: '/3d-assets/textures/gravel.webp', replaceable: true,
})
engine.assets.register({
  id: 'material.gravel', kind: 'material',
  color: '#879087', roughness: .95, mapAssetId: 'surface.gravel',
})
```

`AssetLoader` caches loads by URL/asset ID, clones model hierarchies for scene instances (including skinned meshes), reports contextual load errors, and releases cached geometries, materials, and textures on engine disposal. The truck renderer selects compact/medium/large assets from `vehicleType`, matches the pack's +Z-forward orientation, plays the embedded `WheelSpin` clip while routed vehicles move, and maps selected/broken/loading states to the pack's `body` and `state_lamp` nodes. Custom material definitions are available through `loadMaterial`.

The application uses a single persistent fullscreen live scene behind floating operational windows. Asset Pack 1.1.0 supplies its static industrial-yard environment and the registered vehicle/container models. Backend data has no coordinates or ordered routes yet, so production rendering does not place live containers or trucks at guessed positions. Demo fixtures remain available to engine tests and isolated development only. Pack manifests, animation keyframes, previews, and integration notes are retained in `assets/pack1/`.

`ProceduralCity` builds a deterministic surrounding city from `environmentSeed` using instanced roads, buildings, parks, trees, and street lights. The browser stores the seed and the system navigation can regenerate the scenery. `VehicleAnimationController` validates the IDLE → DRIVING → APPROACHING_CONTAINER → STOPPING → SERVICING → LOADING → RETURNING_TO_ROUTE sequence; the truck renderer plays the pack's wheel, steering, loading, and unloading clips for the corresponding motion state. Container models play their lid clips on service state changes and scale their fill gauge from backend fill percentage.

Live route movement and container servicing require route coordinates and matching waypoint IDs. GREENPULSE's current API does not expose those fields, so the engine rejects a start/approach animation command without a real route instead of moving a truck along an invented path. Completed-shift container state can still trigger its lid animation when the backend supplies a placed container.

## Extending the engine with code modules

Modules have their own implementation and typed `EngineModule` interface. Registration initializes once; disposal unregisters listeners/resources in reverse order.

```ts
import { createSceneDiagnosticsModule } from '@greentech/3d-engine'
await engine.registerModule(createSceneDiagnosticsModule(summary => {
  console.info('scene changed', summary)
}))
await engine.modules.unregister('scene-diagnostics')
```

For a new extension, add a source file under `src/modules/`, implement `id`, optional `version`, `initialize(engine)`, and optional `dispose()`, then export it from `src/index.ts`. Modules may subscribe to engine events; they must unsubscribe in `dispose`.

## Existing GREENPULSE backend integration

`GreenTechBackendAdapter` uses the endpoints that currently exist:

- `GET /api/points`, `GET /api/vehicles`, `GET /api/shift`
- `PUT /api/points`, `PUT /api/vehicles/{vehicle_id}`
- `POST /api/optimize`, `POST /api/simulation/traffic`

`mapToScene(snapshot, sceneId, sceneName, coordinates, supplement)` requires explicit positions keyed by real point/vehicle IDs. IDs without coordinates are returned in `unplacedIds` and omitted from the 3D scene; it does not invent a layout. A caller can pass separately sourced buildings, roads, loading/unloading points, and ordered routes as `supplement`.

### Backend fields and endpoints that do not exist

The current API has no geographic coordinates, container capacity, vehicle type/current GPS/load/speed, road graph or segment state, ordered route waypoints, loading/unloading locations, or route query endpoint. The optimizer returns **sets of point assignments and independent depot-return times**, not drivable route polylines. Therefore the adapter does not derive geographic routes from the assignment order, calculate distance, or feed a local road closure into the optimizer.

The traffic simulation can use the existing `POST /api/simulation/traffic` endpoint only when affected point IDs are provided; it adds minutes to those independent round-trip times and invokes the real backend optimizer. Vehicle failure changes `available` through the existing vehicle update and invokes `/api/optimize`. Road availability without mapped affected point IDs is visual/local state and the result explicitly says the current optimizer did not receive that closure.

To support a live geospatial digital twin, a backend contract is still needed for point coordinates/capacity, vehicle telemetry/type, road geometry/availability, ordered route polylines, and route response after optimization. Until then, use explicit external coordinates or the clearly isolated demo fixture.
