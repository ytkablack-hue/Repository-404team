import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useLayoutEffect, useRef } from 'react';
import { BoxGeometry, CircleGeometry, ConeGeometry, CylinderGeometry, InstancedMesh, Matrix4, MeshStandardMaterial, Object3D, PlaneGeometry, Color, ShaderMaterial } from 'three';
const roadGeo = new BoxGeometry(1, 1, 1), walkGeo = new BoxGeometry(1, 1, 1), buildingGeo = new BoxGeometry(1, 1, 1), parkGeo = new PlaneGeometry(1, 1), trunkGeo = new CylinderGeometry(.13, .2, 1, 6), crownGeo = new ConeGeometry(1, 1, 6), lampGeo = new CylinderGeometry(.035, .07, 1, 5), groundGeo = new CircleGeometry(230, 128);
const roadMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .92 }), walkMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .9 }), buildingMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .78 }), parkMat = new MeshStandardMaterial({ color: '#ffffff', roughness: 1 }), trunkMat = new MeshStandardMaterial({ color: '#ffffff', roughness: 1 }), crownMat = new MeshStandardMaterial({ color: '#ffffff', roughness: 1 }), lampMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .72 });
const markingMat = new MeshStandardMaterial({ color: '#ffffff', roughness: .84 });
const groundMat = new ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uColor: { value: new Color('#65715c') }, uFadeStart: { value: 158 }, uFadeEnd: { value: 230 } }, vertexShader: `varying vec2 vLocal;
void main(){vLocal=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`, fragmentShader: `varying vec2 vLocal;
uniform vec3 uColor;uniform float uFadeStart;uniform float uFadeEnd;
void main(){float r=length(vLocal);float fade=1.0-smoothstep(uFadeStart,uFadeEnd,r);float n=sin(vLocal.x*.041)*sin(vLocal.y*.037)*.035;vec3 color=uColor*(1.0+n);gl_FragColor=vec4(color,fade);
#include <tonemapping_fragment>
#include <colorspace_fragment>
` });
/** Deterministic scenery draft. The app persists this exact layout to the backend before rendering it. */
export function generateCityLayout(seed) {
    const random = mulberry32(seed >>> 0), layout = { roads: [], sidewalks: [], buildings: [], parks: [], tree_trunks: [], tree_crowns: [], lamps: [] }, grid = [-150, -100, -50, 50, 100, 150];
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
    for (const x of [-25, 25]) {
        layout.roads.push(box(x, .025, 0, 7, .17, 100, '#343c3a'));
        for (const side of [-1, 1])
            layout.sidewalks.push(box(x + side * 5, .12, 0, 1.8, .16, 100, '#92978d'));
    }
    for (const z of [-24, 24]) {
        layout.roads.push(box(0, .025, z, 100, .17, 7, '#343c3a'));
        for (const side of [-1, 1])
            layout.sidewalks.push(box(0, .12, z + side * 5, 100, .16, 1.8, '#92978d'));
    }
    layout.roads.push(box(-36, .035, 0, 28, .18, 5, '#303a3a'), box(36, .035, 0, 28, .18, 5, '#303a3a'), box(0, .04, -33, 5, .18, 34, '#303a3a'), box(0, .04, 33, 5, .18, 34, '#303a3a'));
    layout.roads.push(box(22.6, .06, 0, 11.2, .2, 6, '#363f3d'), box(17.2, .05, 0, 3.2, .2, 28, '#363f3d'), box(0, .05, -14, 37, .2, 4, '#363f3d'), box(0, .05, -5.2, 37, .2, 4, '#363f3d'), box(9.25, .05, 14, 18.5, .2, 4, '#363f3d'), box(0, .05, 15.5, 4, .2, 3, '#363f3d'), box(0, .05, 17, 6, .2, 6, '#363f3d'));
    const intervals = grid.slice(0, -1).map((start, index) => [start, grid[index + 1]]);
    for (const [x0, x1] of intervals)
        for (const [z0, z1] of intervals) {
            const blockW = x1 - x0, blockD = z1 - z0;
            if (Math.abs((x0 + x1) / 2) < 30 && Math.abs((z0 + z1) / 2) < 30)
                continue;
            if (random() < .11 && !areaIntersectsRoads((x0 + x1) / 2, (z0 + z1) / 2, blockW - 12, blockD - 12, 0, layout.roads)) {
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
                    const h = type < .63 ? 5 + random() * 17 : type < .86 ? 10 + random() * 26 : 7 + random() * 13, color = type < .63 ? pick(random, ['#8d9b9c', '#9ba8a3', '#a9b1a7', '#b0a89b']) : type < .86 ? pick(random, ['#9eaa9c', '#bab29b', '#8d9b92']) : pick(random, ['#717f7e', '#8a948b', '#a39e8d']), rotation = random() * Math.PI * 2;
                    if (!areaIntersectsRoads(cx, cz, w, d, rotation, layout.roads, 1.5))
                        layout.buildings.push(box(cx, h / 2, cz, w, h, d, color, rotation));
                }
        }
    for (const x of grid)
        for (let z = -132; z <= 132; z += 44)
            for (const side of [-1, 1])
                layout.lamps.push(box(x + side * 6, 2.55, z, .12, 5, .12, '#505e58'));
    for (const z of grid)
        for (let x = -132; x <= 132; x += 44)
            for (const side of [-1, 1])
                layout.lamps.push(box(x, 2.55, z + side * 6, .12, 5, .12, '#505e58'));
    const roads = withIds(layout.roads, 'road', 'road');
    roads.slice(20).forEach(road => { road.metadata = { ...road.metadata, depot_access_version: 3 }; });
    return { seed: seed >>> 0, bounds_radius: 230, roads, sidewalks: withIds(layout.sidewalks, 'sidewalk', 'sidewalk'), buildings: withIds(layout.buildings, 'building', 'building'), parks: withIds(layout.parks, 'park', 'park'), tree_trunks: withIds(layout.tree_trunks, 'vegetation-trunk', 'trunk'), tree_crowns: withIds(layout.tree_crowns, 'vegetation-crown', 'crown'), lamps: withIds(layout.lamps, 'street-light', 'lamp') };
}
export function ProceduralCity({ layout }) { if (!layout)
    return null; const markings = buildRoadMarkings(layout.roads); return _jsxs("group", { name: `backend-city-${layout.seed}`, children: [_jsx("mesh", { geometry: groundGeo, material: groundMat, "rotation-x": -Math.PI / 2, "position-y": -.14, receiveShadow: true, dispose: null }), _jsx(Instances, { geometry: roadGeo, material: roadMat, items: layout.roads }), _jsx(Instances, { geometry: walkGeo, material: walkMat, items: layout.sidewalks }), _jsx(Instances, { geometry: roadGeo, material: markingMat, items: markings }), _jsx(Instances, { geometry: buildingGeo, material: buildingMat, items: layout.buildings }), _jsx(Instances, { geometry: parkGeo, material: parkMat, items: layout.parks, rotation: -Math.PI / 2 }), _jsx(Instances, { geometry: trunkGeo, material: trunkMat, items: layout.tree_trunks }), _jsx(Instances, { geometry: crownGeo, material: crownMat, items: layout.tree_crowns }), _jsx(Instances, { geometry: lampGeo, material: lampMat, items: layout.lamps })] }); }
/** Visible lane dashes and zebra crossings make the rectilinear grid read as streets. */
function buildRoadMarkings(roads) {
    const marks = [], horizontal = roads.filter(road => road.sx > road.sz && road.sx >= 200), vertical = roads.filter(road => road.sz > road.sx && road.sz >= 200);
    const add = (x, z, sx, sz, color) => marks.push({ id: `road-mark-${marks.length}`, type: 'road-marking', x, y: .125, z, rotation: 0, sx, sy: .018, sz, color });
    for (const road of horizontal)
        for (let x = road.x - road.sx / 2 + 7; x < road.x + road.sx / 2 - 3; x += 15)
            add(x, road.z, .34, .12, '#c6c9ae');
    for (const road of vertical)
        for (let z = road.z - road.sz / 2 + 7; z < road.z + road.sz / 2 - 3; z += 15)
            add(road.x, z, .12, .34, '#c6c9ae');
    for (const h of horizontal)
        for (const v of vertical) {
            if (Math.abs(h.z - v.z) > v.sz / 2 || Math.abs(v.x - h.x) > h.sx / 2)
                continue;
            const acrossH = h.sz - .8, acrossV = v.sx - .8, halfH = v.sx / 2 + 1.1, halfV = h.sz / 2 + 1.1;
            for (const side of [-1, 1]) {
                const x = v.x + side * halfH;
                for (let stripe = -2; stripe <= 2; stripe++)
                    add(x + stripe * .82, h.z, .48, acrossH, '#e2e4d5');
                const z = h.z + side * halfV;
                for (let stripe = -2; stripe <= 2; stripe++)
                    add(v.x + stripe * .82, z, acrossV, .48, '#e2e4d5');
            }
        }
    return marks;
}
function Instances({ geometry, material, items, rotation = 0 }) { const ref = useRef(null); useLayoutEffect(() => { const mesh = ref.current; if (!mesh)
    return; const node = new Object3D(), matrix = new Matrix4(); items.forEach((item, index) => { node.position.set(item.x, item.y, item.z); node.rotation.set(rotation, item.rotation, 0); node.scale.set(item.sx, item.sy, item.sz); node.updateMatrix(); matrix.copy(node.matrix); mesh.setMatrixAt(index, matrix); mesh.setColorAt(index, new Color(item.color)); }); mesh.instanceMatrix.needsUpdate = true; if (mesh.instanceColor)
    mesh.instanceColor.needsUpdate = true; }, [items, rotation]); return _jsx("instancedMesh", { ref: ref, args: [geometry, material, items.length], castShadow: true, receiveShadow: true, dispose: null }); }
function addTree(layout, x, z, height) { layout.tree_trunks.push(box(x, height * .43, z, .34, height * .86, .34, '#67523d')); layout.tree_crowns.push(box(x, height * 1.12, z, height * .95, height * 1.25, height * .95, '#426c4d')); }
function box(x, y, z, sx, sy, sz, color, rotation = 0) { return { x, y, z, rotation, sx, sy, sz, color, metadata: {} }; }
function withIds(items, type, prefix) { return items.map((item, index) => ({ ...item, id: `${prefix}-${String(index + 1).padStart(3, '0')}`, type })); }
function pick(random, items) { return items[Math.floor(random() * items.length)]; }
function mulberry32(seed) { return () => { let t = seed += 0x6D2B79F5; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
function areaIntersectsRoads(x, z, width, depth, rotation, roads, clearance = 0) { const c = Math.abs(Math.cos(rotation)), s = Math.abs(Math.sin(rotation)), extentX = (c * width + s * depth) / 2 + clearance, extentZ = (s * width + c * depth) / 2 + clearance; return roads.some(road => Math.abs(x - road.x) < extentX + road.sx / 2 && Math.abs(z - road.z) < extentZ + road.sz / 2); }
//# sourceMappingURL=ProceduralCity.js.map