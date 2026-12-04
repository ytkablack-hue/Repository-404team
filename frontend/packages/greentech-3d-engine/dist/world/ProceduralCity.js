import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useMemo, useLayoutEffect, useRef } from 'react';
import { BoxGeometry, ConeGeometry, CylinderGeometry, InstancedMesh, Matrix4, MeshStandardMaterial, Object3D, PlaneGeometry, Color } from 'three';
const roadGeo = new BoxGeometry(1, 1, 1), walkGeo = new BoxGeometry(1, 1, 1), buildingGeo = new BoxGeometry(1, 1, 1), parkGeo = new PlaneGeometry(1, 1), trunkGeo = new CylinderGeometry(.13, .2, 1, 6), crownGeo = new ConeGeometry(1, 1, 6), lampGeo = new CylinderGeometry(.035, .07, 1, 5), cityGroundGeo = new PlaneGeometry(320, 320);
const roadMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .92 }), walkMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .9 }), buildingMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .78 }), parkMat = new MeshStandardMaterial({ color: '#ffffff', roughness: 1 }), trunkMat = new MeshStandardMaterial({ color: '#ffffff', roughness: 1 }), crownMat = new MeshStandardMaterial({ color: '#ffffff', roughness: 1 }), lampMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .72 }), cityGroundMat = new MeshStandardMaterial({ color: '#65715c', roughness: 1 });
export function generateCityLayout(seed) {
    const random = mulberry32(seed >>> 0), layout = { roads: [], sidewalks: [], buildings: [], parks: [], treeTrunks: [], treeCrowns: [], lamps: [] }, grid = [-150, -100, -50, 50, 100, 150];
    for (const x of grid) {
        const width = Math.abs(x) >= 150 ? 10 : Math.abs(x) >= 100 ? 8 : 7;
        layout.roads.push(box(x, .02, 0, width, .16, 300, '#303a3a'));
        for (const side of [-1, 1])
            layout.sidewalks.push(box(x + side * (width / 2 + 1.5), .11, 0, 2, .16, 300, '#92978d'));
    }
    for (const z of grid) {
        const width = Math.abs(z) >= 150 ? 10 : Math.abs(z) >= 100 ? 8 : 7;
        layout.roads.push(box(0, .025, z, 300, .17, width, '#303a3a'));
        for (const side of [-1, 1])
            layout.sidewalks.push(box(0, .12, z + side * (width / 2 + 1.5), 300, .16, 2, '#92978d'));
    }
    // Short frontage roads connect the four edges of the fixed central industrial yard to the city grid.
    layout.roads.push(box(-36, .035, 0, 28, .18, 5, '#303a3a'), box(36, .035, 0, 28, .18, 5, '#303a3a'), box(0, .04, -33, 5, .18, 34, '#303a3a'), box(0, .04, 33, 5, .18, 34, '#303a3a'));
    const intervals = grid.slice(0, -1).map((start, index) => [start, grid[index + 1]]);
    for (const [x0, x1] of intervals)
        for (const [z0, z1] of intervals) {
            const blockW = x1 - x0, blockD = z1 - z0;
            if (Math.abs((x0 + x1) / 2) < 30 && Math.abs((z0 + z1) / 2) < 30)
                continue;
            const park = random() < .11;
            if (park) {
                layout.parks.push(box((x0 + x1) / 2, .025, (z0 + z1) / 2, blockW - 12, .06, blockD - 12, '#496b4c'));
                for (let i = 0; i < 13; i++)
                    addTree(layout, x0 + 6 + random() * (blockW - 12), z0 + 6 + random() * (blockD - 12), .8 + random() * .6);
                continue;
            }
            for (let row = 0; row < 2; row++)
                for (let col = 0; col < 2; col++) {
                    if (random() < .18)
                        continue;
                    const cellW = (blockW - 16) / 2, cellD = (blockD - 16) / 2, cx = x0 + 8 + cellW * (col + .5), cz = z0 + 8 + cellD * (row + .5), type = random(), w = cellW * (.62 + random() * .18), d = cellD * (.62 + random() * .18);
                    const h = type < .63 ? 5 + random() * 17 : type < .86 ? 10 + random() * 26 : 7 + random() * 13, color = type < .63 ? pick(random, ['#8d9b9c', '#9ba8a3', '#a9b1a7', '#b0a89b']) : type < .86 ? pick(random, ['#9eaa9c', '#bab29b', '#8d9b92']) : pick(random, ['#717f7e', '#8a948b', '#a39e8d']);
                    layout.buildings.push(box(cx, h / 2, cz, w, h, d, color));
                }
        }
    // Sidewalk lighting uses instances and stays outside the road carriageway.
    for (const x of grid)
        for (let z = -132; z <= 132; z += 44)
            for (const side of [-1, 1])
                layout.lamps.push(box(x + side * 6, 2.55, z, .12, 5, .12, '#505e58'));
    for (const z of grid)
        for (let x = -132; x <= 132; x += 44)
            for (const side of [-1, 1])
                layout.lamps.push(box(x, 2.55, z + side * 6, .12, 5, .12, '#505e58'));
    return layout;
}
export function ProceduralCity({ seed }) { const layout = useMemo(() => generateCityLayout(seed), [seed]); return _jsxs("group", { name: `generated-city-${seed}`, children: [_jsx("mesh", { geometry: cityGroundGeo, material: cityGroundMat, "rotation-x": -Math.PI / 2, "position-y": -.14, receiveShadow: true, dispose: null }), _jsx(Instances, { geometry: roadGeo, material: roadMat, items: layout.roads }), _jsx(Instances, { geometry: walkGeo, material: walkMat, items: layout.sidewalks }), _jsx(Instances, { geometry: buildingGeo, material: buildingMat, items: layout.buildings }), _jsx(Instances, { geometry: parkGeo, material: parkMat, items: layout.parks, rotation: -Math.PI / 2 }), _jsx(Instances, { geometry: trunkGeo, material: trunkMat, items: layout.treeTrunks }), _jsx(Instances, { geometry: crownGeo, material: crownMat, items: layout.treeCrowns }), _jsx(Instances, { geometry: lampGeo, material: lampMat, items: layout.lamps })] }); }
function Instances({ geometry, material, items, rotation = 0 }) { const ref = useRef(null); useLayoutEffect(() => { const mesh = ref.current; if (!mesh)
    return; const node = new Object3D(), matrix = new Matrix4(); items.forEach((item, index) => { node.position.set(item.x, item.y, item.z); node.rotation.set(rotation, 0, 0); node.scale.set(item.sx, item.sy, item.sz); node.updateMatrix(); matrix.copy(node.matrix); mesh.setMatrixAt(index, matrix); mesh.setColorAt(index, new Color(item.color)); }); mesh.instanceMatrix.needsUpdate = true; if (mesh.instanceColor)
    mesh.instanceColor.needsUpdate = true; }, [items, rotation]); return _jsx("instancedMesh", { ref: ref, args: [geometry, material, items.length], castShadow: true, receiveShadow: true, dispose: null }); }
function addTree(layout, x, z, height) { layout.treeTrunks.push(box(x, height * .43, z, .34, height * .86, .34, '#67523d')); layout.treeCrowns.push(box(x, height * 1.12, z, height * .95, height * 1.25, height * .95, '#426c4d')); }
function box(x, y, z, sx, sy, sz, color) { return { x, y, z, sx, sy, sz, color }; }
function pick(random, items) { return items[Math.floor(random() * items.length)]; }
function mulberry32(seed) { return () => { let t = seed += 0x6D2B79F5; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
//# sourceMappingURL=ProceduralCity.js.map