import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { createContext, useContext, useEffect, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import { MOUSE } from 'three';
import { Engine } from './Engine';
import { CameraManager } from './CameraManager';
import { EnterpriseScene } from '../world/EnterpriseScene';
import { useEngineState } from '../state/useEngineState';
const Context = createContext(null);
export function EngineProvider({ engine, children }) { return _jsx(Context.Provider, { value: engine, children: children }); }
export function useEngine() { const engine = useContext(Context); if (!engine)
    throw new Error('3D engine context is missing; wrap scene in EngineProvider or EngineCanvas'); return engine; }
export function useOptionalEngine() { return useContext(Context); }
export function EngineCanvas({ engine, data, className, style, onObjectSelect }) {
    useEffect(() => { const unsubscribe = engine.on('object-select', object => onObjectSelect?.(object)); return unsubscribe; }, [engine, onObjectSelect]);
    return _jsx("div", { className: className, style: { width: '100%', height: '100%', minHeight: 320, ...style }, children: _jsx(Canvas, { shadows: true, dpr: [1, 1.5], camera: { position: [72, 64, 84], fov: 45, near: .1, far: 1200 }, children: _jsxs(EngineProvider, { engine: engine, children: [_jsx(EngineScene, { data: data }), _jsx(CameraControls, {})] }) }) });
}
function CameraControls() {
    const engine = useEngine(), { camera } = useThree(), controls = useRef(null), radius = useEngineState(engine, state => state.enterprise?.mapBounds?.radius ?? 230);
    useEffect(() => { const current = controls.current; if (!current)
        return; engine.attachCamera(new CameraManager(camera, current)); return () => engine.attachCamera(null); }, [camera, engine]);
    useFrame(() => { const current = controls.current; if (!current)
        return; const target = current.target, distance = Math.hypot(target.x, target.z), limit = radius * .72; if (distance > limit) {
        const scale = limit / distance;
        target.x *= scale;
        target.z *= scale;
    } });
    return _jsx(OrbitControls, { ref: controls, makeDefault: true, enableDamping: true, dampingFactor: .08, minDistance: 4, maxDistance: Math.max(35, radius * .88), maxPolarAngle: Math.PI * .48, screenSpacePanning: true, mouseButtons: { LEFT: MOUSE.PAN, MIDDLE: MOUSE.DOLLY, RIGHT: MOUSE.ROTATE } });
}
function EngineScene({ data }) { const engine = useEngine(); useEffect(() => { engine.setEnterprise(data); }, [data, engine]); return _jsx(EnterpriseScene, { data: data }); }
//# sourceMappingURL=EngineContext.js.map