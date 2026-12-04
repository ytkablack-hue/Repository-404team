import { ContainerState } from '../simulation/ContainerState';
/** Deterministic, isolated sample dataset. Never written to the GREENPULSE API. */
export function createDemoEnterprise() {
    const materials = ['paper', 'plastic', 'glass', 'metal'];
    const containers = Array.from({ length: 24 }, (_, index) => {
        const column = index % 6, row = Math.floor(index / 6), fill = [24, 52, 67, 86, 97, 41, 72, 18][index % 8];
        return { id: `demo-container-${String(index + 1).padStart(2, '0')}`, name: `Container ${String(index + 1).padStart(2, '0')}`, type: 'container', position: { x: -27 + column * 10, y: 0, z: -17 + row * 11 }, material: materials[index % materials.length], capacityKg: 1200, estimatedMassKg: Math.round(1200 * fill / 100), fillPercent: fill, priority: ContainerState.priority(fill), status: fill >= 85 ? 'scheduled' : 'idle' };
    });
    const truckTypes = ['medium rear-loader', 'compact collection truck', 'large rear-loader', 'medium rear-loader'], truckCapacities = [7000, 3500, 12000, 7000];
    const trucks = [0, 1, 2, 3].map(index => ({ id: `demo-truck-${index + 1}`, name: `Electric collection truck ${index + 1}`, type: 'truck', position: { x: -21 + index * 13, y: 0, z: 25 }, vehicleType: truckTypes[index], capacityKg: truckCapacities[index], loadKg: index === 0 ? 2100 : 0, status: 'available', routeId: index < 3 ? `demo-route-${index + 1}` : undefined, speedMps: 4.5, active: true }));
    const routeGroups = [[0, 1, 2, 3, 4, 5, 6, 7], [8, 9, 10, 11, 12, 13, 14, 15], [16, 17, 18, 19, 20, 21, 22, 23]];
    const routes = routeGroups.map((indices, index) => { const points = [{ x: 0, y: .1, z: 25 }, ...indices.map(i => containers[i].position), { x: 0, y: .1, z: 25 }]; return { id: `demo-route-${index + 1}`, vehicleId: `demo-truck-${index + 1}`, waypointIds: indices.map(i => containers[i].id), points, color: ['#28a979', '#39aeb3', '#d0a748'][index], visible: true, speedMps: 4.5, loop: true }; });
    const buildings = [
        { id: 'demo-factory', name: 'Main recycling facility', type: 'building', kind: 'factory', position: { x: 4, y: 0, z: -31 }, width: 25, height: 12, depth: 18 },
        { id: 'demo-warehouse-1', name: 'Paper warehouse', type: 'building', kind: 'warehouse', position: { x: -31, y: 0, z: -32 }, width: 17, height: 8, depth: 14 },
        { id: 'demo-warehouse-2', name: 'Glass sorting hall', type: 'building', kind: 'warehouse', position: { x: 31, y: 0, z: -31 }, width: 17, height: 9, depth: 14 },
        { id: 'demo-office', name: 'Operations building', type: 'building', kind: 'office', position: { x: -40, y: 0, z: 15 }, width: 11, height: 6, depth: 9 }
    ];
    const roads = [
        { id: 'demo-road-main', type: 'road', width: 3.3, available: true, points: [{ x: -47, y: 0, z: 0 }, { x: 0, y: 0, z: 0 }, { x: 47, y: 0, z: 0 }] },
        { id: 'demo-road-north', type: 'road', width: 2.4, available: true, points: [{ x: -27, y: 0, z: -24 }, { x: -27, y: 0, z: 25 }] },
        { id: 'demo-road-center', type: 'road', width: 2.4, available: true, points: [{ x: 0, y: 0, z: -24 }, { x: 0, y: 0, z: 25 }] },
        { id: 'demo-road-east', type: 'road', width: 2.4, available: true, points: [{ x: 27, y: 0, z: -24 }, { x: 27, y: 0, z: 25 }] },
        { id: 'demo-road-west-cross', type: 'road', width: 1.8, available: true, points: [{ x: -40, y: 0, z: -11 }, { x: 40, y: 0, z: -11 }] }
    ];
    const vegetation = Array.from({ length: 28 }, (_, i) => ({ id: `demo-tree-${i + 1}`, position: { x: -54 + (i % 14) * 8, y: 0, z: i < 14 ? -43 : 43 }, scale: .65 + (i % 4) * .12 }));
    return { id: 'greentech-demo-industrial-yard', name: 'Demo industrial recycling yard', units: 'meters', origin: { x: 0, y: 0, z: 0 }, containers, trucks, buildings, roads, loadingPoints: [{ id: 'demo-loading', type: 'loading-point', position: { x: 0, y: 0, z: 25 }, label: 'Collection staging' }], unloadingPoints: [{ id: 'demo-unloading', type: 'unloading-point', position: { x: 4, y: 0, z: -19 }, label: 'Unload bay' }], routes, vegetation };
}
//# sourceMappingURL=createDemoEnterprise.js.map