import { ContainerState } from '../simulation/ContainerState';
/** Deterministic, isolated sample dataset. Never written to the GREENPULSE API. */
export function createDemoEnterprise() {
    const materials = ['paper', 'plastic', 'glass', 'metal'], demoPositions = [
        ...[-40, -30, -20, -10, 10, 20, 30, 40].map(x => ({ x, y: 0, z: 0 })),
        ...[-40, -30, -20, -10, 10, 20, 30, 40].map(x => ({ x, y: 0, z: -11 })),
        ...[-21, -16, -11, -6, 0, 6, 12, 19].map(z => ({ x: 27, y: 0, z }))
    ];
    const containers = demoPositions.map((position, index) => { const fill = [24, 52, 67, 86, 97, 41, 72, 18][index % 8]; return { id: `demo-container-${String(index + 1).padStart(2, '0')}`, name: `Container ${String(index + 1).padStart(2, '0')}`, type: 'container', position, material: materials[index % materials.length], capacityKg: 1200, estimatedMassKg: Math.round(1200 * fill / 100), fillPercent: fill, priority: ContainerState.priority(fill), status: fill >= 85 ? 'scheduled' : 'idle' }; });
    const truckTypes = ['medium rear-loader', 'compact collection truck', 'large rear-loader', 'medium rear-loader'], truckCapacities = [7000, 3500, 12000, 7000];
    const starts = [{ x: -46, y: 0, z: 33 }, { x: -40, y: 0, z: 33 }, { x: -34, y: 0, z: 33 }], truckIds = ['demo-truck-1', 'demo-truck-2', 'demo-truck-3'];
    const trucks = [0, 1, 2].map(index => ({ id: truckIds[index], name: `Electric collection truck ${index + 1}`, type: 'truck', position: starts[index], vehicleType: truckTypes[index], capacityKg: truckCapacities[index], loadKg: null, status: 'available', animationState: 'IDLE', routeId: `demo-route-${index + 1}`, speedMps: 4.2, active: true }));
    trucks.push({ id: 'demo-truck-4', name: 'Reserve electric collection truck', type: 'truck', position: { x: -28, y: 0, z: 33 }, vehicleType: truckTypes[3], capacityKg: truckCapacities[3], loadKg: null, status: 'available', animationState: 'IDLE', speedMps: 0, active: true });
    const routeGroups = [[0, 1, 2, 3, 4, 5, 6, 7], [8, 9, 10, 11, 12, 13, 14, 15], [16, 17, 18, 19, 20, 21, 22, 23]];
    const routes = routeGroups.map((indices, index) => { const ordered = index === 2 ? [...indices].reverse() : indices, stops = ordered.map(i => containers[i]), points = [starts[index], ...stops.map(item => item.position)]; if (index === 2)
        points.push({ x: 27, y: 0, z: 0 }, { x: 40, y: 0, z: 0 }, { x: 27, y: 0, z: 0 }); points.push(starts[index]); let distance = 0; const cumulative = [0]; for (let i = 1; i < points.length; i++) {
        distance += Math.hypot(points[i].x - points[i - 1].x, points[i].z - points[i - 1].z);
        cumulative.push(distance);
    } return { id: `demo-route-${index + 1}`, vehicleId: truckIds[index], waypointIds: ordered.map(i => containers[i].id), containerIds: ordered.map(i => containers[i].id), points, color: ['#28a979', '#39aeb3', '#d0a748'][index], visible: true, speedMps: 4.2, progress: 0, loop: false, status: 'planned', stops: stops.map((item, stopIndex) => ({ id: `demo-stop-${index + 1}-${stopIndex + 1}`, containerId: item.id, objectId: item.id, position: item.position, progress: cumulative[stopIndex + 1] / distance, dwellSeconds: 1.8, status: 'planned', requiresApproval: false })) }; });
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
        { id: 'demo-road-west-cross', type: 'road', width: 1.8, available: true, points: [{ x: -40, y: 0, z: -11 }, { x: 40, y: 0, z: -11 }] },
        { id: 'demo-road-depot-access', type: 'road', width: 2.8, available: true, points: [{ x: -46, y: 0, z: 33 }, { x: -46, y: 0, z: 25 }, { x: -27, y: 0, z: 25 }] },
        { id: 'demo-road-depot-parking', type: 'road', width: 2.8, available: true, points: [{ x: -46, y: 0, z: 33 }, { x: -28, y: 0, z: 33 }] }
    ];
    const vegetation = Array.from({ length: 28 }, (_, i) => ({ id: `demo-tree-${i + 1}`, position: { x: -54 + (i % 14) * 8, y: 0, z: i < 14 ? -43 : 43 }, scale: .65 + (i % 4) * .12 }));
    return { id: 'greentech-demo-industrial-yard', name: 'Demo industrial recycling yard', units: 'meters', origin: { x: 0, y: 0, z: 0 }, containers, trucks, buildings, roads, loadingPoints: [{ id: 'demo-loading', type: 'loading-point', position: { x: 0, y: 0, z: 25 }, label: 'Collection staging' }], unloadingPoints: [{ id: 'demo-unloading', type: 'unloading-point', position: { x: 4, y: 0, z: -19 }, label: 'Unload bay' }], routes, vegetation };
}
//# sourceMappingURL=createDemoEnterprise.js.map