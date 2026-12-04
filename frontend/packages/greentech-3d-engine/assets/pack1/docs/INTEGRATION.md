# GreenTech 3D assets — Three.js integration (pack 1: containers + garbage trucks)

Version 1.0.0. Visual assets only; no engine logic is shipped.

## Conventions (all GLB files)
- Y-up, 1 unit = 1 metre, right-handed (glTF standard).
- Origin = bottom-centre of the object on the ground. Front of the object = **+Z**.
- Every node name inside one file is unique. Material names (`GT_*`) are identical across all files and `materials/materials.json`.
- Interactive nodes carry `extras.gt_role` (see below). In Three.js these arrive in `node.userData`.
- No image textures in this pack: materials are PBR factors only. UVs exist (world-scale metres) for the future texture stage.
- Metallic materials look dark without an environment map. Set `scene.environment` (e.g. `RoomEnvironment` via `PMREMGenerator`).

## Loading
```js
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
const gltf = await new GLTFLoader().loadAsync('/greentech-assets/vehicles/truck_large.glb');
const root = gltf.scene;                       // named after asset_id
const byRole = {};                             // role -> nodes
root.traverse(o => { const r = o.userData.gt_role; if (r) (byRole[r] ??= []).push(o); });
```

## Materials are shared: clone before per-object changes
GLTFLoader gives all instances of one loaded file the same material objects. Changing colour on a shared material changes every instance. For per-object state, clone first:
```js
root.traverse(o => { if (o.isMesh) o.material = o.material.clone(); });   // once per spawned instance
// or Object3D.clone() the scene per instance and clone materials of the meshes you will tint
```

## Node roles
| gt_role | Where | Drive it by |
|---|---|---|
| `lid` | containers (`Lid`, or `Lid_L`/`Lid_R` on large container) | clip `LidOpen` / `LidClose`, or rotate about the axis in `gt_open_axis` (0 … `gt_open_deg`) |
| `fill_gauge` | `FillGauge_Bar` (pivot at bottom) | `node.scale.y = clamp(fill, 0.001, 1)`; tint its cloned material `GT_FillIndicator` |
| `state_lamp` | `StateLamp` on every container and truck | set `material.color` and `material.emissive` on the cloned `GT_StateIndicator` |
| `body` | `Body` | cloned material: colour / emissive for Selected, Disabled |
| `wheel` | `Wheel_*` | clip `WheelSpin` (loop, 1 rev/s at timeScale 1) or `rotation.x += speed/radius*dt` (positive = rolling toward +Z) |
| `steer` | `Steer_F_L`, `Steer_F_R` | `rotation.y` in about ±30° (clip `SteerSweep` shows the range) |
| `tipper` | `Body_Tipper` (pivot at rear-bottom edge) | `rotation.x` 0 … -45° (negative raises the front) |
| `tailgate` | `Tailgate` (hinged at top rear) | `rotation.x` 0 … +75° |
| `lifter`, `packer` | inside tailgate hopper | `Lifter.rotation.x` 0 … +150°; `Packer.position.z` -0.58 … -0.10 |

## Animation clips (embedded in the GLB, names are stable)
| Asset | Clips |
|---|---|
| all containers | `LidOpen` (≈0.8–1.0 s), `LidClose` |
| trucks | `WheelSpin` (1 s, loop), `SteerSweep` (3 s), `Loading` (5 s), `Unloading` (11 s, tailgate → tip → hold → return) |

```js
const mixer = new THREE.AnimationMixer(root);
const clip = THREE.AnimationClip.findByName(gltf.animations, 'LidOpen');
const a = mixer.clipAction(clip); a.setLoop(THREE.LoopOnce); a.clampWhenFinished = true; a.play();
// each frame: mixer.update(dt)
```
Keyframe sources are also in `animations/<asset>.anim.json`. Clips use LINEAR sampling on rotation/translation only (no morph targets, no skinning), so they play with the stock `AnimationMixer`.
Do not run `WheelSpin`/`SteerSweep` and a script that writes the same node rotation at once; one of them wins per frame.

## Visual states (suggested mapping, engine owner decides final values)
State is never baked into textures. Everything below is a runtime material or node change.
| State | Suggested change |
|---|---|
| Normal | `StateLamp`: green `#2EBD6B` |
| Warning | `StateLamp`: amber `#F2A900` |
| Critical | `StateLamp`: red `#D93025`, optional emissive pulse |
| Selected | raise `emissive` on the cloned `Body` material, or postprocess outline on the root |
| Disabled | desaturate / darken cloned body colour, `StateLamp` grey `#6B7075` |
| Active | animate a clip (trucks: `WheelSpin`) and/or lamp pulse |

## Folder map
```
containers/*.glb  vehicles/*.glb  materials/{material_library.glb,materials.json}
animations/*.anim.json  previews/*.png  manifests/{containers,vehicles,materials}.json
tools/  (Python sources that regenerate everything: python3 tools/build_all.py ; python3 tools/validate_glb.py)
```
Previews are produced by a small software rasteriser for layout checks, not by Three.js, so they do not show PBR shading.

## Budgets (pack 1)
Containers 300–600 triangles each, trucks 1.7–2.3k triangles, each file under about 150 KB (uncompressed, unquantised).
