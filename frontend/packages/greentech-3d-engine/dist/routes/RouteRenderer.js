import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { Line } from '@react-three/drei';
export function RouteRenderer({ route, visible = true }) { if (!visible)
    return null; const color = route.color ?? '#38c58b'; return _jsxs("group", { children: [_jsx(Line, { points: route.points.map(p => [p.x, .12, p.z]), color: color, lineWidth: 2.5, dashed: true, dashSize: 1.2, gapSize: .6 }), route.points.map((p, index) => _jsxs("mesh", { position: [p.x, .16, p.z], children: [_jsx("sphereGeometry", { args: [index === 0 ? .24 : .16, 12, 8] }), _jsx("meshBasicMaterial", { color: color })] }, `${route.id}-${index}`))] }); }
//# sourceMappingURL=RouteRenderer.js.map