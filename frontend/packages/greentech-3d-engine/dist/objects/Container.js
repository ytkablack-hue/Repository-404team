import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useRef } from 'react';
import { AnimationMixer, LoopOnce } from 'three';
import { fillBand } from '../core/Validation';
import { useAssetBundle } from '../assets/AssetModel';
import { useEngine } from '../core/EngineContext';
import { useSelectableObject } from './selection';
const bands = { low: '#3bbd91', medium: '#d0bb55', high: '#e68c38', critical: '#df5148' };
export function Container({ data }) {
    const engine = useEngine(), assetId = engine.models.resolve(`container_${data.material.toLowerCase()}`), bundle = useAssetBundle(engine, assetId), model = bundle?.scene, interaction = useSelectableObject({ id: data.id, type: 'container', data });
    const previousStatus = useRef(data.status), pendingLidAnimation = useRef(null);
    const color = bands[fillBand(data.fillPercent)], scale = data.capacityKg ? 1.5 : 1.35, fill = Math.max(.05, data.fillPercent / 100 * scale), { selected, hovered, onPointerDown, onPointerEnter, onPointerLeave } = interaction;
    useEffect(() => { const previous = previousStatus.current; if (data.status !== previous) {
        pendingLidAnimation.current = data.status === 'collecting' ? 'open' : data.status === 'serviced' ? 'service' : null;
        previousStatus.current = data.status;
    } if (!bundle || !pendingLidAnimation.current)
        return; const animation = pendingLidAnimation.current; pendingLidAnimation.current = null; const mixer = new AnimationMixer(bundle.scene), openClip = bundle.animations.find(clip => clip.name === 'LidOpen'), closeClip = bundle.animations.find(clip => clip.name === 'LidClose'), open = openClip ? mixer.clipAction(openClip) : null, close = closeClip ? mixer.clipAction(closeClip) : null; let active = true; const finish = (event) => { if (active && event.action === open && animation === 'service' && close) {
        close.reset().setLoop(LoopOnce, 1);
        close.clampWhenFinished = true;
        close.play();
    } }; mixer.addEventListener('finished', finish); if (animation === 'open' || animation === 'service') {
        open?.reset().setLoop(LoopOnce, 1);
        if (open) {
            open.clampWhenFinished = animation === 'open';
            open.play();
        }
        if (animation === 'service' && !open && close) {
            close.reset().setLoop(LoopOnce, 1);
            close.clampWhenFinished = true;
            close.play();
        }
    } return () => { active = false; mixer.removeEventListener('finished', finish); mixer.stopAllAction(); }; }, [bundle, data.status]);
    useEffect(() => { bundle?.scene.traverse(object => { const role = object.userData.gt_role, mesh = object, materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []; if (role === 'fill_gauge') {
        object.scale.y = Math.max(.001, data.fillPercent / 100);
        object.visible = data.fillPercent > 0;
    } if (role === 'fill_gauge' || role === 'state_lamp')
        for (const material of materials) {
            material.color?.set(color);
            material.emissive?.set(color);
            material.emissiveIntensity = selected ? .35 : .12;
        } if (role === 'body')
        for (const material of materials) {
            material.emissive?.set(selected ? '#27c982' : hovered ? '#206b49' : '#000000');
            material.emissiveIntensity = selected ? .2 : hovered ? .1 : 0;
        } }); }, [bundle, color, data.fillPercent, hovered, selected]);
    return _jsxs("group", { position: [data.position.x, data.position.y, data.position.z], "rotation-y": data.rotation ?? 0, visible: data.visible !== false, onPointerDown: onPointerDown, onPointerEnter: onPointerEnter, onPointerLeave: onPointerLeave, children: [model ? _jsx("primitive", { object: model, scale: 1.4, position: [0, 0, 0] }) : _jsxs(_Fragment, { children: [_jsxs("mesh", { position: [0, .72, 0], castShadow: true, receiveShadow: true, children: [_jsx("boxGeometry", { args: [1.8, 1.38, 1.3] }), _jsx("meshStandardMaterial", { color: hovered || selected ? '#e9f5ed' : '#687878', metalness: .35, roughness: .58 })] }), _jsxs("mesh", { position: [0, .08, 0], children: [_jsx("boxGeometry", { args: [1.72, .12, 1.22] }), _jsx("meshStandardMaterial", { color: color, emissive: color, emissiveIntensity: selected ? .45 : .12 })] }), _jsxs("mesh", { position: [0, .18 + fill / 2, .675], children: [_jsx("boxGeometry", { args: [1.52, fill, .025] }), _jsx("meshStandardMaterial", { color: color, transparent: true, opacity: .78 })] }), _jsxs("mesh", { position: [0, 1.48, 0], castShadow: true, children: [_jsx("boxGeometry", { args: [1.86, .13, 1.38] }), _jsx("meshStandardMaterial", { color: "#465454" })] })] }), _jsxs("mesh", { position: [0, 2.05, 0], children: [_jsx("sphereGeometry", { args: [.13, 12, 8] }), _jsx("meshBasicMaterial", { color: color })] })] });
}
//# sourceMappingURL=Container.js.map