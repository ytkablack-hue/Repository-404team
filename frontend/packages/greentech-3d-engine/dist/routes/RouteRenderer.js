import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { BufferAttribute, CatmullRomCurve3, Color, MeshBasicMaterial, TubeGeometry, Vector3 } from 'three';
import { createRouteCurve } from './RouteGeometry';
import { readRouteMotion } from './RouteMotionStore';
import { useEngine } from '../core/EngineContext';
import { useEngineState } from '../state/useEngineState';
export function RouteRenderer({ route, visible = true }) {
    const engine = useEngine(), selected = useEngineState(engine, state => state.selected?.id === route.id || state.selected?.id === route.vehicleId), color = selected ? '#f0c761' : route.status === 'running' ? '#59dfaa' : route.color ?? '#38c58b';
    const pointsSignature = route.points.map(point => `${point.x},${point.y},${point.z}`).join(';'), stopsSignature = (route.stops ?? []).map(stop => `${stop.id}:${stop.position.x},${stop.position.y},${stop.position.z}`).join(';');
    const curvePoints = useMemo(() => { const curve = createRouteCurve(route.points, route.stops?.map(stop => stop.position)); return curve ? curve.getPoints(Math.max(96, Math.ceil(curve.getLength() * 3))).map(point => [point.x, .14, point.z]) : []; }, [pointsSignature, stopsSignature]);
    if (!visible || curvePoints.length < 2)
        return null;
    return _jsxs("group", { children: [_jsx(RouteProgressLine, { engine: engine, route: route, points: curvePoints, color: color, passedColor: selected ? '#f6d786' : '#82e6ab', cancelled: route.status === 'cancelled' }), route.stops?.map(stop => _jsx(RouteStopMarker, { engine: engine, route: route, stop: stop }, stop.id)), _jsxs("mesh", { position: [route.points[0].x, .2, route.points[0].z], children: [_jsx("sphereGeometry", { args: [.3, 14, 10] }), _jsx("meshBasicMaterial", { color: color })] }), _jsxs("mesh", { position: [route.points[route.points.length - 1].x, .19, route.points[route.points.length - 1].z], children: [_jsx("sphereGeometry", { args: [.22, 12, 8] }), _jsx("meshBasicMaterial", { color: "#dce8dd" })] })] });
}
function RouteProgressLine({ engine, route, points, color, passedColor, cancelled }) {
    const tubularSegments = Math.max(96, points.length - 1), radialSegments = 6;
    const geometry = useMemo(() => { const curve = new CatmullRomCurve3(points.map(point => new Vector3(...point)), false, 'centripetal'), tube = new TubeGeometry(curve, tubularSegments, .075, radialSegments, false); tube.setAttribute('color', new BufferAttribute(new Float32Array((tubularSegments + 1) * (radialSegments + 1) * 3), 3)); return tube; }, [points, tubularSegments]);
    const material = useMemo(() => new MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: .9, depthWrite: false }), []), colors = useMemo(() => ({ passed: new Color(passedColor), future: new Color(color), muted: new Color('#727b73') }), [passedColor, color]);
    useEffect(() => () => { geometry.dispose(); material.dispose(); }, [geometry, material]);
    useFrame(() => { const progress = route.status === 'completed' ? 1 : readRouteMotion(engine, route.id).progress, last = Math.min(tubularSegments, Math.max(0, Math.floor(progress * tubularSegments))), attribute = geometry.getAttribute('color'), array = attribute.array, stride = radialSegments + 1; for (let ring = 0; ring <= tubularSegments; ring++) {
        const shade = ring <= last ? colors.passed : cancelled ? colors.muted : colors.future;
        for (let side = 0; side <= radialSegments; side++) {
            const offset = (ring * stride + side) * 3;
            array[offset] = shade.r;
            array[offset + 1] = shade.g;
            array[offset + 2] = shade.b;
        }
    } attribute.needsUpdate = true; });
    return _jsx("mesh", { geometry: geometry, material: material, frustumCulled: false, renderOrder: 3 });
}
function RouteStopMarker({ engine, route, stop }) {
    const material = useRef(null), position = stop.position;
    useFrame(() => { if (!material.current)
        return; const progress = readRouteMotion(engine, route.id).progress, arrived = progress >= stop.progress - .002; material.current.color.set(arrived ? '#67e0a1' : route.status === 'running' ? '#f0bf50' : '#cbd8cb'); });
    return _jsxs("mesh", { position: [position.x, .32, position.z], children: [_jsx("sphereGeometry", { args: [.24, 12, 8] }), _jsx("meshBasicMaterial", { ref: material, color: "#cbd8cb" })] });
}
//# sourceMappingURL=RouteRenderer.js.map