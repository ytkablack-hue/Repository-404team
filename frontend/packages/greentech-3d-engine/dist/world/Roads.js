import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { Line } from '@react-three/drei';
import { useSelectableObject } from '../objects/selection';
function Road({ road }) { const { onPointerDown, onPointerEnter, onPointerLeave } = useSelectableObject({ id: road.id, type: 'road', data: road }); return _jsxs("group", { children: [_jsx(Line, { points: road.points.map(p => [p.x, .03, p.z]), color: !road.available ? '#df4b42' : (road.delayMinutes ?? 0) > 0 ? '#e5a231' : '#343b3a', lineWidth: road.width * 8, dashed: !road.available, dashScale: 1, onPointerDown: onPointerDown, onPointerEnter: onPointerEnter, onPointerLeave: onPointerLeave }), _jsx(Line, { points: road.points.map(p => [p.x, .035, p.z]), color: "#aab1a8", lineWidth: .7, dashed: true, dashSize: 2, gapSize: 2 })] }); }
export function Roads({ roads }) { return _jsx("group", { children: roads.map(road => _jsx(Road, { road: road }, road.id)) }); }
//# sourceMappingURL=Roads.js.map