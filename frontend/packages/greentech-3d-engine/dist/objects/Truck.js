import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { AnimationMixer, Group, LoopOnce, LoopRepeat } from 'three';
import { useEngine } from '../core/EngineContext';
import { useEngineState } from '../state/useEngineState';
import { useAssetBundle } from '../assets/AssetModel';
import { useSelectableObject } from './selection';
import { RouteAnimator } from '../routes/RouteAnimator';
export function Truck({ data, route }) {
    const engine = useEngine(), vehicleKind = data.vehicleType?.toLowerCase() ?? '', modelRole = vehicleKind.includes('compact') || vehicleKind.includes('small') ? 'truck_compact' : vehicleKind.includes('large') || vehicleKind.includes('heavy') ? 'truck_large' : 'truck_medium', assetId = engine.models.resolve(modelRole), bundle = useAssetBundle(engine, assetId), group = useRef(null), mixer = useRef(null), actions = useRef({}), animator = useMemo(() => new RouteAnimator(route), []);
    const running = useEngineState(engine, s => s.running), speedMultiplier = useEngineState(engine, s => s.speedMultiplier), interaction = useSelectableObject({ id: data.id, type: 'truck', data }), motionState = data.animationState ?? (data.status === 'broken' || data.status === 'unavailable' ? 'FAILED' : data.status === 'loading' ? 'LOADING' : data.status === 'unloading' ? 'SERVICING' : route ? (running ? 'DRIVING' : 'STOPPING') : 'IDLE'), shouldMove = ['DRIVING', 'APPROACHING_CONTAINER', 'RETURNING_TO_ROUTE'].includes(motionState) || (data.animationState === undefined && running && !!route);
    useEffect(() => { animator.setRoute(route ? { ...route, speedMps: route.speedMps ?? data.speedMps } : null); }, [animator, data.speedMps, route]);
    useEffect(() => { animator.setRunning(shouldMove); animator.setSpeedMultiplier(speedMultiplier); }, [animator, shouldMove, speedMultiplier]);
    useEffect(() => { if (!bundle)
        return; const nextMixer = new AnimationMixer(bundle.scene), nextActions = {}; for (const name of ['WheelSpin', 'SteerSweep', 'Loading', 'Unloading']) {
        const clip = bundle.animations.find(value => value.name === name);
        if (clip)
            nextActions[name] = nextMixer.clipAction(clip);
    } ; for (const name of ['WheelSpin', 'SteerSweep'])
        nextActions[name]?.setLoop(LoopRepeat, Infinity); for (const name of ['Loading', 'Unloading']) {
        nextActions[name]?.setLoop(LoopOnce, 1);
        if (nextActions[name])
            nextActions[name].clampWhenFinished = true;
    } mixer.current = nextMixer; actions.current = nextActions; return () => { nextMixer.stopAllAction(); mixer.current = null; actions.current = {}; }; }, [bundle]);
    useEffect(() => { const all = actions.current; for (const action of Object.values(all))
        action.stop(); if (shouldMove) {
        all.WheelSpin?.reset().play();
        all.SteerSweep?.reset().play();
    }
    else if (motionState === 'LOADING') {
        all.Loading?.reset().play();
    }
    else if (motionState === 'SERVICING') {
        all.Unloading?.reset().play();
    } }, [bundle, motionState, shouldMove]);
    useEffect(() => { bundle?.scene.traverse(object => { const role = object.userData.gt_role, mesh = object, materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []; if (!mesh.isMesh)
        return; if (role === 'state_lamp')
        for (const material of materials) {
            const failed = motionState === 'FAILED' || data.status === 'broken', working = ['LOADING', 'SERVICING'].includes(motionState) || data.status === 'loading' || data.status === 'unloading', color = failed ? '#d93025' : data.status === 'unavailable' ? '#6b7075' : working ? '#f2a900' : '#2ebd6b';
            material.color?.set(color);
            material.emissive?.set(color);
            material.emissiveIntensity = failed || working ? .35 : .12;
        } if (role === 'body')
        for (const material of materials) {
            material.emissive?.set(interaction.selected ? '#27c982' : '#000000');
            material.emissiveIntensity = interaction.selected ? .2 : 0;
        } }); }, [bundle, data.status, motionState, interaction.selected]);
    useFrame((_, delta) => { mixer.current?.update(delta); if (!group.current || motionState === 'FAILED' || motionState === 'COMPLETED' || !data.active)
        return; const pose = animator.tick(delta); if (!pose)
        return; group.current.position.copy(pose.position); group.current.rotation.y = Math.atan2(pose.tangent.x, pose.tangent.z); });
    const body = data.status === 'broken' ? '#d84c45' : '#40a978', { onPointerDown, onPointerEnter, onPointerLeave } = interaction;
    return _jsxs("group", { ref: group, position: [data.position.x, data.position.y, data.position.z], visible: data.visible !== false && data.active !== false, onPointerDown: onPointerDown, onPointerEnter: onPointerEnter, onPointerLeave: onPointerLeave, children: [bundle ? _jsx("primitive", { object: bundle.scene }) : _jsxs("group", { children: [_jsxs("mesh", { position: [0, .78, 0], castShadow: true, children: [_jsx("boxGeometry", { args: [2.7, 1.05, 1.25] }), _jsx("meshStandardMaterial", { color: interaction.selected ? '#b8f4d0' : body, metalness: .18, roughness: .5 })] }), _jsxs("mesh", { position: [-.65, 1.52, 0], castShadow: true, children: [_jsx("boxGeometry", { args: [1.18, .62, 1.18] }), _jsx("meshStandardMaterial", { color: "#d0d9d3" })] }), [[-.85, .27, .57], [-.85, .27, -.57], [.83, .27, .57], [.83, .27, -.57]].map(([x, y, z], i) => _jsxs("mesh", { position: [x, y, z], "rotation-z": Math.PI / 2, children: [_jsx("cylinderGeometry", { args: [.28, .28, .18, 14] }), _jsx("meshStandardMaterial", { color: "#252a2a" })] }, i))] }), !bundle && _jsxs("mesh", { position: [0, 2, 0], children: [_jsx("sphereGeometry", { args: [.13, 12, 8] }), _jsx("meshBasicMaterial", { color: data.status === 'broken' ? '#ef4941' : data.status === 'unavailable' ? '#777' : '#58e49c' })] })] });
}
//# sourceMappingURL=Truck.js.map