import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import { Line } from '@react-three/drei';
import { AnimationMixer, Group, LoopOnce, LoopRepeat, MathUtils, Quaternion, Vector3 } from 'three';
import { useEngine } from '../core/EngineContext';
import { useEngineState } from '../state/useEngineState';
import { useAssetBundle } from '../assets/AssetModel';
import { useSelectableObject } from './selection';
import { RouteAnimator } from '../routes/RouteAnimator';
import { publishRouteMotion } from '../routes/RouteMotionStore';
import { collisionSpeedLimit, registerVehiclePosition, unregisterVehiclePosition, vehicleFootprint } from '../simulation/CollisionAvoidance';
export function Truck({ data, route }) {
    const [serviceActive, setServiceActive] = useState(false);
    const engine = useEngine(), vehicleKind = data.vehicleType?.toLowerCase() ?? '', modelRole = vehicleKind.includes('compact') || vehicleKind.includes('small') ? 'truck_compact' : vehicleKind.includes('large') || vehicleKind.includes('heavy') ? 'truck_large' : 'truck_medium', assetId = engine.models.resolve(modelRole), bundle = useAssetBundle(engine, assetId), group = useRef(null), mixer = useRef(null), actions = useRef({}), steeringNodes = useRef([]), animator = useMemo(() => new RouteAnimator(route), []);
    const running = useEngineState(engine, s => s.running), speedMultiplier = useEngineState(engine, s => s.speedMultiplier), interaction = useSelectableObject({ id: data.id, type: 'truck', data }), routeRunning = route?.status === undefined || route.status === 'running', motionState = data.animationState ?? (data.status === 'broken' || data.status === 'unavailable' || route?.status === 'cancelled' ? 'FAILED' : route?.status === 'completed' ? 'COMPLETED' : serviceActive || data.status === 'loading' ? 'LOADING' : data.status === 'unloading' ? 'SERVICING' : route ? (running && routeRunning ? 'DRIVING' : 'STOPPING') : 'IDLE'), shouldMove = (['DRIVING', 'APPROACHING_CONTAINER', 'RETURNING_TO_ROUTE'].includes(motionState) || (data.animationState === undefined && running && !!route)) && routeRunning;
    const completionSent = useRef(null);
    const stopSent = useRef(null);
    const serviceTimer = useRef(undefined);
    useEffect(() => () => { unregisterVehiclePosition(engine, data.id); if (serviceTimer.current !== undefined)
        window.clearTimeout(serviceTimer.current); }, [data.id, engine]);
    useEffect(() => { animator.setRoute(route ? { ...route, speedMps: route.speedMps ?? data.speedMps } : null); }, [animator, data.speedMps, route]);
    useEffect(() => { animator.setRunning(shouldMove); animator.setSpeedMultiplier(speedMultiplier); }, [animator, shouldMove, speedMultiplier]);
    useEffect(() => { completionSent.current = null; stopSent.current = null; }, [route?.id]);
    useEffect(() => { if (route?.status === 'waiting')
        setServiceActive(true);
    else if (route?.status === 'running' || route?.status === 'planned' || route?.status === 'completed')
        setServiceActive(false); }, [route?.status, route?.id]);
    useEffect(() => { if (!bundle)
        return; const nextMixer = new AnimationMixer(bundle.scene), nextActions = {}; for (const name of ['WheelSpin', 'Loading', 'Unloading']) {
        const clip = bundle.animations.find(value => value.name === name);
        if (clip)
            nextActions[name] = nextMixer.clipAction(clip);
    } ; nextActions.WheelSpin?.setLoop(LoopRepeat, Infinity); for (const name of ['Loading', 'Unloading']) {
        nextActions[name]?.setLoop(LoopOnce, 1);
        if (nextActions[name])
            nextActions[name].clampWhenFinished = true;
    } const nodes = []; bundle.scene.traverse(object => { if (object.name === 'Steer_F_L' || object.name === 'Steer_F_R')
        nodes.push({ node: object, rest: object.quaternion.clone() }); }); steeringNodes.current = nodes; mixer.current = nextMixer; actions.current = nextActions; return () => { nextMixer.stopAllAction(); mixer.current = null; actions.current = {}; steeringNodes.current = []; }; }, [bundle]);
    useEffect(() => { const all = actions.current; all.Loading?.stop(); all.Unloading?.stop(); if (motionState === 'FAILED' || motionState === 'COMPLETED')
        all.WheelSpin?.stop(); if (motionState === 'LOADING')
        all.Loading?.reset().play();
    else if (motionState === 'SERVICING')
        all.Unloading?.reset().play(); }, [bundle, motionState]);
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
    useFrame((_, delta) => { mixer.current?.update(delta); if (!group.current)
        return; const position = group.current.position, heading = { x: Math.sin(group.current.rotation.y), z: Math.cos(group.current.rotation.y) }; registerVehiclePosition(engine, data.id, { x: position.x, y: position.y, z: position.z }, heading, vehicleKind); if (motionState === 'FAILED' || !data.active)
        return; const collision = collisionSpeedLimit(engine, data.id, { x: position.x, y: position.y, z: position.z }, heading, vehicleKind), pose = animator.tick(delta, collision.speed); if (!pose)
        return; group.current.position.copy(pose.position); const targetYaw = Math.atan2(pose.tangent.x, pose.tangent.z) + (route?.reverse ? Math.PI : 0); group.current.rotation.y = MathUtils.damp(group.current.rotation.y, targetYaw, pose.speedMps === 0 ? 3.5 : 5.5, delta); const wheelSpin = actions.current.WheelSpin; if (wheelSpin) {
        if (Math.abs(pose.speedMps) > .025) {
            if (!wheelSpin.isRunning())
                wheelSpin.reset().play();
            wheelSpin.setEffectiveTimeScale(pose.speedMps / (Math.PI * 1.02));
        }
        else if (wheelSpin.isRunning())
            wheelSpin.stop();
    } for (const item of steeringNodes.current) {
        item.node.quaternion.copy(item.rest).multiply(new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), pose.steeringAngle));
    } if (route) {
        publishRouteMotion(engine, route.id, { progress: pose.progress, speedMps: pose.speedMps });
        if (pose.stopReached && stopSent.current !== pose.stopReached) {
            stopSent.current = pose.stopReached;
            setServiceActive(true);
            const stop = route.stops?.find(item => item.id === pose.stopReached);
            if (!stop?.requiresApproval)
                serviceTimer.current = window.setTimeout(() => setServiceActive(false), (stop?.dwellSeconds ?? 1.8) * 1000);
            engine.events.emit('route-stop', { routeId: route.id, vehicleId: data.id, stopId: pose.stopReached });
        }
        if (pose.completed && route.status !== 'completed' && completionSent.current !== route.id) {
            completionSent.current = route.id;
            engine.events.emit('route-completed', { routeId: route.id, vehicleId: data.id });
        }
    } });
    const body = data.status === 'broken' ? '#d84c45' : '#40a978', { onPointerDown, onPointerEnter, onPointerLeave } = interaction;
    return _jsxs("group", { ref: group, position: [data.position.x, data.position.y, data.position.z], "rotation-y": data.rotation ?? 0, visible: data.visible !== false && data.active !== false, onPointerDown: onPointerDown, onPointerEnter: onPointerEnter, onPointerLeave: onPointerLeave, children: [bundle ? _jsx("primitive", { object: bundle.scene }) : _jsxs("group", { children: [_jsxs("mesh", { position: [0, .78, 0], castShadow: true, children: [_jsx("boxGeometry", { args: [2.7, 1.05, 1.25] }), _jsx("meshStandardMaterial", { color: interaction.selected ? '#b8f4d0' : body, metalness: .18, roughness: .5 })] }), _jsxs("mesh", { position: [-.65, 1.52, 0], castShadow: true, children: [_jsx("boxGeometry", { args: [1.18, .62, 1.18] }), _jsx("meshStandardMaterial", { color: "#d0d9d3" })] }), [[-.85, .27, .57], [-.85, .27, -.57], [.83, .27, .57], [.83, .27, -.57]].map(([x, y, z], i) => _jsxs("mesh", { position: [x, y, z], "rotation-z": Math.PI / 2, children: [_jsx("cylinderGeometry", { args: [.28, .28, .18, 14] }), _jsx("meshStandardMaterial", { color: "#252a2a" })] }, i))] }), !bundle && _jsxs("mesh", { position: [0, 2, 0], children: [_jsx("sphereGeometry", { args: [.13, 12, 8] }), _jsx("meshBasicMaterial", { color: data.status === 'broken' ? '#ef4941' : data.status === 'unavailable' ? '#777' : '#58e49c' })] }), _jsx(FootprintOutline, { kind: vehicleKind, status: motionState })] });
}
function FootprintOutline({ kind, status }) { const footprint = vehicleFootprint(kind), points = footprint.polygon.map(point => [point.x, .08, point.z]), outer = vehicleFootprint(kind, { x: 0, z: 0 }, { x: 0, z: 1 }), factor = 1.18, outerPoints = outer.polygon.map(point => [point.x * factor, .075, point.z * factor]); return _jsxs("group", { children: [_jsx(Line, { points: outerPoints, color: status === 'FAILED' ? '#e36b62' : '#efc66b', lineWidth: 1.25 }), _jsx(Line, { points: points, color: status === 'DRIVING' || status === 'LOADING' ? '#7ee2b0' : '#e6eee6', lineWidth: 1.5 })] }); }
//# sourceMappingURL=Truck.js.map