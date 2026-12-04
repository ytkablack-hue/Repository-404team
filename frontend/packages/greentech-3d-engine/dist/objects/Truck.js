import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { AnimationMixer, Group, LoopRepeat } from 'three';
import { useEngine } from '../core/EngineContext';
import { useEngineState } from '../state/useEngineState';
import { useAssetBundle } from '../assets/AssetModel';
import { useSelectableObject } from './selection';
import { RouteAnimator } from '../routes/RouteAnimator';
export function Truck({ data, route }) {
    const engine = useEngine(), vehicleKind = data.vehicleType?.toLowerCase() ?? '', modelRole = vehicleKind.includes('compact') || vehicleKind.includes('small') ? 'truck_compact' : vehicleKind.includes('large') || vehicleKind.includes('heavy') ? 'truck_large' : 'truck_medium', assetId = engine.models.resolve(modelRole), bundle = useAssetBundle(engine, assetId), group = useRef(null), mixer = useRef(null), wheelAction = useRef(null), animator = useMemo(() => new RouteAnimator(route), []);
    const running = useEngineState(engine, s => s.running), speedMultiplier = useEngineState(engine, s => s.speedMultiplier), interaction = useSelectableObject({ id: data.id, type: 'truck', data });
    useEffect(() => { animator.setRoute(route ? { ...route, speedMps: route.speedMps ?? data.speedMps } : null); }, [animator, data.speedMps, route]);
    useEffect(() => { animator.setRunning(running); animator.setSpeedMultiplier(speedMultiplier); }, [animator, running, speedMultiplier]);
    useEffect(() => { if (!bundle)
        return; const nextMixer = new AnimationMixer(bundle.scene), wheelClip = bundle.animations.find(clip => clip.name === 'WheelSpin'); mixer.current = nextMixer; wheelAction.current = wheelClip ? nextMixer.clipAction(wheelClip).setLoop(LoopRepeat, Infinity) : null; return () => { nextMixer.stopAllAction(); mixer.current = null; wheelAction.current = null; }; }, [bundle]);
    useEffect(() => { const action = wheelAction.current; if (running && route && data.status !== 'broken' && data.status !== 'unavailable')
        action?.play();
    else
        action?.stop(); }, [bundle, running, route, data.status]);
    useEffect(() => { bundle?.scene.traverse(object => { const role = object.userData.gt_role, mesh = object, materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []; if (!mesh.isMesh)
        return; if (role === 'state_lamp')
        for (const material of materials) {
            const color = data.status === 'broken' ? '#d93025' : data.status === 'unavailable' ? '#6b7075' : data.status === 'loading' || data.status === 'unloading' ? '#f2a900' : '#2ebd6b';
            material.color?.set(color);
            material.emissive?.set(color);
            material.emissiveIntensity = data.status === 'broken' || data.status === 'loading' || data.status === 'unloading' ? .35 : .12;
        } if (role === 'body')
        for (const material of materials) {
            material.emissive?.set(interaction.selected ? '#27c982' : '#000000');
            material.emissiveIntensity = interaction.selected ? .2 : 0;
        } }); }, [bundle, data.status, interaction.selected]);
    useFrame((_, delta) => { mixer.current?.update(delta); if (!group.current || data.status === 'broken' || !data.active)
        return; const pose = animator.tick(delta); if (!pose)
        return; group.current.position.copy(pose.position); group.current.rotation.y = Math.atan2(pose.tangent.x, pose.tangent.z); });
    const body = data.status === 'broken' ? '#d84c45' : '#40a978', { onPointerDown, onPointerEnter, onPointerLeave } = interaction;
    return _jsxs("group", { ref: group, position: [data.position.x, data.position.y, data.position.z], visible: data.visible !== false && data.active !== false, onPointerDown: onPointerDown, onPointerEnter: onPointerEnter, onPointerLeave: onPointerLeave, children: [bundle ? _jsx("primitive", { object: bundle.scene }) : _jsxs("group", { children: [_jsxs("mesh", { position: [0, .78, 0], castShadow: true, children: [_jsx("boxGeometry", { args: [2.7, 1.05, 1.25] }), _jsx("meshStandardMaterial", { color: interaction.selected ? '#b8f4d0' : body, metalness: .18, roughness: .5 })] }), _jsxs("mesh", { position: [-.65, 1.52, 0], castShadow: true, children: [_jsx("boxGeometry", { args: [1.18, .62, 1.18] }), _jsx("meshStandardMaterial", { color: "#d0d9d3" })] }), [[-.85, .27, .57], [-.85, .27, -.57], [.83, .27, .57], [.83, .27, -.57]].map(([x, y, z], i) => _jsxs("mesh", { position: [x, y, z], "rotation-z": Math.PI / 2, children: [_jsx("cylinderGeometry", { args: [.28, .28, .18, 14] }), _jsx("meshStandardMaterial", { color: "#252a2a" })] }, i))] }), !bundle && _jsxs("mesh", { position: [0, 2, 0], children: [_jsx("sphereGeometry", { args: [.13, 12, 8] }), _jsx("meshBasicMaterial", { color: data.status === 'broken' ? '#ef4941' : data.status === 'unavailable' ? '#777' : '#58e49c' })] })] });
}
//# sourceMappingURL=Truck.js.map