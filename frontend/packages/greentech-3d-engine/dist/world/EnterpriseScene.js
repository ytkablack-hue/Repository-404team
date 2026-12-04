import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect } from 'react';
import { useEngine } from '../core/EngineContext';
import { useEngineState } from '../state/useEngineState';
import { Environment } from './Environment';
import { Ground } from './Ground';
import { Roads } from './Roads';
import { Buildings } from './Buildings';
import { Vegetation } from './Vegetation';
import { Container } from '../objects/Container';
import { Truck } from '../objects/Truck';
import { LoadingPoint } from '../objects/LoadingPoint';
import { UnloadingPoint } from '../objects/UnloadingPoint';
import { RouteRenderer } from '../routes/RouteRenderer';
export function EnterpriseScene({ data: initialData }) {
    const engine = useEngine(), data = useEngineState(engine, s => s.enterprise) ?? initialData, visible = useEngineState(engine, s => s.routeVisibility);
    useEffect(() => { if (engine.getEnterprise() !== initialData)
        engine.setEnterprise(initialData); }, [engine, initialData]);
    const routeByVehicle = new Map(data.routes.map(route => [route.vehicleId, route]));
    const hasSpatialData = data.containers.length + data.trucks.length + data.buildings.length + data.roads.length + data.loadingPoints.length + data.unloadingPoints.length > 0;
    return _jsxs(Environment, { children: [hasSpatialData && _jsx(Ground, {}), _jsx(Roads, { roads: data.roads }), _jsx(Buildings, { items: data.buildings }), _jsx(Vegetation, { items: data.vegetation }), data.loadingPoints.map(item => _jsx(LoadingPoint, { data: item }, item.id)), data.unloadingPoints.map(item => _jsx(UnloadingPoint, { data: item }, item.id)), data.routes.map(route => _jsx(RouteRenderer, { route: route, visible: visible[route.id] ?? route.visible !== false }, route.id)), data.containers.map(item => _jsx(Container, { data: item }, item.id)), data.trucks.map(item => _jsx(Truck, { data: item, route: item.routeId ? data.routes.find(route => route.id === item.routeId) : routeByVehicle.get(item.id) }, item.id))] });
}
//# sourceMappingURL=EnterpriseScene.js.map