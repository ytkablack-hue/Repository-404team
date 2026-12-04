# Status of the GreenTech 3D library

## Delivered in pack 1 (v1.0.0)
- containers: plastic, paper, glass, metal, mixed, large industrial, mobile (lid animation, fill gauge, state lamp)
- vehicles: truck_large, truck_medium, truck_compact (wheels, steering, tipping body, tailgate, lifter, packer)
- materials: PBR library (GLB + JSON), manifests, animation keyframe JSON, previews, integration doc, generator + validator sources

## Not created yet (next packs)
| Item | Reason / plan |
|---|---|
| Environment (ground, roads, sidewalks, curbs, markings, parking, loading zones, fences, gates, lights, signs, barriers, bollards) | Stage 2 of the spec; planned next pack |
| Buildings (factory, warehouse, sorting facility, admin, garage, terminal, storage, reception) | Stage 2; planned next pack |
| Forklift, Industrial Loader | Vehicles stage 2; same generator, separate pack |
| Vegetation and environment details (trees, bushes, grass, pallets, cabinets, cameras, drainage, safety signs, cones) | Stage 4 |
| Industrial gate and traffic-light state animations | Come with their models |
| Image textures (concrete, asphalt, grass, soil, roofing) | Not in pack 1: no photo sources and no network in the build environment. Planned as procedural tileable maps (albedo/roughness/normal) generated in Python for the environment pack. Current materials are factor-only. |
| LOD versions | Not needed for pack 1 (largest object ~2.3k triangles). Add LODs for buildings. |
| Hand-modelled detail | Models are clean parametric geometry, not sculpted or Blender-authored artwork. |
| Testing in a real Three.js scene | No Three.js or browser in the build environment. Files were checked with an independent glTF 2.0 structural validator (tools/validate_glb.py), not loaded in Three.js. Please load them once and report anything odd. |
