import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { createContext, useContext, useEffect, useRef } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import { Engine } from './Engine';
import { CameraManager } from './CameraManager';
import { EnterpriseScene } from '../world/EnterpriseScene';
const Context = createContext(null);
export function EngineProvider({ engine, children }) { return _jsx(Context.Provider, { value: engine, children: children }); }
export function useEngine() { const engine = useContext(Context); if (!engine)
    throw new Error('3D engine context is missing; wrap scene in EngineProvider or EngineCanvas'); return engine; }
export function useOptionalEngine() { return useContext(Context); }
export function EngineCanvas({ engine, data, className, style, onObjectSelect }) {
    useEffect(() => { const unsubscribe = engine.on('object-select', object => onObjectSelect?.(object)); return unsubscribe; }, [engine, onObjectSelect]);
    return _jsx("div", { className: className, style: { width: '100%', height: '100%', minHeight: 320, ...style }, children: _jsx(Canvas, { shadows: true, dpr: [1, 1.75], camera: { position: [38, 35, 42], fov: 42, near: .1, far: 1200 }, children: _jsxs(EngineProvider, { engine: engine, children: [_jsx(EngineScene, { data: data }), _jsx(CameraControls, {})] }) }) });
}
function CameraControls() {
    const engine = useEngine(), { camera } = useThree(), controls = useRef(null);
    useEffect(() => { const current = controls.current; if (!current)
        return; engine.attachCamera(new CameraManager(camera, current)); return () => engine.attachCamera(null); }, [camera, engine]);
    return _jsx(OrbitControls, { ref: controls, makeDefault: true, enableDamping: true, dampingFactor: .08, minDistance: 4, maxDistance: 360, maxPolarAngle: Math.PI * .48 });
}
function EngineScene({ data }) { const engine = useEngine(); useEffect(() => { engine.setEnterprise(data); }, [data, engine]); return _jsx(EnterpriseScene, { data: data }); }
//# sourceMappingURL=EngineContext.js.map